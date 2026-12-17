"""旧デザインだった /works/ /stickers/ /apps/<slug>/ を、トップと同じ見た目・日本語の表記にそろえる（2026-12-17）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_apps
import pages_stickers
import pages_works


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def test_stickers_list_breadcrumb_is_japanese_and_has_no_english_label():
    h = pages_stickers.build()["/stickers/"]
    crumb = h.split('class="crumb"')[1].split("</div>")[0]
    assert "/ stickers" not in crumb and "つくったもの" in crumb and "LINEスタンプ" in crumb
    assert "LINE STICKER" not in h and "[ 01 ]" not in h


def test_sticker_detail_has_no_english_label():
    out = pages_stickers.build_details()
    assert out
    for path, h in out.items():
        assert "LINE STICKER" not in h and "[ 01 ]" not in h, path


def test_works_has_no_featured_label(tmp_path):
    h = pages_works.build(tmp_path)["/works/"]
    assert "FEATURED" not in h


def test_app_detail_breadcrumb_uses_name_not_slug():
    out = pages_apps.build()
    assert out
    for path, h in out.items():
        slug = path.strip("/").split("/")[-1]
        crumb = h.split('class="crumb"')[1].split("</div>")[0]
        assert not crumb.endswith(f"/ {slug}"), path
