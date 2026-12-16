"""Settings for the research engine: one JSON file, overridable, no keys in it.

Keys are read from the environment only (`YOUTUBE_API_KEY`,
`GEMINI_API_KEY`), never from this file and never written anywhere.
Research data lives in its own folder (`$VIBECUT_RESEARCH`, default
`~/.vibecut-research`), apart from `$VIBECUT_CACHE` where a creator's
footage and projects are: the two never share a directory.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = HERE / "config.default.json"
LIBRARY_DIR = HERE / "library"


def load(path: str | None = None, **over) -> dict:
    """The defaults, then the file named (or `$VIBECUT_RESEARCH_CONFIG`), then `over`."""
    cfg = json.loads(DEFAULT.read_text())
    extra = path or os.environ.get("VIBECUT_RESEARCH_CONFIG")
    if extra:
        _merge(cfg, json.loads(Path(extra).read_text()))
    _merge(cfg, {k: v for k, v in over.items() if v is not None})
    return cfg


def _merge(a: dict, b: dict) -> None:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v


def data_dir(cfg: dict | None = None) -> Path:
    p = Path(os.environ.get("VIBECUT_RESEARCH") or (cfg or {}).get("data_dir") or "~/.vibecut-research").expanduser()
    cache = os.environ.get("VIBECUT_CACHE")
    if cache and (p == Path(cache).expanduser() or Path(cache).expanduser() in p.parents):
        raise ValueError("research data must not live inside the creator's cache (VIBECUT_CACHE)")
    p.mkdir(parents=True, exist_ok=True)
    return p


def key(name: str) -> str | None:
    """An API key from the environment, or None. Never logged, never stored."""
    return os.environ.get(name) or None


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(path)
