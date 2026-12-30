from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


def build_compact_schema_spec(domain_cfg: dict[str, Any]) -> dict[str, Any]:
    """Generate a compact extraction instruction dictionary from domain.json."""
    fields_desc: list[str] = []
    for f in domain_cfg["fields"]:
        name = f["name"]
        ftype = f.get("type", "string")
        line = f"- `{name}` ({ftype})"
        if f.get("enum"):
            line += f": MUST be one of {f['enum']}"
        if f.get("unit"):
            line += f" [unit: {f['unit']}]"
        if f.get("description"):
            line += f" — {f['description']}"
        fields_desc.append(line)
    return {
        "domain_id": domain_cfg["domain_id"],
        "record_entity": domain_cfg["record_entity"],
        "rules": domain_cfg.get("extraction_rules") or [],
        "fields_spec_md": "\n".join(fields_desc),
    }


def run_pack(
    conn: sqlite3.Connection,
    corpus_dir: Path,
    domain_cfg: dict[str, Any],
    batch_size: int = 5,
    max_packet_chars: int = 48000,
) -> dict[str, Any]:
    """Pack un-extracted squeezed papers into multi-paper Batch Packets for minimal LLM quota burn."""
    packets_dir = corpus_dir / "packets"
    extractions_dir = corpus_dir / "extractions"
    packets_dir.mkdir(parents=True, exist_ok=True)
    extractions_dir.mkdir(parents=True, exist_ok=True)

    # Clear old pending packets before re-packing remaining undone papers
    for old_pkt in packets_dir.glob("batch_*.md"):
        old_pkt.unlink()

    rows = conn.execute(
        """
        SELECT p.paper_id, d.squeezed_path, d.squeezed_chars
        FROM papers p
        JOIN documents d ON d.paper_id = p.paper_id AND d.doc_role = 'main'
        WHERE p.squeeze_status = 'squeezed'
        ORDER BY p.priority_score DESC, p.paper_id ASC
        """
    ).fetchall()

    todo: list[tuple[str, str]] = []
    skipped_cached = 0
    for r in rows:
        pid = r["paper_id"]
        if (extractions_dir / f"{pid}.json").is_file():
            skipped_cached += 1
            continue
        sq_path = Path(r["squeezed_path"])
        if sq_path.is_file():
            todo.append((pid, sq_path.read_text(encoding="utf-8")))

    # Group into packets respecting both batch_size and max_packet_chars
    batches: list[list[tuple[str, str]]] = []
    cur: list[tuple[str, str]] = []
    cur_chars = 0
    for pid, txt in todo:
        if cur and (len(cur) >= batch_size or cur_chars + len(txt) > max_packet_chars):
            batches.append(cur)
            cur = []
            cur_chars = 0
        cur.append((pid, txt))
        cur_chars += len(txt)
    if cur:
        batches.append(cur)

    spec = build_compact_schema_spec(domain_cfg)
    manifest: list[dict[str, Any]] = []

    for idx, grp in enumerate(batches, 1):
        pids = [pid for pid, _ in grp]
        pkt_path = packets_dir / f"batch_{idx:03d}.md"
        rules_block = "\n".join(f"- {rule}" for rule in spec["rules"])
        body_chunks = "\n\n---\n\n".join(txt for _, txt in grp)

        content = (
            f"# Extraction Batch {idx:03d} ({len(pids)} papers: {', '.join(pids)})\n\n"
            f"Domain: `{spec['domain_id']}` | Entity per row: `{spec['record_entity']}`\n\n"
            f"## Strict Rules (Zero Hallucination)\n"
            f"- Return ONLY a valid JSON object mapping each `paper_id` to its extraction object:\n"
            f'  `{{"<paper_id>": {{"is_off_topic": false, "records": [ {{... , "evidence_quote": "verbatim sentence or table row from source"}} ]}}}}`\n'
            f"- Use `null` if a field is not explicitly reported. NEVER guess, interpolate, or copy from cited prior work.\n"
            f"- Every numeric value in a record MUST appear verbatim in the paper text/table above, and `evidence_quote` MUST be an exact snippet.\n"
            f"{rules_block}\n\n"
            f"## Target Schema Fields\n{spec['fields_spec_md']}\n\n"
            f"## Squeezed Source Papers\n\n{body_chunks}\n"
        )
        pkt_path.write_text(content, encoding="utf-8")
        manifest.append({"batch_id": idx, "packet_path": str(pkt_path), "paper_ids": pids, "chars": len(content)})

    manifest_path = packets_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "todo_papers": len(todo),
        "skipped_cached": skipped_cached,
        "batch_count": len(batches),
        "manifest_path": str(manifest_path),
    }
