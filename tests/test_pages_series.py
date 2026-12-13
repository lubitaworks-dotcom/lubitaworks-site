import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import content
import pages_series
from site_parts import home_href

MK, HI, TS, RK = "machikado-no-mise", "hitori-satsueijo", "tsumazuki-memo", "rokehan-nikki"


def write(root: Path, program: str, slug: str, date: str, title="題", kind="script", body=None, **fm):
    d = root / "content" / "series" / program
    d.mkdir(parents=True, exist_ok=True)
    head = f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n"
    for k, v in fm.items():
        head += f"{k}: {v}\n"
    if body is None:
        body = "**○ 喫茶店**\n\n_ト書き。_\n\n千鶴：どうも。\n\n柏木：ええ。\n\n千鶴：では。\n\n柏木：はい。\n" if kind == "script" else "本文です。\n"
    (d / f"{slug}.md").write_text(head + "---\n" + body, encoding="utf-8")


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def mk3(tmp_path):
    for i, d in enumerate(["2027-01-10", "2027-01-11", "2027-01-12"], 1):
        write(tmp_path, MK, f"ep{i}", d, title=f"第{i}話の題", season="1", season_title="はじまり", episode=i)


def test_future_episode_listed_as_upcoming_without_body(tmp_path):
    mk3(tmp_path)
    write(tmp_path, MK, "zz-secret-slug", "2027-02-03", title="ひみつ未公開タイトル", season="1",
          season_title="はじまり", episode=4, body="未公開の本文ひみつ\n")
    out = pages_series.build(tmp_path)
    assert "/series/machikado-no-mise/zz-secret-slug/" not in out
    allhtml = "".join(out.values())
    for leak in ("ひみつ未公開タイトル", "zz-secret-slug", "未公開の本文ひみつ"):
        assert leak not in allhtml
    page = out["/series/machikado-no-mise/"]
    assert "第4話" in page and "公開予定 2027年2月3日" in page
    assert "/sitemap" not in page


def test_upcoming_has_only_date_fields(tmp_path):
    write(tmp_path, MK, "x", "2027-02-03", title="T", season="1", episode=4)
    ups = content.load_upcoming(tmp_path)
    assert [(u.program, u.season, u.episode, str(u.date)) for u in ups] == [(MK, "1", 4, "2027-02-03")]
    assert set(vars(ups[0])) == {"program", "season", "episode", "date"}
    with pytest.raises(Exception):
        ups[0].title = "x"


def test_machikado_has_no_app_card(tmp_path):
    mk3(tmp_path)
    write(tmp_path, HI, "h1", "2027-01-10", title="撮影所の話", kind="column", app="zettai-lock", body="本文\n")
    out = pages_series.build(tmp_path)
    assert "app-card" not in out["/series/machikado-no-mise/ep1/"]
    assert 'class="app-card"' in out["/series/hitori-satsueijo/h1/"]


def test_script_with_app_is_rejected(tmp_path):
    write(tmp_path, MK, "ep1", "2027-01-10", season="1", episode=1, app="zettai-lock")
    with pytest.raises(ValueError, match="ep1"):
        pages_series.build(tmp_path)


def test_script_page_is_single_column(tmp_path):
    mk3(tmp_path)
    h = pages_series.build(tmp_path)["/series/machikado-no-mise/ep2/"]
    assert 'class="series-single"' in h
    assert "col-image" not in h
    assert "sc-line" in h and "sc-slug" in h and "sc-dir" in h
    assert "第1弾（はじまり）" in h and "第2話" in h
    assert 'href="/series/machikado-no-mise/"' in h


def test_script_with_image_shows_hero_under_title(tmp_path):
    img = tmp_path / "assets/img/series/mk1-ep1.webp"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"RIFF")
    write(tmp_path, MK, "ep1", "2027-01-10", title="第1話の題", season="1", season_title="はじまり", episode=1,
          image="/assets/img/series/mk1-ep1.webp")
    write(tmp_path, MK, "ep2", "2027-01-11", title="第2話の題", season="1", season_title="はじまり", episode=2)
    out = pages_series.build(tmp_path)
    a, b = out["/series/machikado-no-mise/ep1/"], out["/series/machikado-no-mise/ep2/"]
    assert 'class="ep-hero"' in a and "/assets/img/series/mk1-ep1.webp" in a
    assert a.index("<h1>") < a.index('class="ep-hero"') < a.index('class="prose sc-body"')
    assert "ep-hero" not in b


def test_program_page_episode_list_shows_thumbnails(tmp_path):
    img = tmp_path / "assets/img/series/mk1-ep1.webp"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"RIFF")
    write(tmp_path, MK, "ep1", "2027-01-10", title="第1話の題", season="1", season_title="はじまり", episode=1,
          image="/assets/img/series/mk1-ep1.webp")
    write(tmp_path, MK, "ep2", "2027-01-11", title="第2話の題", season="1", season_title="はじまり", episode=2)
    h = pages_series.build(tmp_path)["/series/machikado-no-mise/"]
    assert h.count('class="ep-thumb"') == 1 and "/assets/img/series/mk1-ep1.webp" in h
    assert re.search(r'class="ep-thumb"><img[^>]*src="/assets/img/series/mk1-ep1.webp" alt="" width="1280" height="720" loading="lazy">', h)
    assert h.index("第1話の題") > h.index("ep-thumb")


def test_prev_next_links(tmp_path):
    mk3(tmp_path)
    out = pages_series.build(tmp_path)
    h = out["/series/machikado-no-mise/ep2/"]
    assert 'href="/series/machikado-no-mise/ep1/"' in h and 'href="/series/machikado-no-mise/ep3/"' in h
    assert "連載の一覧" in h
    assert "colnav-next" not in out["/series/machikado-no-mise/ep3/"]
    assert "colnav-prev" not in out["/series/machikado-no-mise/ep1/"]


def test_program_without_articles(tmp_path):
    out = pages_series.build(tmp_path)
    for slug in (HI, MK, TS, RK):
        assert f"/series/{slug}/" in out
        assert "準備中" in out[f"/series/{slug}/"]
    assert "準備中" in out["/series/"]


def test_series_index_shows_latest(tmp_path):
    mk3(tmp_path)
    write(tmp_path, MK, "ep9", "2027-03-01", title="未来の話", season="1", episode=9)
    write(tmp_path, HI, "h1", "2027-01-05", title="古い撮影所", kind="column")
    write(tmp_path, HI, "h2", "2027-01-15", title="新しい撮影所", kind="column")
    h = pages_series.build(tmp_path)["/series/"]
    assert "新しい撮影所" in h and "古い撮影所" not in h
    assert "第3話の題" in h and "未来の話" not in h
    assert h.index("ひとり撮影所") < h.index("Cafe de 桃色")
    assert 'Cafe de 桃色<small class="ser-sub">全5話完結のショートストーリー</small>' in h
    assert 'loading="lazy"' in h and ('width="960"' in h or 'width="1280"' in h)


def test_unknown_program_raises(tmp_path):
    write(tmp_path, "typo-program", "a", "2027-01-10")
    with pytest.raises(ValueError, match="typo-program"):
        pages_series.build(tmp_path)


def test_series_article_outside_program_folder_raises(tmp_path):
    d = tmp_path / "content" / "series"
    d.mkdir(parents=True)
    (d / "lost.md").write_text("---\ntitle: t\ndate: 2027-01-10\nkind: script\n---\n本文\n", encoding="utf-8")
    with pytest.raises(ValueError, match="lost"):
        pages_series.build(tmp_path)


def test_tag_filter_is_static_links_for_cards(tmp_path):
    write(tmp_path, HI, "h1", "2027-01-05", title="一", kind="column", tags="映画, 制作")
    write(tmp_path, HI, "h2", "2027-01-06", title="二", kind="column", tags="映画")
    write(tmp_path, HI, "h3", "2027-01-07", title="三", kind="column")
    h = pages_series.build(tmp_path)["/series/hitori-satsueijo/"]
    assert 'href="/series/hitori-satsueijo/tag/film/"' in h and 'href="/series/hitori-satsueijo/tag/making/"' in h
    assert "data-tags" not in h and "<script>" not in h
    for t in ("一", "二", "三"):
        assert f'<span class="acard-title">{t}</span>' in h
    assert h.index("三</span>") < h.index("二</span>") < h.index("一</span>")


def test_tsumazuki_filter_uses_program_tags(tmp_path):
    _notes(tmp_path, 1, 1, 1, 1)
    h = pages_series.build(tmp_path)["/series/tsumazuki-memo/"]
    for k in ("app", "line", "image", "video"):
        assert f'href="/series/tsumazuki-memo/tag/{k}/"' in h


def test_season_grouping_order(tmp_path):
    write(tmp_path, MK, "b2", "2027-01-12", title="二弾の2", season="2", season_title="つづき", episode=2)
    write(tmp_path, MK, "b1", "2027-01-11", title="二弾の1", season="2", season_title="つづき", episode=1)
    write(tmp_path, MK, "a2", "2027-01-10", title="一弾の2", season="1", season_title="はじまり", episode=2)
    write(tmp_path, MK, "a1", "2027-01-09", title="一弾の1", season="1", season_title="はじまり", episode=1)
    write(tmp_path, MK, "a3", "2027-02-01", title="x", season="1", season_title="はじまり", episode=3)
    h = pages_series.build(tmp_path)["/series/machikado-no-mise/"]
    order = ["第1弾 はじまり", "一弾の1", "一弾の2", "第3話", "第2弾 つづき", "二弾の1", "二弾の2"]
    idx = [h.index(s) for s in order]
    assert idx == sorted(idx)
    assert "ep-upcoming" in h


def test_note_shows_env_box(tmp_path):
    write(tmp_path, TS, "n1", "2027-01-05", title="詰まった", kind="note",
          body="## 症状\n\nエラー。\n\n## 原因\n\n設定。\n\n## 対処\n\n直す。\n", env="Flutter 3.27 / iOS 18", checked="2027-01-04")
    h = pages_series.build(tmp_path)["/series/tsumazuki-memo/n1/"]
    assert 'class="note-env"' in h and "Flutter 3.27 / iOS 18" in h and "2027-01-04" in h
    assert h.index("対処") < h.index("note-env")
    write(tmp_path, TS, "n2", "2027-01-06", title="環境なし", kind="note")
    assert "note-env" not in pages_series.build(tmp_path)["/series/tsumazuki-memo/n2/"]


def test_report_and_rokehan(tmp_path):
    p = tmp_path / "assets/img/r/a.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"\x89PNG")
    write(tmp_path, RK, "r1", "2027-01-05", title="路地", kind="report", image="/assets/img/r/a.png",
          body=":::photo-wide /assets/img/r/a.png | 路地\n\n歩いた。\n")
    out = pages_series.build(tmp_path)
    assert "photo-wide" in out["/series/rokehan-nikki/r1/"]
    assert "series-grid big" in out["/series/rokehan-nikki/"]


def test_home_href_series_without_program_raises():
    a = content.Article(section="series", program=None, slug="x", title="t",
                        date=content.datetime.date(2027, 1, 1), kind="script", body="")
    with pytest.raises(ValueError):
        home_href(a)


def test_titles_escaped(tmp_path):
    bad = "<script>alert(1)</script>"
    write(tmp_path, MK, "ep1", "2027-01-10", title=bad, season="1", season_title=bad, episode=1)
    write(tmp_path, HI, "h1", "2027-01-10", title=bad, kind="column")
    write(tmp_path, TS, "n1", "2027-01-10", title=bad, kind="note", env=bad, checked=bad)
    out = pages_series.build(tmp_path)
    for k, h in out.items():
        assert "<script>alert" not in h, k
    assert "&lt;script&gt;alert(1)" in out["/series/"]
    assert "&lt;script&gt;alert(1)" in out["/series/machikado-no-mise/"]
    assert "&lt;script&gt;alert(1)" in out["/series/machikado-no-mise/ep1/"]
    assert "&lt;script&gt;alert(1)" in out["/series/tsumazuki-memo/n1/"]


def test_meta_title(tmp_path):
    mk3(tmp_path)
    out = pages_series.build(tmp_path)
    assert "<title>第2話の題｜連載 | LUBITA WORKS</title>" in out["/series/machikado-no-mise/ep2/"]
    assert "<title>連載 | LUBITA WORKS</title>" in out["/series/"]


def _notes(tmp_path, n_app=30, n_line=20, n_image=5, n_video=2):
    i = 0
    for tag, n in (("アプリ開発", n_app), ("LINEスタンプ", n_line), ("画像生成", n_image), ("映像", n_video)):
        for _ in range(n):
            i += 1
            write(tmp_path, TS, f"n{i:03d}", f"2026-{1 + (i - 1) // 28:02d}-{1 + (i - 1) % 28:02d}",
                  title=f"記事{i:03d}", kind="note", tags=tag)


def test_tsumazuki_pages_split_by_20(tmp_path):
    _notes(tmp_path)   # 57本
    out = pages_series.build(tmp_path)
    base = "/series/tsumazuki-memo/"
    assert base in out and base + "page/2/" in out and base + "page/3/" in out
    assert base + "page/4/" not in out
    assert out[base].count('class="col-list-title"') == 20
    assert out[base + "page/3/"].count('class="col-list-title"') == 17
    assert 'class="pager"' in out[base]


def test_tsumazuki_tag_pages(tmp_path):
    _notes(tmp_path)
    out = pages_series.build(tmp_path)
    b = "/series/tsumazuki-memo/tag/"
    assert b + "app/" in out and b + "app/page/2/" in out and b + "app/page/3/" not in out
    assert out[b + "app/"].count('class="col-list-title"') == 20
    assert out[b + "app/page/2/"].count('class="col-list-title"') == 10
    assert b + "video/" in out and b + "video/page/2/" not in out
    assert 'class="pager"' not in out[b + "video/"]
    assert out[b + "video/"].count('class="col-list-title"') == 2


def test_tag_with_no_articles_has_no_page_or_button(tmp_path):
    _notes(tmp_path, n_video=0)
    out = pages_series.build(tmp_path)
    assert "/series/tsumazuki-memo/tag/video/" not in out
    assert 'href="/series/tsumazuki-memo/tag/video/"' not in out["/series/tsumazuki-memo/"]


def test_unknown_tag_does_not_break_build(tmp_path):
    _notes(tmp_path, 3, 0, 0, 0)
    write(tmp_path, TS, "zz", "2026-12-01", title="その他の記事", kind="note", tags="その他")
    out = pages_series.build(tmp_path)
    assert "その他の記事" in out["/series/tsumazuki-memo/"]
    assert not any("/tag/" in k and "その他" in k for k in out)
    assert 'href="/series/tsumazuki-memo/tag/app/"' in out["/series/tsumazuki-memo/"]


def test_tag_buttons_are_plain_links_without_js(tmp_path):
    _notes(tmp_path, 3, 3, 0, 0)
    out = pages_series.build(tmp_path)
    h = out["/series/tsumazuki-memo/"]
    assert "<script>" not in h and "<button" not in h
    assert " hidden" not in h.split('class="tagfilter"')[1].split("</div>")[0]
    assert 'href="/series/tsumazuki-memo/tag/app/"' in h
    assert 'href="/series/tsumazuki-memo/"' in h.split('class="tagfilter"')[1]
    t = out["/series/tsumazuki-memo/tag/app/"]
    assert t.count('aria-current="page"') >= 1
    assert re.search(r'<a[^>]*aria-current="page"[^>]*>アプリ開発</a>', t)
    assert "｜連載" in t.split("<title>")[1].split("</title>")[0]


def test_page2_canonical_and_title(tmp_path):
    _notes(tmp_path)
    h = pages_series.build(tmp_path)["/series/tsumazuki-memo/page/2/"]
    assert '<link rel="canonical" href="https://lubitaworks.com/series/tsumazuki-memo/page/2/">' in h
    assert "（2ページ目）" in h.split("<title>")[1].split("</title>")[0]


def test_exactly_20_has_no_page2(tmp_path):
    _notes(tmp_path, 20, 0, 0, 0)
    out = pages_series.build(tmp_path)
    assert "/series/tsumazuki-memo/page/2/" not in out


def test_future_notes_not_counted(tmp_path):
    _notes(tmp_path, 20, 0, 0, 0)
    write(tmp_path, TS, "future", "2027-06-01", title="未来", kind="note", tags="アプリ開発")
    out = pages_series.build(tmp_path)
    assert "/series/tsumazuki-memo/page/2/" not in out
    assert "/series/tsumazuki-memo/tag/app/page/2/" not in out


def test_card_programs_split_by_12(tmp_path):
    for i in range(13):
        write(tmp_path, HI, f"h{i:02d}", f"2027-01-{i + 1:02d}", title=f"撮影{i:02d}", kind="column", tags="映画")
    out = pages_series.build(tmp_path)
    assert out["/series/hitori-satsueijo/"].count('class="acard-title"') == 12
    assert out["/series/hitori-satsueijo/page/2/"].count('class="acard-title"') == 1
    assert "/series/hitori-satsueijo/tag/film/" in out
    assert "/series/hitori-satsueijo/tag/film/page/2/" in out


def _desc(h):
    return re.search(r'<meta name="description" content="([^"]*)">', h).group(1)


def _filter_links(h):
    return re.findall(r'<a[^>]*aria-current="(\w+)"[^>]*>([^<]*)</a>', h.split('class="tagfilter"')[1].split("</div>")[0])


def test_aria_current_page_exactly_once_on_page2(tmp_path):
    _notes(tmp_path)
    out = pages_series.build(tmp_path)
    for path, label in (("/series/tsumazuki-memo/page/2/", "すべて"),
                        ("/series/tsumazuki-memo/tag/app/page/2/", "アプリ開発")):
        h = out[path]
        assert h.count('aria-current="page"') == 1
        assert '<span aria-current="page">2</span>' in h
        assert _filter_links(h) == [("true", label)]


def test_aria_current_on_page1_filter_and_pager(tmp_path):
    _notes(tmp_path)
    out = pages_series.build(tmp_path)
    for path, label in (("/series/tsumazuki-memo/", "すべて"), ("/series/tsumazuki-memo/tag/app/", "アプリ開発")):
        h = out[path]
        assert _filter_links(h) == [("page", label)]
        assert '<span aria-current="page">1</span>' in h
        assert h.count('aria-current="page"') == 2


def test_page2_meta_description_distinct(tmp_path):
    _notes(tmp_path)
    out = pages_series.build(tmp_path)
    d1 = _desc(out["/series/tsumazuki-memo/"])
    d2 = _desc(out["/series/tsumazuki-memo/page/2/"])
    assert d1 != d2 and "2ページ目" in d2
    t1 = _desc(out["/series/tsumazuki-memo/tag/app/"])
    t2 = _desc(out["/series/tsumazuki-memo/tag/app/page/2/"])
    assert "アプリ開発" in t1 and t1 != d1 and t1 != t2 and "2ページ目" in t2
