import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import feed
import lib
from content import today_jst
from tests.test_pages_top import TODAY, col, cut, ser

NS = {"a": "http://www.w3.org/2005/Atom"}


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", TODAY)


def _entries(xml):
    return ET.fromstring(xml).findall("a:entry", NS)


def test_feed_newest_first_no_future(tmp_path):
    col(tmp_path, "2027-01-10-a", "2027-01-10", title="古いコラム")
    ser(tmp_path, "2027-01-15-b", "2027-01-15", title="新しい連載")
    cut(tmp_path, "2027-01-18-c", "2027-01-18", title="一番新しいカット")
    col(tmp_path, "2027-02-01-z", "2027-02-01", title="未来のコラム")   # TODAY=2027-01-20 より先
    xml = feed.build_feed(tmp_path, today_jst())
    titles = [e.find("a:title", NS).text for e in _entries(xml)]
    assert titles == ["一番新しいカット", "新しい連載", "古いコラム"]


def test_feed_limit_30_and_links(tmp_path):
    for i in range(1, 36):
        col(tmp_path, f"2026-12-{i:02d}-x" if i <= 31 else f"2027-01-{i-31:02d}-x", f"2026-12-{i:02d}" if i <= 31 else f"2027-01-{i-31:02d}", title=f"題{i}")
    es = _entries(feed.build_feed(tmp_path, today_jst()))
    assert len(es) == 30
    assert es[0].find("a:link", NS).get("href").startswith("https://lubitaworks.com/column/")


def test_feed_escapes_special_characters(tmp_path):
    col(tmp_path, "2027-01-10-a", "2027-01-10", title="A & B <tag>")
    xml = feed.build_feed(tmp_path, today_jst())     # XMLとして解析できる（壊れていない）
    assert _entries(xml)[0].find("a:title", NS).text == "A & B <tag>"


def test_feed_has_no_body_text(tmp_path):
    col(tmp_path, "2027-01-10-a", "2027-01-10", body="ひみつの本文ABC")
    assert "ひみつの本文ABC" not in feed.build_feed(tmp_path, today_jst())


def test_page_declares_feed_and_footer_links():
    h = lib.page(title="t", desc="d", path="/x/", body="")
    assert '<link rel="alternate" type="application/atom+xml"' in h and 'href="/feed.xml"' in h
    foot = h[h.index("<footer"):]
    assert "https://x.com/LUBITAWORKS" in foot and 'href="/feed.xml"' in foot
