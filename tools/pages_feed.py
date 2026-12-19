"""フィード /feed.xml（中身は feed.py）。build.py が pages_*.py の build() を全部集めるので、ここから出す。"""
from __future__ import annotations

from pathlib import Path

from content import publish_date_jst
from feed import build_feed

ROOT = Path(__file__).resolve().parent.parent


def build(root: Path = ROOT) -> dict[str, str]:
    return {"/feed.xml": build_feed(Path(root), publish_date_jst())}
