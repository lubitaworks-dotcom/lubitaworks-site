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


def test_tag_filter_present_and_all_items_in_html(tmp_path):
    write(tmp_path, HI, "h1", "2027-01-05", title="一", kind="column", tags="映画, 機材")
    write(tmp_path, HI, "h2", "2027-01-06", title="二", kind="column", tags="映画")
    write(tmp_path, HI, "h3", "2027-01-07", title="三", kind="column")
    h = pages_series.build(tmp_path)["/series/hitori-satsueijo/"]
    assert 'aria-pressed="true"' in h and 'aria-pressed="false"' in h
    assert 'data-tag="映画"' in h and 'data-tag="機材"' in h
    assert h.count("data-tags=") == 3
    for t in ("一", "二", "三"):
        assert f'<span class="acard-title">{t}</span>' in h
    assert " hidden>" not in h.split("<ul")[1]  # 項目自体はJSなしで全件見える
    assert "src=\"http" not in h
    assert h.index("三</span>") < h.index("二</span>") < h.index("一</span>")


def test_tsumazuki_filter_uses_program_tags(tmp_path):
    write(tmp_path, TS, "n1", "2027-01-05", title="詰まった", kind="note", tags="アプリ開発")
    h = pages_series.build(tmp_path)["/series/tsumazuki-memo/"]
    for t in ("アプリ開発", "LINEスタンプ", "画像生成", "映像"):
        assert f'data-tag="{t}"' in h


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
