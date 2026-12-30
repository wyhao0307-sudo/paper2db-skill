from __future__ import annotations

import re
import sqlite3
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .db import utc_now_iso

DROP_SECTION_DEFAULT_RE = re.compile(
    r"^(?:\d+\.?\s*)?(?:introduction|background|related\s+work|literature\s+review|"
    r"declaration\s+of\s+competing\s+interest|competing\s+interests?|conflict\s+of\s+interest|"
    r"credit\s+authorship|author\s+contributions?|acknowledg(?:e)?ments?|funding|"
    r"data\s+availability|ethics\s+statement|references|bibliography|supplementary\s+material\s+notes?)\b",
    re.IGNORECASE,
)


def _local_name(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _clean_text(elem: ET.Element | None) -> str:
    if elem is None:
        return ""
    parts: list[str] = []
    for txt in elem.itertext():
        parts.append(txt)
    joined = "".join(parts)
    return re.sub(r"\s+", " ", joined).strip()


def _extract_html_table_tsv(table_elem: ET.Element) -> list[str]:
    rows_out: list[str] = []
    for tr in table_elem.iter():
        if _local_name(tr.tag) in ("tr", "row"):
            cells: list[str] = []
            for cell in tr:
                if _local_name(cell.tag) in ("th", "td", "entry"):
                    val = _clean_text(cell).replace("\t", " ")
                    cells.append(val)
            if any(c for c in cells):
                rows_out.append("\t".join(cells))
    return rows_out


def parse_jats_xml(xml_path: Path) -> dict[str, Any]:
    """Parse Europe PMC / PMC JATS XML into structured sections + compact TSV tables."""
    raw_text = xml_path.read_text(encoding="utf-8", errors="replace")
    root = ET.fromstring(raw_text)

    abstract_parts: list[str] = []
    for ab in root.iter():
        if _local_name(ab.tag) == "abstract":
            t = _clean_text(ab)
            if t:
                abstract_parts.append(t)

    sections: list[tuple[str, str]] = []
    body = None
    for el in root.iter():
        if _local_name(el.tag) == "body":
            body = el
            break

    if body is not None:
        for sec in list(body):
            if _local_name(sec.tag) != "sec":
                continue
            title_el = next((c for c in sec if _local_name(c.tag) == "title"), None)
            sec_title = _clean_text(title_el) or "Section"
            paras: list[str] = []
            for node in sec.iter():
                lname = _local_name(node.tag)
                if lname in ("table-wrap", "table", "ref-list"):
                    continue
                if lname == "p":
                    ptxt = _clean_text(node)
                    if ptxt:
                        paras.append(ptxt)
            # Also handle subsections title + p without duplicating child <p>
            if not paras:
                txt = _clean_text(sec)
                if txt:
                    paras.append(txt)
            # Deduplicate exact paragraph strings in order
            dedup_paras = list(dict.fromkeys(paras))
            sections.append((sec_title, "\n".join(dedup_paras)))

    tables: list[dict[str, Any]] = []
    for tw in root.iter():
        if _local_name(tw.tag) == "table-wrap":
            label_el = next((c for c in tw.iter() if _local_name(c.tag) == "label"), None)
            cap_el = next((c for c in tw.iter() if _local_name(c.tag) == "caption"), None)
            label = _clean_text(label_el) or f"Table {len(tables) + 1}"
            caption = _clean_text(cap_el)
            tsv_lines: list[str] = []
            for sub in tw.iter():
                if _local_name(sub.tag) == "table":
                    tsv_lines.extend(_extract_html_table_tsv(sub))
            if tsv_lines:
                tables.append(
                    {
                        "label": label,
                        "caption": caption,
                        "tsv": "\n".join(tsv_lines),
                        "row_count": len(tsv_lines),
                    }
                )

    full_raw_parts = []
    if abstract_parts:
        full_raw_parts.append("## Abstract\n" + "\n".join(abstract_parts))
    for stitle, stext in sections:
        full_raw_parts.append(f"## {stitle}\n{stext}")
    for tbl in tables:
        full_raw_parts.append(f"## {tbl['label']}: {tbl['caption']}\n{tbl['tsv']}")

    return {
        "abstract": "\n".join(abstract_parts),
        "sections": sections,
        "tables": tables,
        "full_text": "\n\n".join(full_raw_parts),
    }


def parse_elsevier_xml(xml_path: Path) -> dict[str, Any]:
    """Parse Elsevier TDM full-text XML into structured sections + compact TSV tables."""
    raw_text = xml_path.read_text(encoding="utf-8", errors="replace")
    root = ET.fromstring(raw_text)

    abstract_parts: list[str] = []
    for el in root.iter():
        lname = _local_name(el.tag)
        if lname in ("abstract", "description") and "abstract" in (el.attrib.get("class", "abstract").lower()):
            t = _clean_text(el)
            if t and t not in abstract_parts:
                abstract_parts.append(t)

    sections: list[tuple[str, str]] = []
    for el in root.iter():
        if _local_name(el.tag) == "sections":
            for sec in list(el):
                if _local_name(sec.tag) != "section":
                    continue
                st_el = next((c for c in sec if _local_name(c.tag) == "section-title"), None)
                stitle = _clean_text(st_el) or "Section"
                paras: list[str] = []
                for node in sec.iter():
                    if _local_name(node.tag) == "para":
                        ptxt = _clean_text(node)
                        if ptxt:
                            paras.append(ptxt)
                if paras:
                    sections.append((stitle, "\n".join(dict.fromkeys(paras))))
            break

    tables: list[dict[str, Any]] = []
    for tbl in root.iter():
        if _local_name(tbl.tag) == "table":
            label_el = next((c for c in tbl.iter() if _local_name(c.tag) == "label"), None)
            cap_el = next((c for c in tbl.iter() if _local_name(c.tag) == "caption"), None)
            label = _clean_text(label_el) or f"Table {len(tables) + 1}"
            caption = _clean_text(cap_el)
            tsv_lines = _extract_html_table_tsv(tbl)
            if tsv_lines:
                tables.append(
                    {
                        "label": label,
                        "caption": caption,
                        "tsv": "\n".join(tsv_lines),
                        "row_count": len(tsv_lines),
                    }
                )

    full_raw_parts = []
    if abstract_parts:
        full_raw_parts.append("## Abstract\n" + "\n".join(abstract_parts))
    for stitle, stext in sections:
        full_raw_parts.append(f"## {stitle}\n{stext}")
    for tbl in tables:
        full_raw_parts.append(f"## {tbl['label']}: {tbl['caption']}\n{tbl['tsv']}")

    return {
        "abstract": "\n".join(abstract_parts),
        "sections": sections,
        "tables": tables,
        "full_text": "\n\n".join(full_raw_parts),
    }


def parse_plain_or_pdf(file_path: Path, source_format: str) -> dict[str, Any]:
    """Parse plain markdown/text or PDF (if pypdf is installed) into sections."""
    if source_format == "pdf":
        try:
            from pypdf import PdfReader  # type: ignore

            reader = PdfReader(str(file_path))
            txt = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except ImportError as exc:
            raise RuntimeError("PDF parsing requires pypdf (`pip install pypdf`). XML needs zero deps.") from exc
    else:
        txt = file_path.read_text(encoding="utf-8", errors="replace")

    # Split by markdown headings if present
    sections: list[tuple[str, str]] = []
    cur_title = "Body"
    cur_lines: list[str] = []
    for line in txt.splitlines():
        if line.startswith("## "):
            if cur_lines:
                sections.append((cur_title, "\n".join(cur_lines).strip()))
            cur_title = line[3:].strip()
            cur_lines = []
        else:
            cur_lines.append(line)
    if cur_lines:
        sections.append((cur_title, "\n".join(cur_lines).strip()))

    return {"abstract": "", "sections": sections, "tables": [], "full_text": txt}


def squeeze_parsed_paper(
    parsed: dict[str, Any],
    domain_cfg: dict[str, Any],
    max_chars_per_paper: int = 16000,
) -> tuple[str, dict[str, int]]:
    """Aggressively compress paper while preserving experimental facts, numbers, and compact TSV tables."""
    sq_cfg = domain_cfg.get("squeeze") or {}
    drop_pats = [DROP_SECTION_DEFAULT_RE] + [
        re.compile(p, re.IGNORECASE) for p in (sq_cfg.get("drop_section_regex") or [])
    ]
    keep_kw = [re.compile(p, re.IGNORECASE) for p in (sq_cfg.get("keep_sentence_regex") or [])]

    parts: list[str] = []
    if parsed.get("abstract"):
        parts.append("## Abstract\n" + parsed["abstract"].strip())

    # Compact TSV tables first (highest signal-to-token density)
    for tbl in parsed.get("tables") or []:
        cap = f" — {tbl['caption']}" if tbl.get("caption") else ""
        parts.append(f"## {tbl['label']}{cap} [TSV]\n{tbl['tsv']}")

    # Order sections so Methods/Experimental always appear BEFORE long Results/Discussion prose
    # (critical for MDPI/PLOS/Nature journals where Methods appear near the end of the paper).
    methods_re = re.compile(r"\b(materials?|methods?|experimental|study\s+design|patients|data\s+and\s+methodology)\b", re.IGNORECASE)
    ordered_sections = sorted(
        parsed.get("sections") or [],
        key=lambda item: (0 if methods_re.search(item[0]) else 1),
    )

    # Filter sections and low-signal prose sentences
    for stitle, stext in ordered_sections:
        if any(p.search(stitle) for p in drop_pats):
            continue
        sentences = re.split(r"(?<=[.!?])\s+", stext.strip())
        kept_sents: list[str] = []
        for s in sentences:
            s_clean = s.strip()
            if not s_clean:
                continue
            # Keep any sentence containing digits/units OR matching domain signal keywords
            has_num = bool(re.search(r"\d", s_clean))
            has_kw = any(k.search(s_clean) for k in keep_kw) if keep_kw else True
            if has_num or has_kw or len(sentences) <= 4:
                kept_sents.append(s_clean)
        if kept_sents:
            parts.append(f"## {stitle}\n" + " ".join(kept_sents))

    squeezed_text = "\n\n".join(parts).strip()
    if len(squeezed_text) > max_chars_per_paper:
        squeezed_text = squeezed_text[:max_chars_per_paper] + "\n...[TRUNCATED_AT_MAX_CHARS]"

    raw_len = len(parsed.get("full_text") or "")
    sq_len = len(squeezed_text)
    return squeezed_text, {"raw_chars": raw_len, "squeezed_chars": sq_len}


def run_squeeze(
    conn: sqlite3.Connection,
    corpus_dir: Path,
    domain_cfg: dict[str, Any],
    max_chars_per_paper: int = 16000,
) -> dict[str, Any]:
    raw_txt_dir = corpus_dir / "fulltext_grounding"
    sq_dir = corpus_dir / "squeezed"
    raw_txt_dir.mkdir(parents=True, exist_ok=True)
    sq_dir.mkdir(parents=True, exist_ok=True)

    docs = conn.execute(
        """
        SELECT d.doc_id, d.paper_id, d.source_format, d.raw_path, p.title, p.doi, p.year, p.journal
        FROM documents d
        JOIN papers p ON p.paper_id = d.paper_id
        WHERE d.doc_role = 'main'
        ORDER BY p.priority_score DESC, p.paper_id ASC
        """
    ).fetchall()

    total_raw = 0
    total_sq = 0
    processed = 0
    now = utc_now_iso()

    for doc in docs:
        pid = doc["paper_id"]
        raw_path = Path(doc["raw_path"])
        if not raw_path.is_file():
            continue

        fmt = doc["source_format"]
        if fmt == "jats_xml":
            parsed = parse_jats_xml(raw_path)
        elif fmt == "elsevier_xml":
            parsed = parse_elsevier_xml(raw_path)
        else:
            parsed = parse_plain_or_pdf(raw_path, fmt)

        # Save unsqueezed full text for deterministic verbatim grounding audit later
        ground_path = raw_txt_dir / f"{pid}_full.txt"
        ground_path.write_text(parsed["full_text"], encoding="utf-8")

        squeezed_body, metrics = squeeze_parsed_paper(parsed, domain_cfg, max_chars_per_paper=max_chars_per_paper)
        header = (
            f"### PAPER {pid} | Year: {doc['year'] or 'NA'} | DOI: {doc['doi'] or 'NA'}\n"
            f"Title: {doc['title']}\n"
        )
        squeezed_full = header + "\n" + squeezed_body
        sq_path = sq_dir / f"{pid}_squeezed.md"
        sq_path.write_text(squeezed_full, encoding="utf-8")

        # Save compact tables in SQLite
        conn.execute("DELETE FROM compact_tables WHERE paper_id = ?", (pid,))
        for tbl in parsed.get("tables") or []:
            conn.execute(
                """
                INSERT INTO compact_tables (paper_id, table_label, caption, tsv_text, row_count, char_count)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (pid, tbl["label"], tbl["caption"], tbl["tsv"], tbl["row_count"], len(tbl["tsv"])),
            )

        conn.execute(
            """
            UPDATE documents
            SET squeezed_path = ?, raw_chars = ?, squeezed_chars = ?, table_count = ?
            WHERE doc_id = ?
            """,
            (str(sq_path), metrics["raw_chars"], len(squeezed_full), len(parsed.get("tables") or []), doc["doc_id"]),
        )
        conn.execute(
            "UPDATE papers SET squeeze_status = 'squeezed', updated_at = ? WHERE paper_id = ?",
            (now, pid),
        )
        total_raw += metrics["raw_chars"]
        total_sq += len(squeezed_full)
        processed += 1

    conn.commit()
    reduction = round((1.0 - (total_sq / total_raw)) * 100.0, 2) if total_raw > 0 else 0.0
    return {
        "processed": processed,
        "total_raw_chars": total_raw,
        "total_squeezed_chars": total_sq,
        "reduction_pct": reduction,
    }
