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


def test_stickers_list_heading_loses_gt_marker_in_css():
    css = (Path(__file__).resolve().parent.parent / "assets/css/site.css").read_text(encoding="utf-8")
    assert ".zhead h1.hh.hs::before" in css and "content: none" in css.split(".zhead h1.hh.hs::before")[1].split("}")[0]


def test_feed_strips_control_characters():
    import datetime
    import xml.etree.ElementTree as ET
    from tests.test_pages_top import col
    import feed
    root = Path(__file__).resolve().parent
    # 制御文字の除去は _clean で行う
    assert feed._clean("a\x08b\x0bc\td\n") == "abc\td\n"


def test_cut_index_description_matches_what_is_shown():
    import pages_cut
    src = (Path(__file__).resolve().parent.parent / "tools/pages_cut.py").read_text(encoding="utf-8")
    assert "これまでの1カットを新しい順に並べています" not in src
