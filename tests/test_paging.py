import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import paging


def test_paginate_sizes():
    assert [len(p) for p in paging.paginate(list(range(57)), 20)] == [20, 20, 17]


def test_paginate_no_empty_last_page():
    assert len(paging.paginate(list(range(40)), 20)) == 2


def test_paginate_empty():
    assert paging.paginate([], 20) == []


def test_page_path():
    assert paging.page_path("/series/x/", 1) == "/series/x/"
    assert paging.page_path("/series/x/", 2) == "/series/x/page/2/"


def test_pager_html_single_page_empty():
    assert paging.pager_html("/series/x/", 1, 1) == ""


def test_pager_html_middle():
    h = paging.pager_html("/series/x/", 2, 3)
    assert 'aria-label="ページ送り"' in h
    assert 'href="/series/x/"' in h
    assert 'href="/series/x/page/3/"' in h
    assert 'aria-current="page"' in h
    assert 'href="/series/x/page/2/"' not in h
    assert "前へ" in h and "次へ" in h


def test_pager_html_edges():
    first = paging.pager_html("/s/", 1, 3)
    assert "前へ" not in first and "次へ" in first
    last = paging.pager_html("/s/", 3, 3)
    assert "次へ" not in last and "前へ" in last


def test_page_title():
    assert paging.page_title("連載", 1) == "連載"
    assert paging.page_title("連載", 2) == "連載（2ページ目）"
