import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))


import pytest


@pytest.fixture(autouse=True)
def _no_publish_until(monkeypatch):
    """プレオープン用の LUBITA_PUBLISH_UNTIL が環境に残っていても、各テストの結果が変わらないようにする。"""
    monkeypatch.delenv("LUBITA_PUBLISH_UNTIL", raising=False)
