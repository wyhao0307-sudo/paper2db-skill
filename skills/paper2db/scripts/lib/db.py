from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect_db(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS papers (
            paper_id TEXT PRIMARY KEY,
            doi TEXT UNIQUE,
            pmcid TEXT,
            pmid TEXT,
            title TEXT NOT NULL,
            year INTEGER,
            journal TEXT,
            authors TEXT,
            cited_by INTEGER DEFAULT 0,
            is_oa INTEGER DEFAULT 0,
            oa_url TEXT,
            source_api TEXT,
            abstract TEXT,
            prefilter_status TEXT DEFAULT 'pending',
            prefilter_reason TEXT,
            priority_score REAL DEFAULT 0.0,
            fetch_status TEXT DEFAULT 'pending',
            squeeze_status TEXT DEFAULT 'pending',
            extract_status TEXT DEFAULT 'pending',
            is_off_topic INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS documents (
            doc_id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id TEXT NOT NULL REFERENCES papers(paper_id) ON DELETE CASCADE,
            doc_role TEXT NOT NULL,
            source_format TEXT NOT NULL,
            access_route TEXT NOT NULL,
            raw_path TEXT NOT NULL,
            squeezed_path TEXT,
            raw_chars INTEGER DEFAULT 0,
            squeezed_chars INTEGER DEFAULT 0,
            table_count INTEGER DEFAULT 0,
            sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(paper_id, doc_role)
        );

        CREATE TABLE IF NOT EXISTS compact_tables (
            table_id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id TEXT NOT NULL REFERENCES papers(paper_id) ON DELETE CASCADE,
            table_label TEXT,
            caption TEXT,
            tsv_text TEXT NOT NULL,
            row_count INTEGER DEFAULT 0,
            char_count INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS extracted_records (
            record_id INTEGER PRIMARY KEY AUTOINCREMENT,
            paper_id TEXT NOT NULL REFERENCES papers(paper_id) ON DELETE CASCADE,
            record_index INTEGER NOT NULL,
            dedup_hash TEXT NOT NULL,
            record_json TEXT NOT NULL,
            evidence_quote TEXT,
            numeric_grounding_ratio REAL DEFAULT 1.0,
            quote_grounding_score REAL DEFAULT 1.0,
            validation_status TEXT NOT NULL,
            validation_notes TEXT,
            created_at TEXT NOT NULL,
            UNIQUE(paper_id, dedup_hash)
        );

        CREATE TABLE IF NOT EXISTS audit_runs (
            run_id INTEGER PRIMARY KEY AUTOINCREMENT,
            domain_id TEXT NOT NULL,
            total_papers INTEGER,
            extracted_papers INTEGER,
            total_records INTEGER,
            avg_grounding_ratio REAL,
            raw_bytes_total INTEGER,
            squeezed_bytes_total INTEGER,
            reduction_pct REAL,
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
            paper_id UNINDEXED,
            title,
            abstract,
            content='papers',
            content_rowid='rowid'
        );

        CREATE TRIGGER IF NOT EXISTS papers_ai AFTER INSERT ON papers BEGIN
            INSERT INTO papers_fts(rowid, paper_id, title, abstract)
            VALUES (new.rowid, new.paper_id, new.title, COALESCE(new.abstract, ''));
        END;

        CREATE TRIGGER IF NOT EXISTS papers_ad AFTER DELETE ON papers BEGIN
            INSERT INTO papers_fts(papers_fts, rowid, paper_id, title, abstract)
            VALUES ('delete', old.rowid, old.paper_id, old.title, COALESCE(old.abstract, ''));
        END;

        CREATE TRIGGER IF NOT EXISTS papers_au AFTER UPDATE ON papers BEGIN
            INSERT INTO papers_fts(papers_fts, rowid, paper_id, title, abstract)
            VALUES ('delete', old.rowid, old.paper_id, old.title, COALESCE(old.abstract, ''));
            INSERT INTO papers_fts(rowid, paper_id, title, abstract)
            VALUES (new.rowid, new.paper_id, new.title, COALESCE(new.abstract, ''));
        END;
        """
    )
    # Lightweight forward-compatible column migration for existing SQLite files
    cols = {r[1] for r in conn.execute("PRAGMA table_info(extracted_records)").fetchall()}
    if "quote_grounding_score" not in cols:
        conn.execute("ALTER TABLE extracted_records ADD COLUMN quote_grounding_score REAL DEFAULT 1.0;")
    conn.commit()


def next_paper_id(conn: sqlite3.Connection, prefix: str = "P") -> str:
    rows = conn.execute("SELECT paper_id FROM papers").fetchall()
    max_num = 0
    for r in rows:
        pid = r["paper_id"]
        if pid.startswith(prefix) and pid[len(prefix) :].isdigit():
            max_num = max(max_num, int(pid[len(prefix) :]))
    return f"{prefix}{max_num + 1:04d}"


def upsert_paper(conn: sqlite3.Connection, rec: dict[str, Any], prefix: str = "P") -> str:
    now = utc_now_iso()
    doi = (rec.get("doi") or "").strip().lower() or None
    existing = None
    if doi:
        existing = conn.execute("SELECT paper_id FROM papers WHERE doi = ?", (doi,)).fetchone()
    if existing:
        pid = existing["paper_id"]
        conn.execute(
            """
            UPDATE papers SET
                pmcid = COALESCE(NULLIF(?, ''), pmcid),
                pmid = COALESCE(NULLIF(?, ''), pmid),
                cited_by = MAX(cited_by, ?),
                is_oa = MAX(is_oa, ?),
                oa_url = COALESCE(NULLIF(?, ''), oa_url),
                abstract = CASE WHEN LENGTH(COALESCE(abstract,'')) < LENGTH(COALESCE(?,'')) THEN ? ELSE abstract END,
                updated_at = ?
            WHERE paper_id = ?
            """,
            (
                rec.get("pmcid") or "",
                rec.get("pmid") or "",
                int(rec.get("cited_by") or 0),
                int(bool(rec.get("is_oa"))),
                rec.get("oa_url") or "",
                rec.get("abstract") or "",
                rec.get("abstract") or "",
                now,
                pid,
            ),
        )
        return pid

    pid = rec.get("paper_id") or next_paper_id(conn, prefix=prefix)
    conn.execute(
        """
        INSERT INTO papers (
            paper_id, doi, pmcid, pmid, title, year, journal, authors,
            cited_by, is_oa, oa_url, source_api, abstract, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            pid,
            doi,
            (rec.get("pmcid") or "").strip() or None,
            (rec.get("pmid") or "").strip() or None,
            (rec.get("title") or "").strip() or "Untitled",
            int(rec["year"]) if rec.get("year") else None,
            (rec.get("journal") or "").strip() or None,
            (rec.get("authors") or "").strip() or None,
            int(rec.get("cited_by") or 0),
            int(bool(rec.get("is_oa"))),
            (rec.get("oa_url") or "").strip() or None,
            rec.get("source_api") or "unknown",
            (rec.get("abstract") or "").strip() or None,
            now,
            now,
        ),
    )
    return pid
