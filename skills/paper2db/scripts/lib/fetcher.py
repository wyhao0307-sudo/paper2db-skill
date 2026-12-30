from __future__ import annotations

import hashlib
import os
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .db import utc_now_iso


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download_bytes(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 45,
    no_proxy: bool = False,
    retries: int = 3,
) -> tuple[int, bytes]:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "paper2db-skill/1.0"})
    handlers: list[urllib.request.BaseHandler] = []
    if no_proxy:
        handlers.append(urllib.request.ProxyHandler({}))
    opener = urllib.request.build_opener(*handlers)

    last_err = b""
    for attempt in range(retries):
        try:
            with opener.open(req, timeout=timeout) as resp:
                return resp.status, resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read()
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            return exc.code, body
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = str(exc).encode("utf-8", errors="replace")
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
    return 0, last_err


def fetch_europepmc_xml(pmcid: str) -> tuple[int, bytes]:
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML"
    return _download_bytes(url, headers={"User-Agent": "paper2db-skill/1.0", "Accept": "application/xml"})


def fetch_elsevier_xml(doi: str, api_key: str, inst_token: str = "", no_proxy: bool = True) -> tuple[int, bytes]:
    url = f"https://api.elsevier.com/content/article/doi/{doi}?view=FULL"
    headers = {"X-ELS-APIKey": api_key, "Accept": "text/xml", "User-Agent": "paper2db-skill/1.0"}
    if inst_token:
        headers["X-ELS-Insttoken"] = inst_token
    return _download_bytes(url, headers=headers, no_proxy=no_proxy)


def register_document(
    conn: sqlite3.Connection,
    paper_id: str,
    doc_role: str,
    source_format: str,
    access_route: str,
    raw_path: Path,
    raw_bytes: bytes,
) -> None:
    now = utc_now_iso()
    digest = sha256_bytes(raw_bytes)
    conn.execute(
        """
        INSERT INTO documents (
            paper_id, doc_role, source_format, access_route, raw_path,
            raw_chars, sha256, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(paper_id, doc_role) DO UPDATE SET
            source_format = excluded.source_format,
            access_route = excluded.access_route,
            raw_path = excluded.raw_path,
            raw_chars = excluded.raw_chars,
            sha256 = excluded.sha256
        """,
        (paper_id, doc_role, source_format, access_route, str(raw_path), len(raw_bytes), digest, now),
    )


def run_fetch(
    conn: sqlite3.Connection,
    corpus_dir: Path,
    limit: int = 50,
    delay_sec: float = 0.4,
    no_proxy_elsevier: bool = True,
) -> dict[str, Any]:
    raw_dir = corpus_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    els_key = os.environ.get("ELSEVIER_API_KEY", "").strip()
    els_inst = os.environ.get("ELSEVIER_INST_TOKEN", "").strip()

    targets = conn.execute(
        """
        SELECT paper_id, doi, pmcid, oa_url, title
        FROM papers
        WHERE prefilter_status = 'keep' AND fetch_status IN ('pending', 'failed')
        ORDER BY priority_score DESC, paper_id ASC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()

    stats: dict[str, Any] = {"attempted": len(targets), "fetched": 0, "skipped_no_route": 0, "failed": 0, "details": []}
    now = utc_now_iso()

    for row in targets:
        pid = row["paper_id"]
        doi = (row["doi"] or "").strip()
        pmcid = (row["pmcid"] or "").strip()
        fetched_ok = False

        # 1. Prefer Europe PMC open-access JATS XML
        if pmcid:
            code, payload = fetch_europepmc_xml(pmcid)
            if code == 200 and (b"<article" in payload or b"<body" in payload) and len(payload) > 1500:
                out_file = raw_dir / f"{pid}_{pmcid}.xml"
                out_file.write_bytes(payload)
                register_document(conn, pid, "main", "jats_xml", "europepmc_oa", out_file, payload)
                conn.execute(
                    "UPDATE papers SET fetch_status = 'fetched', updated_at = ? WHERE paper_id = ?",
                    (now, pid),
                )
                stats["fetched"] += 1
                stats["details"].append({"paper_id": pid, "route": "europepmc_oa", "bytes": len(payload)})
                fetched_ok = True

        # 2. Elsevier TDM API if DOI is 10.1016/... and key exists
        if not fetched_ok and doi.lower().startswith("10.1016/") and els_key:
            code, payload = fetch_elsevier_xml(doi, els_key, els_inst, no_proxy=no_proxy_elsevier)
            if code == 200 and b"<full-text-retrieval-response" in payload and len(payload) > 3000:
                out_file = raw_dir / f"{pid}_elsevier.xml"
                out_file.write_bytes(payload)
                register_document(conn, pid, "main", "elsevier_xml", "elsevier_tdm_api", out_file, payload)
                conn.execute(
                    "UPDATE papers SET fetch_status = 'fetched', updated_at = ? WHERE paper_id = ?",
                    (now, pid),
                )
                stats["fetched"] += 1
                stats["details"].append({"paper_id": pid, "route": "elsevier_tdm_api", "bytes": len(payload)})
                fetched_ok = True
            else:
                conn.execute(
                    "UPDATE papers SET fetch_status = 'failed', updated_at = ? WHERE paper_id = ?",
                    (now, pid),
                )
                stats["failed"] += 1
                stats["details"].append({"paper_id": pid, "route": "elsevier_tdm_api", "http_status": code})
                continue

        if not fetched_ok:
            if not pmcid and not (doi.lower().startswith("10.1016/") and els_key):
                conn.execute(
                    "UPDATE papers SET fetch_status = 'no_api_route', updated_at = ? WHERE paper_id = ?",
                    (now, pid),
                )
                stats["skipped_no_route"] += 1
            else:
                conn.execute(
                    "UPDATE papers SET fetch_status = 'failed', updated_at = ? WHERE paper_id = ?",
                    (now, pid),
                )
                stats["failed"] += 1

        if delay_sec > 0:
            time.sleep(delay_sec)

    conn.commit()
    return stats
