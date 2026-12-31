#!/usr/bin/env python3
"""
paper2db: Zero-dependency cross-disciplinary literature database CLI.
Offloads retrieval, pre-filtering, XML/table compression, batch packing,
and verbatim numeric grounding audit from the LLM to deterministic Python.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

from lib.auditor import run_audit, run_ingest
from lib.config import load_domain_pack, load_env_files, resolve_builtin_pack
from lib.db import connect_db, init_schema, upsert_paper
from lib.fetcher import run_fetch
from lib.packer import run_pack
from lib.prefilter import run_prefilter
from lib.searcher import search_crossref, search_europepmc, search_openalex
from lib.squeezer import run_squeeze


def _paths(workspace: Path) -> tuple[Path, Path, Path]:
    db_path = workspace / "db" / "paper2db.sqlite"
    corpus_dir = workspace / "corpus"
    exports_dir = workspace / "exports"
    return db_path, corpus_dir, exports_dir


def _resolve_pack(args: argparse.Namespace, workspace: Path) -> tuple[dict, Path]:
    pack_arg = getattr(args, "pack", None)
    if pack_arg:
        pack_json = resolve_builtin_pack(pack_arg, SKILL_ROOT)
    else:
        local_json = workspace / "domain.json"
        if not local_json.is_file():
            raise FileNotFoundError(
                f"No domain.json in workspace ({workspace}) and --pack not specified. Run `init --pack <name>` first."
            )
        pack_json = local_json
    return load_domain_pack(pack_json), pack_json.parent


def cmd_init(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    ws.mkdir(parents=True, exist_ok=True)
    db_path, corpus_dir, exports_dir = _paths(ws)
    corpus_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    pack_json = resolve_builtin_pack(args.pack, SKILL_ROOT)
    target_json = ws / "domain.json"
    target_json.write_text(pack_json.read_text(encoding="utf-8"), encoding="utf-8")

    enricher_src = pack_json.parent / "enricher.py"
    if enricher_src.is_file():
        (ws / "enricher.py").write_text(enricher_src.read_text(encoding="utf-8"), encoding="utf-8")

    conn = connect_db(db_path)
    init_schema(conn)
    conn.close()
    print(json.dumps({"status": "initialized", "workspace": str(ws), "domain_pack": str(pack_json)}, ensure_ascii=False))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    load_env_files([ws, SKILL_ROOT, Path.cwd()])
    db_path, _, _ = _paths(ws)
    conn = connect_db(db_path)
    init_schema(conn)

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    all_records = []
    counts = {}

    if "europepmc" in sources:
        recs = search_europepmc(args.query, limit=args.limit, open_access_only=args.oa_only)
        counts["europepmc"] = len(recs)
        all_records.extend(recs)
    if "openalex" in sources:
        recs = search_openalex(args.query, limit=args.limit, year_from=args.year_from)
        counts["openalex"] = len(recs)
        all_records.extend(recs)
    if "crossref" in sources:
        recs = search_crossref(args.query, limit=args.limit, year_from=args.year_from)
        counts["crossref"] = len(recs)
        all_records.extend(recs)

    for rec in all_records:
        upsert_paper(conn, rec, prefix=args.prefix)
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
    conn.close()
    print(json.dumps({"fetched_by_source": counts, "total_unique_papers": total}, ensure_ascii=False))
    return 0


def cmd_prefilter(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    domain_cfg, _ = _resolve_pack(args, ws)
    db_path, _, _ = _paths(ws)
    conn = connect_db(db_path)
    res = run_prefilter(conn, domain_cfg)
    conn.close()
    print(json.dumps({"prefilter": res}, ensure_ascii=False))
    return 0


def cmd_fetch(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    load_env_files([ws, SKILL_ROOT, Path.cwd()])
    db_path, corpus_dir, _ = _paths(ws)
    conn = connect_db(db_path)
    res = run_fetch(conn, corpus_dir, limit=args.limit, delay_sec=args.delay, no_proxy_elsevier=not args.use_proxy)
    conn.close()
    print(json.dumps(res, ensure_ascii=False))
    return 0


def cmd_squeeze(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    domain_cfg, _ = _resolve_pack(args, ws)
    db_path, corpus_dir, _ = _paths(ws)
    conn = connect_db(db_path)
    res = run_squeeze(conn, corpus_dir, domain_cfg, max_chars_per_paper=args.max_chars)
    conn.close()
    print(json.dumps(res, ensure_ascii=False))
    return 0


def cmd_pack(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    domain_cfg, _ = _resolve_pack(args, ws)
    db_path, corpus_dir, _ = _paths(ws)
    conn = connect_db(db_path)
    res = run_pack(conn, corpus_dir, domain_cfg, batch_size=args.batch_size, max_packet_chars=args.max_packet_chars)
    conn.close()
    print(json.dumps(res, ensure_ascii=False))
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    domain_cfg, pack_dir = _resolve_pack(args, ws)
    db_path, corpus_dir, exports_dir = _paths(ws)
    # Prefer workspace enricher.py if copied there
    effective_pack_dir = ws if (ws / "enricher.py").is_file() else pack_dir
    conn = connect_db(db_path)
    res = run_ingest(
        conn,
        corpus_dir,
        exports_dir,
        domain_cfg,
        effective_pack_dir,
        min_grounding=args.min_grounding,
        min_quote_sim=args.min_quote_sim,
    )
    conn.close()
    print(json.dumps(res, ensure_ascii=False))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    ws = Path(args.workspace).resolve()
    domain_cfg, _ = _resolve_pack(args, ws)
    db_path, _, exports_dir = _paths(ws)
    conn = connect_db(db_path)
    res = run_audit(conn, domain_cfg, exports_dir)
    conn.close()
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="paper2db", description="Cross-disciplinary low-token literature database CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize workspace with a domain pack")
    p_init.add_argument("--workspace", required=True)
    p_init.add_argument("--pack", default="_template", help="Domain pack name or path to domain.json")
    p_init.set_defaults(func=cmd_init)

    p_search = sub.add_parser("search", help="Search OpenAlex / Crossref / EuropePMC")
    p_search.add_argument("--workspace", required=True)
    p_search.add_argument("--query", required=True)
    p_search.add_argument("--sources", default="europepmc,openalex,crossref")
    p_search.add_argument("--limit", type=int, default=20)
    p_search.add_argument("--year-from", type=int, default=None)
    p_search.add_argument("--oa-only", action="store_true")
    p_search.add_argument("--prefix", default="P")
    p_search.set_defaults(func=cmd_search)

    p_pf = sub.add_parser("prefilter", help="Run zero-token regex prefilter")
    p_pf.add_argument("--workspace", required=True)
    p_pf.add_argument("--pack", default=None)
    p_pf.set_defaults(func=cmd_prefilter)

    p_fetch = sub.add_parser("fetch", help="Fetch legal full-text XML (EuropePMC / Elsevier TDM)")
    p_fetch.add_argument("--workspace", required=True)
    p_fetch.add_argument("--limit", type=int, default=50)
    p_fetch.add_argument("--delay", type=float, default=0.35)
    p_fetch.add_argument("--use-proxy", action="store_true")
    p_fetch.set_defaults(func=cmd_fetch)

    p_sq = sub.add_parser("squeeze", help="Parse XML/PDF, extract TSV tables, trim boilerplate")
    p_sq.add_argument("--workspace", required=True)
    p_sq.add_argument("--pack", default=None)
    p_sq.add_argument("--max-chars", type=int, default=16000)
    p_sq.set_defaults(func=cmd_squeeze)

    p_pk = sub.add_parser("pack", help="Pack squeezed papers into multi-paper Batch Packets")
    p_pk.add_argument("--workspace", required=True)
    p_pk.add_argument("--pack", default=None)
    p_pk.add_argument("--batch-size", type=int, default=5)
    p_pk.add_argument("--max-packet-chars", type=int, default=48000)
    p_pk.set_defaults(func=cmd_pack)

    p_in = sub.add_parser("ingest", help="Validate, ground-check, enrich, and export extracted JSONs")
    p_in.add_argument("--workspace", required=True)
    p_in.add_argument("--pack", default=None)
    p_in.add_argument("--min-grounding", type=float, default=0.75)
    p_in.add_argument("--min-quote-sim", type=float, default=0.85)
    p_in.set_defaults(func=cmd_ingest)

    p_au = sub.add_parser("audit", help="Run integrity, token-reduction, and grounding audit")
    p_au.add_argument("--workspace", required=True)
    p_au.add_argument("--pack", default=None)
    p_au.set_defaults(func=cmd_audit)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
