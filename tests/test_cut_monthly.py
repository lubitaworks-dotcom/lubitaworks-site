import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_cut
from tests.test_pages_top import TODAY, write


@pytest.fixture(autouse=True)
def _today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", TODAY)    # 2027-01-20


def mk(root, slug, date, title="カット題", summary=""):
    extra = {"summary": summary} if summary else {}
    write(root, f"cut/{slug}.md", date, title, "cut", "解説です。", film="作品名", year="1950", director="監督名", **extra)


def seed(root):
    """2026-11 に2件、2026-12 に5件、2027-01 に8件（01-01〜01-08）＝15件。未来（01-25）が1件。"""
    for d in (3, 4):
        mk(root, f"2026-11-0{d}-a", f"2026-11-0{d}", title=f"十一月{d}")
    for d in range(1, 6):
        mk(root, f"2026-12-0{d}-b", f"2026-12-0{d}", title=f"十二月{d}")
    for d in range(1, 9):
        mk(root, f"2027-01-0{d}-c", f"2027-01-0{d}", title=f"一月{d}")
    mk(root, "2027-01-25-z", "2027-01-25", title="未来のカット")


def cards(h):
    return len(re.findall(r'class="acard[ "]', h))


def test_index_shows_latest_12_and_month_chips(tmp_path):
    seed(tmp_path)
    out = pages_cut.build(tmp_path)
    h = out["/cut/"]
    assert cards(h) == 12 and "一月8" in h and "十二月2" in h and "十二月1<" not in h
    chips = re.findall(r'<a href="(/cut/\d{4}-\d{2}/)"', h)
    assert chips == ["/cut/2027-01/", "/cut/2026-12/", "/cut/2026-11/"]     # 新しい月が先。空の月・未来の月はない


def test_month_pages_list_whole_month(tmp_path):
    seed(tmp_path)
    out = pages_cut.build(tmp_path)
    assert cards(out["/cut/2027-01/"]) == 8 and cards(out["/cut/2026-12/"]) == 5 and cards(out["/cut/2026-11/"]) == 2
    assert "未来のカット" not in out["/cut/2027-01/"]
    assert "/cut/2027-02/" not in out
    assert "2026年12月" in out["/cut/2026-12/"] and 'aria-current="page"' in out["/cut/2026-12/"]


def test_article_urls_unchanged(tmp_path):
    seed(tmp_path)
    out = pages_cut.build(tmp_path)
    assert "/cut/2027-01-03-c/" in out and "/cut/2026-11-03-a/" in out


def test_description_has_film_year_director_and_length(tmp_path):
    mk(tmp_path, "2027-01-03-c", "2027-01-03", summary="短い一言")
    h = pages_cut.build(tmp_path)["/cut/2027-01-03-c/"]
    d = re.search(r'<meta name="description" content="([^"]*)"', h).group(1)
    assert "作品名" in d and "1950" in d and "監督名" in d and "短い一言" in d and len(d) >= 50
