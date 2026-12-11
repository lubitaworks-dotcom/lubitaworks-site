"""導線・現在地・パンくず・見出し・当たり判定（2026-12-11 監査の修正）のテスト。"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import lib
import pages_apps
import pages_column
import pages_intl
import pages_misc
import pages_privacy
import pages_stickers
import pages_tokushoho
import pages_top
import pages_works
import pages_zukan

REPO = Path(__file__).resolve().parent.parent
CSS = (REPO / "assets/css/site.css").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def write(root: Path, rel: str, date: str, title: str, kind="column", **fm):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    head = f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n" + "".join(f"{k}: {v}\n" for k, v in fm.items())
    p.write_text(head + "---\n本文です。\n", encoding="utf-8")


def cols(root, n=5):
    for i in range(1, n + 1):
        write(root, f"column/2027-01-{10 + i:02d}-c{i}.md", f"2027-01-{10 + i:02d}", f"コラム{i}")


def h1s(h):
    return len(re.findall(r"<h1[\s>]", h))


# ---- 1. コラム詳細: ほかの読みもの ----
def test_column_detail_more_reads(tmp_path):
    cols(tmp_path, 5)
    write(tmp_path, "column/2027-03-01-future.md", "2027-03-01", "未来のコラム")   # 未来日付は出さない
    out = pages_column.build(tmp_path)
    h = out["/column/2027-01-13-c3/"]
    more = h.split('<aside class="rd-more"')[1].split("</aside>")[0]
    assert "ほかの読みもの" in more
    links = re.findall(r'<li><a href="(/column/[^"]+)"', more)
    assert len(links) == 3 and "/column/2027-01-13-c3/" not in links   # 自分は出ない・3件
    assert links == ["/column/2027-01-15-c5/", "/column/2027-01-14-c4/", "/column/2027-01-12-c2/"]   # 新しい順
    assert "未来のコラム" not in h and "future" not in h
    assert 'href="/series/"' in more and 'href="/cut/"' in more
    assert h.index('class="afoot"') < h.index('class="rd-more"')    # 前後ナビ・おたよりの後ろ、記事の末尾付近
    assert "/column/2027-01-13-c3/" not in more


def test_column_detail_with_only_one_column_has_no_empty_list(tmp_path):
    cols(tmp_path, 1)
    h = pages_column.build(tmp_path)["/column/2027-01-11-c1/"]
    assert 'class="reads"' not in h and 'href="/series/"' in h


# ---- 2. アプリ詳細・スタンプ詳細 ----
def test_app_detail_related_articles_first(tmp_path):
    cols(tmp_path, 4)
    for i in range(1, 5):
        write(tmp_path, f"series/hitori-satsueijo/2027-01-0{i}-s{i}.md", f"2027-01-0{i}", f"撮影所{i}", kind="report", app="zettai-lock")
    write(tmp_path, "series/hitori-satsueijo/2027-02-01-fut.md", "2027-02-01", "未来の撮影所", kind="report", app="zettai-lock")
    h = pages_apps.build(tmp_path)["/apps/zettai-lock/"]
    more = h.split('<aside class="rd-more"')[1].split("</aside>")[0]
    assert "このアプリの読みもの" in more
    assert len(re.findall(r"<li>", more)) == 3
    assert "撮影所4" in more and "撮影所1" not in more and "未来" not in more
    assert "コラム" not in more
    assert 'href="/stickers/"' in more and "LINEスタンプもつくっています" in more


def test_app_detail_falls_back_to_recent_columns(tmp_path):
    cols(tmp_path, 5)
    h = pages_apps.build(tmp_path)["/apps/gensyu-log/"]
    more = h.split('<aside class="rd-more"')[1].split("</aside>")[0]
    assert "最近のコラム" in more and len(re.findall(r"<li>", more)) == 3
    assert "コラム5" in more and "コラム2" not in more


def test_app_detail_empty_content(tmp_path):
    (tmp_path / "content").mkdir()
    h = pages_apps.build(tmp_path)["/apps/gensyu-log/"]
    assert 'class="reads"' not in h and "LINEスタンプもつくっています" in h


def stk(slug, date, region=None, **kw):
    d = {"slug": slug, "name": f"名前{slug}", "chara": "キャラ", "count": 8, "price": 190, "blurb": "b",
         "line_url": "https://line.me/x", "alt": "a", "visible": True, "release_date": date}
    if region:
        d.update(region=region, price_label="NT$30")
    d.update(kw)
    return d


def test_sticker_detail_same_kind_others():
    sets = [stk("a", "2026-12-06"), stk("b", "2026-12-05"), stk("c", "2026-12-04"), stk("d", "2026-12-03"), stk("e", "2026-12-02"),
            stk("tw1", "2026-12-01", "TW"), stk("tw2", "2026-11-30", "TW")]
    out = pages_stickers.build_details(sets)
    h = out["/stickers/b/"]
    more = h.split('<aside class="rd-more"')[1].split("</aside>")[0]
    links = re.findall(r'href="(/stickers/[^"]+)"', more)
    assert links == ["/stickers/a/", "/stickers/c/", "/stickers/d/"]          # 自分は出ない・日本向けだけ・3つ
    assert 'href="/works/#apps"' in more and "アプリもつくっています" in more
    assert 'href="/works/"' in h                                              # 「つくったものへ」
    tw = out["/stickers/tw1/"].split('<aside class="rd-more"')[1].split("</aside>")[0]
    assert re.findall(r'href="(/stickers/[^"]+)"', tw) == ["/stickers/tw2/"]  # 海外向けは海外向けだけ


def test_works_has_apps_anchor_target(tmp_path):
    order = tmp_path / "order.json"
    order.write_text('{"stickers": [], "apps": []}', encoding="utf-8")
    w = pages_works.build(tmp_path, order_path=order, apps=[{"slug": "zettai-lock", "name": "絶対ロック", "tagline": "t", "apple_id": "1", "play_pkg": None}],
                          stickers=[stk("a", "2026-12-01")])["/works/"]
    assert 'id="apps"' in w and 'id="stickers"' in w


# ---- 3. トップの説明 ----
def test_top_intro(tmp_path):
    h = pages_top.build(tmp_path)["/"]
    assert h.count('class="top-intro"') == 1
    intro = h.split('class="top-intro">')[1].split("</p>")[0]
    assert "アプリやLINEスタンプ" in intro and "毎日ひとつ" in intro
    assert h.index('class="pk"') < h.index("top-intro")          # ピックアップの直下
    assert "田代" not in h and "住所" not in intro


# ---- 4. メニュー: 強調なし・現在地 ----
def nav(h):
    return re.search(r'<nav class="site"[^>]*>(.*?)</nav>', h, re.S).group(1)


@pytest.mark.parametrize("path,href,val", [
    ("/column/", "/column/", "page"), ("/column/2027-01-11-c1/", "/column/", "true"),
    ("/series/", "/series/", "page"), ("/series/hitori-satsueijo/x/", "/series/", "true"),
    ("/works/", "/works/", "page"), ("/apps/zettai-lock/", "/works/", "true"), ("/stickers/", "/works/", "true"),
    ("/stickers/a/", "/works/", "true"),
    ("/rubirubita/", "/rubirubita/", "page"),
])
def test_nav_current(path, href, val):
    n = nav(lib.page(title="t", desc="d", path=path, body="<p>x</p>"))
    assert re.findall(r'aria-current="(\w+)"', n) == [val]
    assert f'<a class="m" href="{href}" aria-current="{val}">' in n


@pytest.mark.parametrize("path", ["/", "/cut/", "/company/", "/news/", "/404.html", "/column"])
def test_nav_no_current_elsewhere(path):
    assert "aria-current" not in nav(lib.page(title="t", desc="d", path=path, body="<p>x</p>"))


def test_nav_all_items_same_class_no_amber():
    n = nav(lib.page(title="t", desc="d", path="/", body=""))
    assert re.findall(r'class="([^"]*)"', n) == ["m"] * 4
    assert " am" not in n
    assert "a.am" not in CSS and "nav.site a[aria-current]" in CSS
    rule = re.search(r"nav\.site a\[aria-current\]\s*\{([^}]*)\}", CSS).group(1)
    assert "var(--ac)" in rule and "--amf" not in rule


# ---- 5. パンくず ----
def test_breadcrumbs_point_to_works_not_missing_anchor(tmp_path):
    apps = pages_apps.build(tmp_path)
    assert len(apps) >= 6
    for p, h in apps.items():
        assert '<a href="/works/">つくったもの</a>' in h and "/#apps" not in h, p
    priv = pages_privacy.build()
    assert len(priv) == 7
    for p, h in priv.items():
        crumb = re.search(r'<div class="crumb">.*?</div>', h).group(0)
        assert '<a href="/works/">つくったもの</a>' in crumb and "/#apps" not in h, p


def test_all_internal_fragments_exist_in_built_pages(tmp_path):
    pages = {}
    pages.update(pages_apps.build(tmp_path))
    pages.update(pages_privacy.build())
    pages.update(pages_works.build(tmp_path))
    for p, h in pages.items():
        for target, frag in re.findall(r'href="(/[^"#]*)#([^"]+)"', h):
            if target in pages:
                assert f'id="{frag}"' in pages[target], f"{p}: {target}#{frag}"


# ---- 6. h1 ----
def test_one_h1_on_fixed_pages(tmp_path):
    assert h1s(pages_works.build(tmp_path)["/works/"]) == 1
    assert h1s(pages_stickers.build()["/stickers/"]) == 1
    assert h1s(pages_misc.build()["/support/"]) == 1
    assert h1s(pages_misc.build()["/404.html"]) == 1
    assert h1s(pages_tokushoho.build()["/tokushoho/"]) == 1
    for p, h in pages_zukan.build().items():
        assert h1s(h) == 1, p
    for p, h in pages_intl.build().items():
        if p.endswith("/support/"):
            assert h1s(h) == 1, p
    for p, h in pages_apps.build(tmp_path).items():
        assert h1s(h) == 1, p


def test_h1_keeps_h2_look():
    assert "h1.hh.hs" in CSS and 'class="hh hs"' in pages_tokushoho.build()["/tokushoho/"]


def test_privacy_bodies_untouched_and_h1_count_reported():
    # 本文（原稿）はバイト単位で変えない。nidone-lock・zettai-lock は原稿に h1 が2つある（シェル側では直せない）
    data = REPO / "tools/data/privacy"
    for p, h in pages_privacy.build().items():
        slug = p.strip("/").split("/")[1]
        src = (data / f"{slug}.html").read_text(encoding="utf-8").rstrip("\n")
        assert src in h
        assert h1s(h) == len(re.findall(r"<h1[\s>]", src))      # シェルは h1 を足さない


# ---- 多言語フッター ----
def test_intl_footer_points_to_company():
    for p, h in pages_intl.build().items():
        foot = h.split('<footer class="site">')[1]
        assert 'href="/company/"' in foot and 'href="/about/"' not in foot, p


# ---- 7・8. CSS（当たり判定・コントラスト）----
def test_footer_tap_areas_do_not_overlap():
    assert "footer.site a { min-height: 44px; min-width: 44px; justify-content: center; margin: 0;" in CSS
    assert "margin: -8px 0; line-height" not in CSS      # 行どうしを重ねない


def test_tap_area_expanders_exist():
    for sel in ("nav.site a::after", ".crumb a::after", ".top-app-nm::after", ".news-t::after"):
        assert sel in CSS, sel
    assert re.search(r"\.pk-dot \{ width: 44px; height: 44px; \}", CSS)


def test_no_opacity_on_contrast_critical_text():
    assert not re.search(r"\.floor-tile \.no \{[^}]*opacity", CSS)
    assert not re.search(r"\.floor-tile \.boss \.lb \{[^}]*opacity", CSS)
    assert "opacity" not in pages_intl.POLICY_NOTE_CSS


def _lum(hexs):
    c = [int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def test_contrast_of_affected_pairs():
    # 図鑑のラベル（白×teal面）、多言語プライバシーのリンク（teal×白）・補助文字（mu×白）。ダークも
    assert _ratio("#ffffff", "#0e7c74") >= 4.5 and _ratio("#0e7c74", "#ffffff") >= 4.5 and _ratio("#4a5753", "#ffffff") >= 4.5
    assert _ratio("#e9fbf7", "#17302c") >= 4.5 and _ratio("#3cc7b7", "#111c1a") >= 4.5 and _ratio("#9fc2ba", "#111c1a") >= 4.5
