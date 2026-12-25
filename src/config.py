"""Configuration loader & path resolver for the MT-HFVRPTW pipeline."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "default.json"


def load_config(config_path: Optional[str | Path] = None) -> Dict[str, Any]:
    """Load JSON configuration file and validate required top-level sections."""
    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH
    if not path.is_absolute():
        candidate = PROJECT_ROOT / path
        if candidate.exists():
            path = candidate
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with path.open("r", encoding="utf-8") as f:
        cfg: Dict[str, Any] = json.load(f)

    for section in ("depot", "routing", "shifts", "ga", "paths"):
        if section not in cfg:
            raise ValueError(f"Missing required config section: {section!r}")
    if not cfg["shifts"]:
        raise ValueError("Config 'shifts' list must contain at least one shift definition.")
    return cfg


def resolve_path(raw_path: str | Path, base_dir: Path = PROJECT_ROOT) -> Path:
    """Resolve a path relative to project root unless already absolute or existing in CWD."""
    p = Path(raw_path)
    if p.is_absolute():
        return p
    if p.exists():
        return p.resolve()
    return (base_dir / p).resolve()
