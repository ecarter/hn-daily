"""Settings: config.toml (tracked defaults) with config.local.toml (gitignored, optional) laid over it."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = ROOT / "config.toml"
LOCAL = ROOT / "config.local.toml"


def merge(base: dict, over: dict) -> dict:
    """Keys in `over` replace those in `base`; tables merge key by key, lists and values are replaced whole."""
    out = dict(base)
    for k, v in over.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load(defaults: Path = DEFAULTS, local: Path = LOCAL) -> dict:
    cfg = tomllib.loads(defaults.read_text())
    if local.exists():
        cfg = merge(cfg, tomllib.loads(local.read_text()))
    return cfg


if __name__ == "__main__":
    # `python -m hn_daily.config KEY` prints one setting, for tools/deploy.sh. Lists print one item per line.
    import sys

    value = load().get(sys.argv[1], "") if len(sys.argv) > 1 else ""
    print("\n".join(map(str, value)) if isinstance(value, list) else value)
