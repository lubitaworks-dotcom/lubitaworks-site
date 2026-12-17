import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_column
import pages_cut
import pages_series
from tests.test_pages_top import TODAY, col, cut, ser


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", TODAY)


def _page(out, slug):
    return next(h for k, h in out.items() if slug in k and k.endswith("/"))


def _ld(h):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
    return json.loads(m.group(1)) if m else None


@pytest.mark.parametrize("kind", ["column", "series", "cut"])
def test_article_pages_have_article_meta_and_blurb(tmp_path, kind):
    if kind == "column":
        col(tmp_path, "2027-01-10-a", "2027-01-10", title="題A")
        h = _page(pages_column.build(tmp_path), "2027-01-10-a")
    elif kind == "series":
        ser(tmp_path, "2027-01-10-a", "2027-01-10", title="題A")
        h = _page(pages_series.build(tmp_path), "2027-01-10-a")
    else:
        cut(tmp_path, "2027-01-10-a", "2027-01-10", title="題A")
        h = _page(pages_cut.build(tmp_path), "2027-01-10-a")
    assert 'property="og:type" content="article"' in h
    ld = _ld(h)
    assert ld["@type"] == "Article" and ld["headline"] == "題A" and ld["datePublished"] == "2027-01-10"
    assert ld["publisher"]["name"] == "LUBITA WORKS"
    assert 'class="site-blurb"' in h and 'href="/feed.xml"' in h


def test_series_article_lists_other_episodes_of_same_program(tmp_path):
    for i in range(1, 6):
        ser(tmp_path, f"2027-01-0{i}-s", f"2027-01-0{i}", title=f"話{i}")
    ser(tmp_path, "2027-01-09-t", "2027-01-09", prog="machikado-no-mise", title="別企画")
    h = _page(pages_series.build(tmp_path), "2027-01-03-s")
    block = h[h.index('class="rd-more"'):]
    assert block.count("<li>") == 3 and "話3<" not in block and "別企画" not in block


def test_series_single_episode_has_no_more_block(tmp_path):
    ser(tmp_path, "2027-01-03-s", "2027-01-03", title="ひとつだけ")
    assert 'class="rd-more"' not in _page(pages_series.build(tmp_path), "2027-01-03-s")


def test_cut_article_lists_other_cuts(tmp_path):
    for i in range(1, 6):
        cut(tmp_path, f"2027-01-0{i}-c", f"2027-01-0{i}", title=f"カット{i}")
    h = _page(pages_cut.build(tmp_path), "2027-01-03-c")
    block = h[h.index('class="rd-more"'):]
    assert block.count("<li>") == 3 and "カット3<" not in block


def test_jsonld_cannot_break_out_of_script(tmp_path):
    col(tmp_path, "2027-01-10-a", "2027-01-10", title="危ない</script><b>&題")
    h = _page(pages_column.build(tmp_path), "2027-01-10-a")
    ld_block = h[h.index('<script type="application/ld+json">'):]
    ld_block = ld_block[:ld_block.index("</script>") + len("</script>")]
    assert "<b>" not in ld_block and "&題" not in ld_block          # 生の記号が残らない
    assert _ld(h)["headline"] == "危ない</script><b>&題"           # JSONとしては元の題名に戻る


def test_series_index_shows_published_count(tmp_path):
    ser(tmp_path, "2027-01-03-s", "2027-01-03")
    ser(tmp_path, "2027-01-04-s", "2027-01-04")
    ser(tmp_path, "2027-02-04-f", "2027-02-04")          # 未来は数えない
    h = pages_series.build(tmp_path)["/series/"]
    assert re.search(r'<p class="ser-count">公開2本</p>', h)
    assert h.count('class="ser-count"') == 1             # 公開0本の企画には出さない
