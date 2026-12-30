"""Optional zero-dependency + RDKit-enhanced enricher for materials_catalysis."""

from __future__ import annotations

from typing import Any

COMMON_POLLUTANT_MW: dict[str, float] = {
    "bisphenol a": 228.29,
    "tetracycline": 444.43,
    "sulfamethoxazole": 253.28,
    "rhodamine b": 479.01,
    "methylene blue": 319.85,
    "phenol": 94.11,
    "4-chlorophenol": 128.56,
    "ciprofloxacin": 331.34,
    "diclofenac": 296.15,
    "ibuprofen": 206.28,
}


def enrich_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Normalize pollutant canonical name and attach molecular weight when available."""
    pname = (rec.get("pollutant_name") or "").strip().lower()
    if pname in COMMON_POLLUTANT_MW:
        rec["pollutant_mw_g_mol"] = COMMON_POLLUTANT_MW[pname]
    else:
        rec.setdefault("pollutant_mw_g_mol", None)
    return rec
