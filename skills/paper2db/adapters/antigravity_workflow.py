# -*- coding: utf-8 -*-
"""
Antigravity Adapter for paper2db (`run_workflow` script).
Reads pre-packed multi-paper Batch Packets (`corpus/packets/batch_*.md`)
instead of spawning 1 heavy agent per paper, cutting fixed prompt overhead
by ~80% and halting cleanly on HTTP 429 quota limits.

Usage inside Antigravity `run_workflow`:
  Args: {"workspace": "D:/path/to/workspace", "concurrency": 4}
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# Available inside Antigravity run_workflow runtime:
#   agent(prompt, role=..., model=..., output_schema=...)
#   parallel(fns, concurrency=...)

QUOTA_ERROR_RE = re.compile(r"(ResourceExhausted|HTTP\s*429|quota|rate.?limit)", re.IGNORECASE)


def _extract_json_block(raw: str) -> dict:
    txt = raw.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, flags=re.S)
    if m:
        txt = m.group(1)
    return json.loads(txt)


def main(args: dict) -> dict:
    ws = Path(args["workspace"]).resolve()
    concurrency = int(args.get("concurrency", 4))
    packets_dir = ws / "corpus" / "packets"
    out_dir = ws / "corpus" / "extractions"
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((packets_dir / "manifest.json").read_text(encoding="utf-8"))
    pending = [m for m in manifest if not (out_dir / f"batch_{m['batch_id']:03d}.json").is_file()]

    quota_hit = False

    def run_batch(item: dict) -> dict:
        nonlocal quota_hit
        if quota_hit:
            return {"batch_id": item["batch_id"], "status": "skipped_quota_circuit_breaker"}

        bid = item["batch_id"]
        pkt_text = Path(item["packet_path"]).read_text(encoding="utf-8")
        try:
            resp = agent(
                prompt=pkt_text,
                role=f"Batch Extractor {bid:03d}",
                model="flash",
            )
            parsed = _extract_json_block(str(resp))
            out_file = out_dir / f"batch_{bid:03d}.json"
            out_file.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            return {"batch_id": bid, "status": "ok", "papers": len(item["paper_ids"])}
        except Exception as exc:
            msg = str(exc)
            if QUOTA_ERROR_RE.search(msg):
                quota_hit = True
                return {"batch_id": bid, "status": "quota_exhausted_circuit_break", "error": msg[:200]}
            return {"batch_id": bid, "status": "error", "error": msg[:200]}

    results = parallel([lambda it=m: run_batch(it) for m in pending], concurrency=concurrency)
    return {
        "total_batches": len(manifest),
        "processed_now": len(results),
        "quota_circuit_broken": quota_hit,
        "results": results,
    }
