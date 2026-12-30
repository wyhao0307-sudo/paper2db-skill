from __future__ import annotations

import re
import sqlite3
from typing import Any

from .db import utc_now_iso


def compile_patterns(patterns: list[str] | None) -> list[re.Pattern[str]]:
    compiled: list[re.Pattern[str]] = []
    for pat in patterns or []:
        compiled.append(re.compile(pat, re.IGNORECASE))
    return compiled


def evaluate_paper(
    title: str,
    abstract: str,
    cited_by: int,
    has_fulltext_route: bool,
    include_res: list[re.Pattern[str]],
    exclude_res: list[re.Pattern[str]],
    boost_res: list[re.Pattern[str]],
) -> tuple[str, str, float]:
    """Return (status, reason, priority_score) with zero LLM cost."""
    title_text = (title or "").strip()
    combined = f"{title_text}\n{abstract or ''}"

    for pat in exclude_res:
        if pat.search(title_text):
            return "excluded", f"title matched exclude regex: {pat.pattern}", 0.0

    if include_res:
        matched_inc = [pat.pattern for pat in include_res if pat.search(combined)]
        if not matched_inc:
            return "excluded", "did not match any domain include regex", 0.0

    # Check if abstract itself triggers exclusion when no strong include hit
    for pat in exclude_res:
        if pat.search(abstract or "") and len(include_res) > 0:
            # Soft penalty unless clearly review/meta-exclusion in title
            if any(k in pat.pattern.lower() for k in ("review", "survey", "erratum", "retract")):
                return "excluded", f"abstract matched exclude regex: {pat.pattern}", 0.0

    score = 10.0
    if has_fulltext_route:
        score += 30.0
    if abstract and len(abstract) > 120:
        score += 10.0
    score += min(float(cited_by or 0) ** 0.5, 25.0)
    for pat in boost_res:
        if pat.search(combined):
            score += 5.0

    return "keep", "passed zero-token prefilter", round(score, 2)


def run_prefilter(conn: sqlite3.Connection, domain_cfg: dict[str, Any]) -> dict[str, int]:
    pf = domain_cfg.get("prefilter") or {}
    include_res = compile_patterns(pf.get("include_regex"))
    exclude_res = compile_patterns(pf.get("exclude_regex"))
    boost_res = compile_patterns(pf.get("priority_boost_regex"))

    rows = conn.execute(
        "SELECT paper_id, title, abstract, cited_by, pmcid, doi, is_oa FROM papers"
    ).fetchall()

    counts = {"keep": 0, "excluded": 0}
    now = utc_now_iso()
    for r in rows:
        doi = (r["doi"] or "").lower()
        has_ft = bool(r["pmcid"]) or doi.startswith("10.1016/") or bool(r["is_oa"])
        status, reason, score = evaluate_paper(
            title=r["title"],
            abstract=r["abstract"] or "",
            cited_by=int(r["cited_by"] or 0),
            has_fulltext_route=has_ft,
            include_res=include_res,
            exclude_res=exclude_res,
            boost_res=boost_res,
        )
        conn.execute(
            """
            UPDATE papers
            SET prefilter_status = ?, prefilter_reason = ?, priority_score = ?, updated_at = ?
            WHERE paper_id = ?
            """,
            (status, reason, score, now, r["paper_id"]),
        )
        counts[status] += 1
    conn.commit()
    return counts
