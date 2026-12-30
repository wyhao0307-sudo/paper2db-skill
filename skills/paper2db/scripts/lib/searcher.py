from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


def http_get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 35,
    retries: int = 3,
) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": "paper2db-skill/1.0 (mailto:research@example.org)"},
        method="GET",
    )
    last_err = ""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
                return resp.status, json.loads(body)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            try:
                return exc.code, json.loads(body)
            except Exception:
                return exc.code, {"error": body[:300]}
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = str(exc)
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
    return 0, {"error": last_err}


def decode_openalex_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    if not inv_idx:
        return ""
    max_pos = max((pos for positions in inv_idx.values() for pos in positions), default=-1)
    if max_pos < 0:
        return ""
    words = [""] * (max_pos + 1)
    for word, positions in inv_idx.items():
        for pos in positions:
            words[pos] = word
    return " ".join(w for w in words if w).strip()


def search_openalex(query: str, limit: int = 20, year_from: int | None = None) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "search": query,
        "per-page": str(min(max(limit, 1), 100)),
        "sort": "cited_by_count:desc",
    }
    filters = ["type:article"]
    if year_from:
        filters.append(f"publication_year:>={year_from}")
    params["filter"] = ",".join(filters)
    mailto = os.environ.get("OPENALEX_MAILTO", "").strip()
    if mailto:
        params["mailto"] = mailto

    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    code, data = http_get_json(url)
    if code != 200:
        raise RuntimeError(f"OpenAlex HTTP {code}: {data}")

    records: list[dict[str, Any]] = []
    for w in data.get("results", []):
        doi = (w.get("doi") or "").replace("https://doi.org/", "").strip()
        src = (w.get("primary_location") or {}).get("source") or {}
        oa_info = w.get("open_access") or {}
        ids = w.get("ids") or {}
        pmcid = (ids.get("pmcid") or "").rstrip("/").split("/")[-1]
        pmid = (ids.get("pmid") or "").rstrip("/").split("/")[-1]
        authors = [
            a.get("author", {}).get("display_name", "")
            for a in (w.get("authorships") or [])[:6]
            if a.get("author", {}).get("display_name")
        ]
        records.append(
            {
                "source_api": "OpenAlex",
                "title": (w.get("title") or "").strip(),
                "year": w.get("publication_year"),
                "journal": src.get("display_name") or "",
                "doi": doi,
                "pmcid": pmcid if pmcid.startswith("PMC") else "",
                "pmid": pmid if pmid.isdigit() else "",
                "cited_by": w.get("cited_by_count") or 0,
                "is_oa": bool(oa_info.get("is_oa")),
                "oa_url": oa_info.get("oa_url") or "",
                "authors": "; ".join(authors),
                "abstract": decode_openalex_abstract(w.get("abstract_inverted_index")),
            }
        )
    return records


def search_crossref(query: str, limit: int = 20, year_from: int | None = None) -> list[dict[str, Any]]:
    params: dict[str, str] = {
        "query": query,
        "rows": str(min(max(limit, 1), 100)),
        "sort": "relevance",
    }
    if year_from:
        params["filter"] = f"from-pub-date:{year_from}-01-01,type:journal-article"
    else:
        params["filter"] = "type:journal-article"
    mailto = os.environ.get("OPENALEX_MAILTO", "").strip()
    if mailto:
        params["mailto"] = mailto

    url = "https://api.crossref.org/works?" + urllib.parse.urlencode(params)
    code, data = http_get_json(url)
    if code != 200:
        raise RuntimeError(f"Crossref HTTP {code}: {data}")

    records: list[dict[str, Any]] = []
    for item in data.get("message", {}).get("items", []):
        titles = item.get("title") or []
        title = titles[0].strip() if titles else ""
        issued = (item.get("issued") or {}).get("date-parts") or [[None]]
        year = issued[0][0] if issued and issued[0] else None
        containers = item.get("container-title") or []
        journal = containers[0].strip() if containers else ""
        authors = []
        for a in (item.get("author") or [])[:6]:
            full = f"{a.get('given', '')} {a.get('family', '')}".strip()
            if full:
                authors.append(full)
        raw_abs = re.sub(r"<[^>]+>", " ", item.get("abstract") or "").strip()
        raw_abs = re.sub(r"\s+", " ", raw_abs)
        records.append(
            {
                "source_api": "Crossref",
                "title": title,
                "year": year,
                "journal": journal,
                "doi": (item.get("DOI") or "").strip(),
                "pmcid": "",
                "pmid": "",
                "cited_by": item.get("is-referenced-by-count") or 0,
                "is_oa": False,
                "oa_url": item.get("URL") or "",
                "authors": "; ".join(authors),
                "abstract": raw_abs,
            }
        )
    return records


def search_europepmc(query: str, limit: int = 20, open_access_only: bool = False) -> list[dict[str, Any]]:
    q = f"({query}) AND OPEN_ACCESS:Y" if open_access_only else query
    params = {
        "query": q,
        "resultType": "core",
        "format": "json",
        "pageSize": str(min(max(limit, 1), 100)),
    }
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode(params)
    code, data = http_get_json(url)
    if code != 200:
        raise RuntimeError(f"EuropePMC HTTP {code}: {data}")

    records: list[dict[str, Any]] = []
    for item in data.get("resultList", {}).get("result", []):
        pmcid = (item.get("pmcid") or "").strip()
        is_oa = str(item.get("isOpenAccess", "N")).upper() == "Y" or bool(pmcid)
        raw_abs = re.sub(r"<[^>]+>", " ", item.get("abstractText") or "").strip()
        raw_abs = re.sub(r"\s+", " ", raw_abs)
        oa_url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmcid}/fullTextXML" if pmcid else ""
        records.append(
            {
                "source_api": "EuropePMC",
                "title": (item.get("title") or "").strip().rstrip("."),
                "year": int(item["pubYear"]) if str(item.get("pubYear", "")).isdigit() else None,
                "journal": (item.get("journalTitle") or "").strip(),
                "doi": (item.get("doi") or "").strip(),
                "pmcid": pmcid,
                "pmid": (item.get("pmid") or "").strip(),
                "cited_by": int(item.get("citedByCount") or 0),
                "is_oa": is_oa,
                "oa_url": oa_url,
                "authors": (item.get("authorString") or "").strip(),
                "abstract": raw_abs,
            }
        )
    return records
