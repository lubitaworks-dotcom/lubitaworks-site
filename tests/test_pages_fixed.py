import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_about
import pages_company
import pages_profile
import pages_stickers
import pages_works
import site_parts

HI = "hitori-satsueijo"


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def app(slug, name=None, **kw):
    d = {"slug": slug, "name": name or slug, "tagline": f"{slug}の一言", "apple_id": "1", "play_pkg": None}
    d.update(kw)
    return d


def apps_set(with_nidone=False):
    a = [app("zettai-lock", "絶対ロック"), app("gensyu-log", "減酒ログ", play_pkg="x.y"),
         app("oyatsu-log", "おやつログ"), app("medaka-biyori", "めだかびより")]
    if with_nidone:
        a.append(app("nidone-lock", "二度寝ロック"))
    return a


def stk(slug, date="2026-11-01", **kw):
    d = {"slug": slug, "name": f"名前{slug}", "chara": "キャラ", "count": 8, "price": 190, "blurb": "b",
         "line_url": "https://line.me/x", "alt": "a", "visible": True, "release_date": date}
    d.update(kw)
    return d


def order_file(tmp_path, stickers=(), apps=()):
    p = tmp_path / "works_order.json"
    p.write_text(json.dumps({"_comment": "x", "stickers": list(stickers), "apps": list(apps)}), encoding="utf-8")
    return p


def write_article(root, slug, app_slug, date="2027-01-10", program=HI):
    d = root / "content" / "series" / program
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{slug}.md").write_text(f"---\ntitle: 企画の話{slug}\ndate: {date}\nkind: report\napp: {app_slug}\n---\n本文\n", encoding="utf-8")


def works(tmp_path, stickers=None, apps=None, order=None):
    return pages_works.build(tmp_path, apps=apps if apps is not None else apps_set(),
                             stickers=stickers if stickers is not None else [stk("a")],
                             order_path=order or order_file(tmp_path))["/works/"]


# ---- /about/ ----
def test_about_redirects_to_company():
    h = pages_about.build()["/about/"]
    assert 'http-equiv="refresh"' in h and "url=/company/" in h
    assert '<link rel="canonical" href="https://lubitaworks.com/company/">' in h
    assert h.count('rel="canonical"') == 1
    assert 'href="/company/"' in h and "移動しました" in h
    assert 'name="robots" content="noindex"' in h


def test_about_forwards_hash_without_eval():
    h = pages_about.build()["/about/"]
    assert "location.hash" in h and "location.replace" in h
    assert "eval(" not in h and "<script src" not in h


# ---- /company/ ----
def company_file(tmp_path, **kw):
    d = {"brand": "LUBITA WORKS（ルビタワークス）", "operator": "", "address": "", "base": "鹿児島",
         "contact": "info@lubitaworks.com", "since": ""}
    d.update(kw)
    p = tmp_path / "company.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return p


def test_company_hides_empty_fields(tmp_path):
    h = pages_company.build(company_file(tmp_path))["/company/"]
    assert "所在地" not in h and "運営者" not in h and "開始" not in h
    assert "屋号" in h and "LUBITA WORKS（ルビタワークス）" in h and "info@lubitaworks.com" in h


def test_company_shows_filled_fields_escaped(tmp_path):
    h = pages_company.build(company_file(tmp_path, address="東京<b>1</b>", operator="山田"))["/company/"]
    assert "所在地" in h and "運営者" in h and "東京&lt;b&gt;1&lt;/b&gt;" in h and "<b>1</b>" not in h


def test_company_structure(tmp_path):
    h = pages_company.build(company_file(tmp_path))["/company/"]
    for sec in ("overview", "business", "work", "press", "usage", "site"):
        assert f'href="#{sec}"' in h and f'id="{sec}"' in h
    assert h.count('id="work"') == 1
    assert "/tokushoho/" in h and "/support/" in h
    assert "Cloudflare" not in h or pages_company.analytics_token()


def test_real_company_json_has_no_unconfirmed_name_or_address():
    d = json.loads((site_parts.DATA / "company.json").read_text(encoding="utf-8"))
    assert d["operator"] == "" and d["address"] == ""


# ---- /rubirubita/ ----
def test_rubirubita_page():
    h = pages_profile.build()["/rubirubita/"]
    assert "るびるびたって？" in h
    assert "mailto:info@lubitaworks.com" in h
    for url in ("https://x.com/LUBITAWORKS", "https://www.threads.com/@lubitaworks", "https://www.instagram.com/lubitaworks/"):
        assert url in h
    for p in site_parts.load_programs():
        assert f'href="/series/{p.slug}/"' in h
    assert 'href="/column/"' in h and 'href="/cut/"' in h
    assert "/assets/img/rubita3d/normal-256.webp" in h and 'alt="' in h
    assert "お助け役のルビタ" in h


# ---- /works/ ----
def test_works_feature_two_apps(tmp_path):
    h = works(tmp_path)
    feat = h.split('class="works-feature"')[1].split("</section>")[0]
    assert "絶対ロック" in feat and "二度寝ロック" not in h   # 未公開（apps.jsonに無い）の間は出さない
    h2 = works(tmp_path, apps=apps_set(with_nidone=True))
    assert "二度寝ロック" in h2.split('class="works-feature"')[1].split("</section>")[0]
    rest = h.split('class="works-feature"')[1].split("</section>", 1)[1]
    assert "絶対ロック" not in rest
    assert "減酒ログ" in rest and "/apps/gensyu-log/" in rest


def test_works_feature_heading_and_shots(tmp_path):
    shots = [{"file": "x.png", "alt": f"画面{i}"} for i in range(1, 10)]
    ap = [app("zettai-lock", "絶対ロック", blurb="紹介文です", features=[{"title": "特徴A", "body": "b"}], shots=shots)] + apps_set()[1:]
    h = works(tmp_path, apps=ap)
    feat = h.split('class="works-feature"')[1].split("</section>")[0]
    assert "注目のアプリ" in h and "力を入れている" not in h
    # 詳細ページへの入口があるので、ここでは先頭 SHOTS_MAX 枚だけ（残りは詳細ページ）
    assert feat.count('loading="lazy"') >= pages_works.SHOTS_MAX and 'width="440" height="952"' in feat
    assert "/assets/img/apps/zettai-lock/shot4.webp" in feat and 'alt="画面3"' in feat
    assert "/assets/img/apps/zettai-lock/shot5.webp" not in feat
    assert 'class="wf-shots" tabindex="0" aria-label=' in feat
    assert "紹介文です" in feat and "特徴A" in feat and "/apps/zettai-lock/" in feat
    assert feat.count('class="wf-shots"') == 1   # 二度寝ロック（shotsなし）には出ない


def test_works_nidone_coming_soon_without_store(tmp_path):
    h = works(tmp_path, apps=apps_set()[:1] + [app("nidone-lock", "二度寝ロック", apple_id="")] + apps_set()[1:])
    feat = h.split('class="works-feature"')[1].split("</section>")[0]
    assert "近日公開" in feat
    assert "/go/nidone-lock" not in h and "/apps/nidone-lock" not in h
    assert "企画の話を読む" not in feat   # 該当記事なし
    assert "wf-shots" not in feat and "wf-more" not in feat   # shots等なしの簡易カード


def test_works_nidone_store_buttons_when_available(tmp_path):
    h = works(tmp_path, apps=apps_set(with_nidone=True))
    assert "/go/nidone-lock/ios/" in h and "近日公開" not in h


def test_works_story_link_newest_published_only(tmp_path):
    write_article(tmp_path, "old", "zettai-lock", "2027-01-05")
    write_article(tmp_path, "new", "zettai-lock", "2027-01-15")
    write_article(tmp_path, "future", "zettai-lock", "2027-03-01")
    write_article(tmp_path, "other", "oyatsu-log", "2027-01-18")
    write_article(tmp_path, "col", "zettai-lock", "2027-01-18", program="machikado-no-mise")
    h = works(tmp_path)
    feat = h.split('class="works-feature"')[1].split("</section>")[0]
    assert feat.count("企画の話を読む") == 1
    assert "/series/hitori-satsueijo/new/" in feat
    assert "/old/" not in h and "future" not in h and "/machikado-no-mise/col/" not in h


def test_works_order_respected(tmp_path):
    sts = [stk("c", "2026-12-01"), stk("a", "2026-10-01"), stk("b", "2026-09-01")]
    h = works(tmp_path, stickers=sts, order=order_file(tmp_path, stickers=["b", "a"]))
    i = {s: h.index(f"/stickers/{s}/") for s in "abc"}
    assert i["b"] < i["a"] < i["c"]


def test_works_unlisted_newest_first(tmp_path):
    sts = [stk("a", "2026-10-01"), stk("b", "2026-12-01"), stk("c", "2026-11-01")]
    h = works(tmp_path, stickers=sts)
    i = {s: h.index(f"/stickers/{s}/") for s in "abc"}
    assert i["b"] < i["c"] < i["a"]


def test_works_apps_order(tmp_path):
    h = works(tmp_path, order=order_file(tmp_path, apps=["medaka-biyori", "gensyu-log"]))
    rest = h.split('class="works-feature"')[1].split("</section>", 1)[1]
    assert rest.index("めだかびより") < rest.index("減酒ログ") < rest.index("おやつログ")


def test_works_order_unknown_slug_raises(tmp_path):
    with pytest.raises(ValueError, match="works_order.json"):
        works(tmp_path, order=order_file(tmp_path, stickers=["nope"]))
    with pytest.raises(ValueError, match="works_order.json"):
        works(tmp_path, order=order_file(tmp_path, apps=["nope"]))


def test_works_order_ignores_underscore_keys(tmp_path):
    o = site_parts.load_works_order(order_file(tmp_path, ["a"]), apps=apps_set(), stickers=[stk("a")])
    assert o == {"stickers": ["a"], "apps": []}


def test_works_has_no_zukan(tmp_path):
    h = works(tmp_path)
    assert "図鑑" not in h and "zukan" not in h and "そのほか" not in h


def test_works_escapes(tmp_path):
    a = apps_set()
    a[1] = app("gensyu-log", "<i>x</i>", tagline="<script>1</script>")
    h = works(tmp_path, apps=a, stickers=[stk("a", name="<u>s</u>", chara="<b>c</b>")])
    assert "<i>x</i>" not in h and "<script>1</script>" not in h and "<u>s</u>" not in h


def test_works_card_class_and_real_data_builds():
    h = pages_works.build()["/works/"]
    assert 'class="works-feature"' in h and "/stickers/" in h and "図鑑" not in h


# ---- /stickers/ follows works_order ----
def test_stickers_page_follows_order(tmp_path, monkeypatch):
    sts = [stk("c", "2026-12-01"), stk("a", "2026-10-01"), stk("b", "2026-09-01")]
    monkeypatch.setattr(pages_stickers.parts, "load_stickers", lambda: sts)
    h = pages_stickers.build(order_path=order_file(tmp_path, stickers=["b"]), all_stickers=sts)["/stickers/"]
    i = {s: h.index(f'<article class="stk stk-li" id="{s}">') for s in "abc"}
    assert i["b"] < i["c"] < i["a"]


# ---- /works/ 注目のスタンプ・コンパクトタイル ----
FE, FS = "round-face-postcard-everyday", "round-face-postcard-seasons"


def test_works_feature_stickers(tmp_path):
    sts = [stk(FE, "2026-12-06", name="毎日編", count=40), stk(FS, "2026-12-07", name="四季編", count=40), stk("o", "2026-11-01")]
    h = works(tmp_path, stickers=sts)
    assert "注目のスタンプ" in h
    sec = h.split('class="works-feature wf-stickers"')[1].split("</section>")[0]
    assert sec.count('class="wf-card wf-stk"') == 2
    assert "40個入り" in sec and "LINEで見る" in sec and f'href="/stickers/{FE}/"' in sec and "詳しく見る" in sec and "スタンプ一覧で見る" not in sec
    assert f"{FE}-main.webp" in sec and "-sheet.webp" not in h
    # タイル欄には重複して出ない（注目の2つ以外は出る）
    tiles = h.split('class="blk works-stickers"')[1]
    assert FE not in tiles and FS not in tiles and "/stickers/o/" in tiles
    assert "（3セット）" in tiles   # 全セット数は注目分も含む
    assert h.index("注目のアプリ") < h.index('class="blk works-apps"') < h.index("注目のスタンプ") < h.index('class="blk works-stickers"')


def test_works_feature_stickers_hidden_or_missing(tmp_path):
    h = works(tmp_path, stickers=[stk(FE, visible=False), stk("o")])
    assert "注目のスタンプ" not in h and "wf-stickers" not in h
    assert "/stickers/o/" in h


def test_works_compact_sticker_tiles(tmp_path):
    h = works(tmp_path, stickers=[stk("o")])
    tiles = h.split('class="blk works-stickers"')[1]
    assert 'class="stk-tile" href="/stickers/o/"' in tiles and 'class="card"' not in tiles
    assert "LINEスタンプ" in tiles and "スタンプをすべて見る" in tiles


# ---- /stickers/<slug>/ 詳細 ----
def test_sticker_details(monkeypatch):
    sts = [stk("jp", "2026-12-01", name="日本向け", count=40, price=190),
           stk("tw", "2026-12-02", name="台湾版", region="TW", price_label="NT$30", name_local="台湾名"),
           stk("hid", visible=False), stk("anim", animated=True, count=24)]
    monkeypatch.setattr(pages_stickers.parts, "load_stickers", lambda: [x for x in sts if x["visible"]])
    out = pages_stickers.build_details()
    assert set(out) == {"/stickers/jp/", "/stickers/tw/", "/stickers/anim/"}
    h = out["/stickers/jp/"]
    assert "<h1" in h and "日本向け" in h and "40個" in h and "2026年12月1日 販売開始" in h
    assert "¥190" not in h and "NT$" not in h
    assert "/assets/img/stickers/jp-main.webp" in h and "/assets/img/stickers/jp-sheet.webp" in h
    assert 'width="960" height="2080" loading="lazy"' in h and 'alt="a"' in h
    assert 'href="https://line.me/x"' in h and "LINEで見る" in h
    assert 'href="/stickers/"' in h and 'href="/works/"' in h
    assert 'og:image" content="https://' in h and "jp-main.webp" in h.split('og:image" content="')[1].split('"')[0]
    assert '<div class="crumb"><a href="/">トップ</a> / <a href="/works/">つくったもの</a> / 日本向け</div>' in h
    assert "購入できません" not in h
    t = out["/stickers/tw/"]
    assert "日本のLINEストアでは購入できません" in t and "台湾のLINEストアで見る" in t and "台湾名" in t
    assert 'height="1248"' in out["/stickers/anim/"] or 'height="1440"' in out["/stickers/anim/"]


def test_stickers_list_links_to_detail(tmp_path, monkeypatch):
    sts = [stk("a")]
    monkeypatch.setattr(pages_stickers.parts, "load_stickers", lambda: sts)
    res = pages_stickers.build(order_path=order_file(tmp_path), all_stickers=sts)
    assert 'id="a"' in res["/stickers/"] and 'href="/stickers/a/"' in res["/stickers/"] and "詳しく見る" in res["/stickers/"]
    assert "/stickers/a/" in res
