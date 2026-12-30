from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def load_env_files(search_dirs: list[Path]) -> None:
    """Load .env or env.txt from candidate directories without overriding existing env vars."""
    for directory in search_dirs:
        for fname in (".env", "env.txt"):
            fpath = directory / fname
            if not fpath.is_file():
                continue
            for raw in fpath.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_domain_pack(pack_path: Path) -> dict[str, Any]:
    """Load and validate a domain.json specification."""
    if pack_path.is_dir():
        pack_path = pack_path / "domain.json"
    if not pack_path.is_file():
        raise FileNotFoundError(f"Domain pack not found: {pack_path}")
    data = json.loads(pack_path.read_text(encoding="utf-8"))
    required_keys = ["domain_id", "display_name", "record_entity", "fields"]
    missing = [k for k in required_keys if k not in data]
    if missing:
        raise ValueError(f"Invalid domain.json ({pack_path}): missing keys {missing}")
    if not isinstance(data["fields"], list) or not data["fields"]:
        raise ValueError(f"Invalid domain.json ({pack_path}): 'fields' must be a non-empty list")
    return data


def resolve_builtin_pack(pack_name_or_path: str, skill_root: Path) -> Path:
    """Resolve either an explicit path to domain.json or a built-in pack folder name."""
    candidate = Path(pack_name_or_path)
    if candidate.exists():
        return candidate / "domain.json" if candidate.is_dir() else candidate
    builtin = skill_root / "domain_packs" / pack_name_or_path / "domain.json"
    if builtin.is_file():
        return builtin
    raise FileNotFoundError(
        f"Cannot resolve domain pack '{pack_name_or_path}'. Checked path and {builtin}"
    )
