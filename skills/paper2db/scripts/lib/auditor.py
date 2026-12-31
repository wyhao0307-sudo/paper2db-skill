from __future__ import annotations

import csv
import difflib
import hashlib
import importlib.util
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from .db import init_schema, utc_now_iso

NUM_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])-?\d+(?:\.\d+)?")


def _normalize_for_quote_match(text: str) -> str:
    """Normalize whitespace and unicode punctuation/dashes without altering words or digits."""
    s = (
        text.replace("\u00a0", " ")
        .replace("\u2212", "-")
        .replace("\u2013", "-")
        .replace("\u2014", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
    )
    return re.sub(r"\s+", " ", s).strip().lower()


def compute_quote_grounding(quote: str, source_full_text: str) -> tuple[float, str]:
    """Verify that evidence_quote appears verbatim (or >=0.85 normalized window match) in source_full_text."""
    norm_q = _normalize_for_quote_match(quote)
    if not norm_q:
        return 0.0, "empty"
    norm_src = _normalize_for_quote_match(source_full_text)
    if not norm_src:
        return 0.0, "empty_source"
    if norm_q in norm_src:
        return 1.0, "exact"

    # Fallback: locate candidate windows around rare tokens from quote and measure SequenceMatcher ratio
    tokens = [t for t in re.findall(r"[a-z0-9.\-%]+", norm_q) if len(t) >= 3]
    anchor_positions: list[int] = []
    # Pick up to 5 rarest tokens in source to avoid scanning noisy common words
    scored_toks: list[tuple[int, str]] = []
    for tok in set(tokens):
        cnt = norm_src.count(tok)
        if cnt > 0:
            scored_toks.append((cnt, tok))
    scored_toks.sort()
    for _, tok in scored_toks[:4]:
        start = 0
        for _ in range(5):
            pos = norm_src.find(tok, start)
            if pos == -1:
                break
            anchor_positions.append(pos)
            start = pos + len(tok)

    if not anchor_positions:
        return 0.0, "no_anchor"

    q_len = len(norm_q)
    best_ratio = 0.0
    for pos in anchor_positions:
        w_start = max(0, pos - q_len)
        w_end = min(len(norm_src), pos + q_len * 2)
        window = norm_src[w_start:w_end]
        matcher = difflib.SequenceMatcher(None, norm_q, window, autojunk=False)
        # Check matching blocks span vs quote length + local alignment
        match = matcher.find_longest_match(0, q_len, 0, len(window))
        sub_start = max(0, match.b - match.a)
        sub_end = min(len(window), sub_start + q_len + 12)
        local_ratio = difflib.SequenceMatcher(None, norm_q, window[sub_start:sub_end], autojunk=False).ratio()
        if local_ratio > best_ratio:
            best_ratio = local_ratio

    return round(best_ratio, 4), "fuzzy"


def _extract_numeric_tokens(val: Any) -> list[str]:
    if val is None or isinstance(val, bool):
        return []
    if isinstance(val, (int, float)):
        if float(val).is_integer():
            return [str(int(val)), str(float(val))]
        return [str(val)]
    return []


def compute_numeric_grounding(
    record: dict[str, Any],
    numeric_fields: set[str],
    source_full_text: str,
) -> tuple[float, list[str]]:
    """Verify every numeric field value appears verbatim inside the original full text."""
    checked = 0
    matched = 0
    missing_nums: list[str] = []

    compact_source = re.sub(r"\s+", " ", source_full_text)
    for fname in numeric_fields:
        val = record.get(fname)
        candidates = _extract_numeric_tokens(val)
        if not candidates:
            continue
        checked += 1
        found = any(tok in compact_source for tok in candidates)
        if not found and isinstance(val, float):
            # Also allow trailing zero / rounded presentation check (e.g., 0.0340 -> 0.034)
            trimmed = f"{val:g}"
            found = trimmed in compact_source
        if found:
            matched += 1
        else:
            missing_nums.append(f"{fname}={val}")

    if checked == 0:
        return 1.0, []
    return round(matched / checked, 4), missing_nums


def validate_record(
    record: dict[str, Any],
    domain_cfg: dict[str, Any],
    source_full_text: str,
    min_grounding: float = 0.75,
    min_quote_sim: float = 0.85,
) -> tuple[str, list[str], float, float]:
    """Validate strict enums, physical bounds, verbatim evidence_quote, and numeric grounding."""
    notes: list[str] = []
    numeric_fields: set[str] = set()

    for f in domain_cfg["fields"]:
        name = f["name"]
        ftype = f.get("type", "string")
        val = record.get(name)

        if ftype in ("number", "integer"):
            numeric_fields.add(name)

        if val is None:
            if f.get("required"):
                notes.append(f"missing_required:{name}")
            continue

        if f.get("enum") and val not in f["enum"]:
            notes.append(f"enum_drift:{name}={val}")

        if ftype in ("number", "integer"):
            try:
                num_val = float(val)
            except (TypeError, ValueError):
                notes.append(f"non_numeric:{name}={val}")
                continue
            if "min" in f and num_val < float(f["min"]):
                notes.append(f"below_min:{name}={num_val}<{f['min']}")
            if "max" in f and num_val > float(f["max"]):
                notes.append(f"above_max:{name}={num_val}>{f['max']}")

    quote = (record.get("evidence_quote") or "").strip()
    quote_score = 0.0
    if not quote:
        notes.append("missing_evidence_quote")
    elif source_full_text:
        quote_score, q_mode = compute_quote_grounding(quote, source_full_text)
        if quote_score < min_quote_sim:
            notes.append(f"ungrounded_quote:{quote_score}<{min_quote_sim}({q_mode})")
    else:
        quote_score = 1.0

    grounding_ratio, missing_nums = compute_numeric_grounding(record, numeric_fields, source_full_text)
    if missing_nums:
        notes.append(f"ungrounded_nums:{','.join(missing_nums)}")

    has_hard_err = any(
        n.startswith((
            "missing_required:",
            "enum_drift:",
            "non_numeric:",
            "below_min:",
            "above_max:",
            "missing_evidence_quote",
            "ungrounded_quote:",
        ))
        for n in notes
    )
    if has_hard_err or grounding_ratio < min_grounding:
        return "flagged", notes, grounding_ratio, quote_score
    return "valid", notes, grounding_ratio, quote_score


def _load_optional_enricher(pack_dir: Path) -> Any:
    hook = pack_dir / "enricher.py"
    if not hook.is_file():
        return None
    spec = importlib.util.spec_from_file_location("domain_enricher", str(hook))
    if spec and spec.loader:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return None


def split_batch_outputs(extractions_dir: Path) -> int:
    """Split batch_*.json outputs (multi-paper dict) into per-paper <paper_id>.json checkpoints."""
    split_count = 0
    for batch_file in sorted(extractions_dir.glob("batch_*.json")):
        payload = json.loads(batch_file.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            for pid, pdata in payload.items():
                target = extractions_dir / f"{pid}.json"
                if not target.exists():
                    target.write_text(json.dumps(pdata, ensure_ascii=False, indent=2), encoding="utf-8")
                    split_count += 1
    return split_count


def run_ingest(
    conn: sqlite3.Connection,
    corpus_dir: Path,
    exports_dir: Path,
    domain_cfg: dict[str, Any],
    pack_dir: Path,
    min_grounding: float = 0.75,
    min_quote_sim: float = 0.85,
) -> dict[str, Any]:
    init_schema(conn)
    extractions_dir = corpus_dir / "extractions"
    ground_dir = corpus_dir / "fulltext_grounding"
    exports_dir.mkdir(parents=True, exist_ok=True)

    split_count = split_batch_outputs(extractions_dir)
    enricher = _load_optional_enricher(pack_dir)
    now = utc_now_iso()

    total_papers_ingested = 0
    off_topic_papers = 0
    valid_rows = 0
    flagged_rows = 0
    grounding_scores: list[float] = []
    quote_scores: list[float] = []

    field_names = [f["name"] for f in domain_cfg["fields"]]

    for json_file in sorted(extractions_dir.glob("*.json")):
        if json_file.name.startswith("batch_"):
            continue
        pid = json_file.stem
        paper_row = conn.execute("SELECT paper_id, doi, title, year, journal FROM papers WHERE paper_id = ?", (pid,)).fetchone()
        if not paper_row:
            continue

        data = json.loads(json_file.read_text(encoding="utf-8"))
        is_off = bool(data.get("is_off_topic"))
        records = data.get("records") or []

        if is_off or not records:
            conn.execute(
                "UPDATE papers SET extract_status = ?, is_off_topic = ?, updated_at = ? WHERE paper_id = ?",
                ("off_topic" if is_off else "empty", int(is_off), now, pid),
            )
            if is_off:
                off_topic_papers += 1
            continue

        ground_path = ground_dir / f"{pid}_full.txt"
        source_text = ground_path.read_text(encoding="utf-8") if ground_path.is_file() else ""

        conn.execute("DELETE FROM extracted_records WHERE paper_id = ?", (pid,))
        for idx, rec in enumerate(records, 1):
            if enricher and hasattr(enricher, "enrich_record"):
                rec = enricher.enrich_record(dict(rec))

            status, notes, g_ratio, q_score = validate_record(
                rec, domain_cfg, source_text, min_grounding=min_grounding, min_quote_sim=min_quote_sim
            )
            grounding_scores.append(g_ratio)
            quote_scores.append(q_score)

            canonical_key_obj = {k: rec.get(k) for k in field_names}
            dedup_hash = hashlib.sha256(
                json.dumps(canonical_key_obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
            ).hexdigest()[:24]

            conn.execute(
                """
                INSERT INTO extracted_records (
                    paper_id, record_index, dedup_hash, record_json, evidence_quote,
                    numeric_grounding_ratio, quote_grounding_score, validation_status, validation_notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(paper_id, dedup_hash) DO NOTHING
                """,
                (
                    pid,
                    idx,
                    dedup_hash,
                    json.dumps(rec, ensure_ascii=False),
                    (rec.get("evidence_quote") or "").strip(),
                    g_ratio,
                    q_score,
                    status,
                    "; ".join(notes),
                    now,
                ),
            )
            if status == "valid":
                valid_rows += 1
            else:
                flagged_rows += 1

        conn.execute(
            "UPDATE papers SET extract_status = 'extracted', is_off_topic = 0, updated_at = ? WHERE paper_id = ?",
            (now, pid),
        )
        total_papers_ingested += 1

    conn.commit()

    # Export clean UTF-8-BOM CSV and JSONL for ML / Meta-analysis
    all_rows = conn.execute(
        """
        SELECT er.paper_id, p.doi, p.year, p.journal, p.title,
               er.record_index, er.record_json, er.evidence_quote,
               er.numeric_grounding_ratio, er.quote_grounding_score,
               er.validation_status, er.validation_notes
        FROM extracted_records er
        JOIN papers p ON p.paper_id = er.paper_id
        ORDER BY er.paper_id ASC, er.record_index ASC
        """
    ).fetchall()

    domain_id = domain_cfg["domain_id"]
    csv_path = exports_dir / f"{domain_id}_dataset.csv"
    jsonl_path = exports_dir / f"{domain_id}_dataset.jsonl"

    extra_cols = []
    if all_rows:
        sample_keys = list(json.loads(all_rows[0]["record_json"]).keys())
        extra_cols = [k for k in sample_keys if k not in field_names and k != "evidence_quote"]

    header_cols = (
        ["paper_id", "doi", "year", "journal", "title", "record_index"]
        + field_names
        + extra_cols
        + ["evidence_quote", "numeric_grounding_ratio", "quote_grounding_score", "validation_status", "validation_notes"]
    )

    with csv_path.open("w", encoding="utf-8-sig", newline="") as f_csv, jsonl_path.open("w", encoding="utf-8") as f_jl:
        writer = csv.DictWriter(f_csv, fieldnames=header_cols)
        writer.writeheader()
        for r in all_rows:
            rec_obj = json.loads(r["record_json"])
            flat = {
                "paper_id": r["paper_id"],
                "doi": r["doi"],
                "year": r["year"],
                "journal": r["journal"],
                "title": r["title"],
                "record_index": r["record_index"],
                "evidence_quote": r["evidence_quote"],
                "numeric_grounding_ratio": r["numeric_grounding_ratio"],
                "quote_grounding_score": r["quote_grounding_score"],
                "validation_status": r["validation_status"],
                "validation_notes": r["validation_notes"],
            }
            for col in field_names + extra_cols:
                flat[col] = rec_obj.get(col)
            writer.writerow(flat)
            f_jl.write(json.dumps(flat, ensure_ascii=False) + "\n")

    avg_ground = round(sum(grounding_scores) / len(grounding_scores), 4) if grounding_scores else 1.0
    avg_quote = round(sum(quote_scores) / len(quote_scores), 4) if quote_scores else 1.0
    return {
        "batch_split_files": split_count,
        "papers_ingested": total_papers_ingested,
        "off_topic_papers": off_topic_papers,
        "valid_rows": valid_rows,
        "flagged_rows": flagged_rows,
        "avg_numeric_grounding": avg_ground,
        "avg_quote_grounding": avg_quote,
        "csv_path": str(csv_path),
        "jsonl_path": str(jsonl_path),
    }


def run_audit(conn: sqlite3.Connection, domain_cfg: dict[str, Any], exports_dir: Path) -> dict[str, Any]:
    init_schema(conn)
    fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
    total_papers = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
    keep_papers = conn.execute("SELECT COUNT(*) FROM papers WHERE prefilter_status = 'keep'").fetchone()[0]
    fetched_papers = conn.execute("SELECT COUNT(*) FROM papers WHERE fetch_status = 'fetched'").fetchone()[0]
    squeezed_papers = conn.execute("SELECT COUNT(*) FROM papers WHERE squeeze_status = 'squeezed'").fetchone()[0]
    extracted_papers = conn.execute("SELECT COUNT(*) FROM papers WHERE extract_status = 'extracted'").fetchone()[0]
    total_records = conn.execute("SELECT COUNT(*) FROM extracted_records").fetchone()[0]
    valid_records = conn.execute("SELECT COUNT(*) FROM extracted_records WHERE validation_status = 'valid'").fetchone()[0]
    flagged_records = conn.execute("SELECT COUNT(*) FROM extracted_records WHERE validation_status = 'flagged'").fetchone()[0]

    byte_row = conn.execute(
        "SELECT COALESCE(SUM(raw_chars),0) AS r, COALESCE(SUM(squeezed_chars),0) AS s FROM documents WHERE doc_role='main'"
    ).fetchone()
    raw_b = int(byte_row["r"])
    sq_b = int(byte_row["s"])
    red_pct = round((1.0 - sq_b / raw_b) * 100.0, 2) if raw_b > 0 else 0.0

    avg_g_row = conn.execute("SELECT COALESCE(AVG(numeric_grounding_ratio), 1.0) FROM extracted_records").fetchone()[0]
    avg_g = round(float(avg_g_row), 4)
    avg_q_row = conn.execute("SELECT COALESCE(AVG(quote_grounding_score), 1.0) FROM extracted_records").fetchone()[0]
    avg_q = round(float(avg_q_row), 4)

    samples = conn.execute(
        """
        SELECT paper_id, record_index, validation_status, numeric_grounding_ratio, quote_grounding_score, evidence_quote
        FROM extracted_records
        ORDER BY quote_grounding_score ASC, numeric_grounding_ratio ASC, paper_id ASC
        LIMIT 3
        """
    ).fetchall()

    report = {
        "domain_id": domain_cfg["domain_id"],
        "foreign_key_errors": len(fk_errors),
        "total_papers": total_papers,
        "prefilter_keep": keep_papers,
        "fetched_fulltext": fetched_papers,
        "squeezed": squeezed_papers,
        "extracted_papers": extracted_papers,
        "total_records": total_records,
        "valid_records": valid_records,
        "flagged_records": flagged_records,
        "avg_numeric_grounding": avg_g,
        "avg_quote_grounding": avg_q,
        "raw_chars_total": raw_b,
        "squeezed_chars_total": sq_b,
        "token_payload_reduction_pct": red_pct,
        "spot_check_samples": [dict(s) for s in samples],
    }

    conn.execute(
        """
        INSERT INTO audit_runs (
            domain_id, total_papers, extracted_papers, total_records, avg_grounding_ratio,
            raw_bytes_total, squeezed_bytes_total, reduction_pct, report_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            domain_cfg["domain_id"],
            total_papers,
            extracted_papers,
            total_records,
            avg_g,
            raw_b,
            sq_b,
            red_pct,
            json.dumps(report, ensure_ascii=False),
            utc_now_iso(),
        ),
    )
    conn.commit()

    report_path = exports_dir / "audit_report.json"
    exports_dir.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
