import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_news
import pages_top
from site_parts import load_programs

TODAY = "2027-01-20"


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", TODAY)


def write(root: Path, rel: str, date: str, title="題", kind="column", body="本文です。", **fm):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    head = f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n"
    for k, v in fm.items():
        head += f"{k}: {v}\n"
    p.write_text(head + "---\n" + body + "\n", encoding="utf-8")


def col(root, slug, date, title="コラム題", body="本文です。", **fm):
    write(root, f"column/{slug}.md", date, title, "column", body, **fm)


def ser(root, slug, date, prog="hitori-satsueijo", title="連載題", **fm):
    write(root, f"series/{prog}/{slug}.md", date, title, "report", "本文です。", **fm)


def cut(root, slug, date, title="カット題"):
    write(root, f"cut/{slug}.md", date, title, "cut", "解説です。", film="（仮）作品", year="1950", director="（仮）監督")


def top(root, **kw):
    return pages_top.build(root, **kw)["/"]


def pickup_file(root: Path, slides, autoplay=True, interval=6) -> Path:
    for s in slides:
        p = root / s["image"].lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"\x89PNG")
    f = root / "pickup.json"
    f.write_text(json.dumps({"autoplay": autoplay, "interval_seconds": interval, "slides": slides}), encoding="utf-8")
    return f


def slide(n):
    return {"image": f"/assets/img/pickup/{n}.png", "href": f"/series/hitori-satsueijo/#{n}", "alt": f"バナー{n}"}


# ---- Brief の5本 ----
def test_top_with_no_articles(tmp_path):
    h = top(tmp_path)
    assert 'class="pk' in h                       # バナー（空のときは組み込みの代わり）
    assert "企画からえらぶ" in h and "つくったもの" in h
    assert "col-article" not in h and "top-cut" not in h   # 空の枠を出さない
    assert "top-series" not in h


def test_top_series_excludes_column_and_cut(tmp_path):
    col(tmp_path, "2027-01-19-c", "2027-01-19", title="コラム一本目")
    cut(tmp_path, "2027-01-19-k", "2027-01-19", title="カット一本目")
    for i in range(1, 8):
        ser(tmp_path, f"2027-01-{i:02d}-s", f"2027-01-{i:02d}", title=f"連載その{i}")
    h = top(tmp_path)
    block = h[h.index('class="top-series'):h.index('class="top-progs"')]
    assert len(re.findall(r'class="acard[ "]', block)) == 6        # 絵のない記事は文字カード（class="acard acard-text"）
    assert "カット一本目" not in block and "コラム一本目" not in block
    assert block.index("連載その7") < block.index("連載その2") and "連載その1<" not in block   # 新しい順・6本まで


def test_top_future_not_shown(tmp_path):
    col(tmp_path, "2027-01-19-c", "2027-01-19")
    col(tmp_path, "2099-01-01-f", "2099-01-01", title="未来のコラムXYZ")
    cut(tmp_path, "2099-01-01-k", "2099-01-01", title="未来のカットXYZ")
    ser(tmp_path, "2099-01-01-s", "2099-01-01", title="未来の連載XYZ")
    h = top(tmp_path)
    assert "XYZ" not in h and "2099" not in h and "2099-01-01-f" not in h


def test_top_shows_latest_column_fulltext(tmp_path):
    col(tmp_path, "2027-01-10-old", "2027-01-10", title="古いコラム", body="古い段落です。")
    col(tmp_path, "2027-01-19-new", "2027-01-19", title="新しいコラム", body="第一段落です。\n\n第二段落です。\n\n第三段落です。")
    h = top(tmp_path)
    for t in ("第一段落です。", "第二段落です。", "第三段落です。"):
        assert t in h
    assert "古い段落です。" not in h
    assert 'class="col-body prose"' in h and "新しいコラム" in h


def test_top_has_four_banner_columns(tmp_path):
    h = top(tmp_path)
    progs = load_programs()
    block = h[h.index('class="top-progs"'):]
    block = block[:block.index("</ul>")]
    assert block.count('class="top-prog"') == len(progs) >= 4


# ---- 順番・前のコラム ----
def test_top_order_and_prev_is_yesterdays_column(tmp_path):
    col(tmp_path, "2027-01-18-a", "2027-01-18", title="昨日のコラム題")
    col(tmp_path, "2027-01-19-b", "2027-01-19", title="今日のコラム題")
    cut(tmp_path, "2027-01-19-k", "2027-01-19")
    ser(tmp_path, "2027-01-19-s", "2027-01-19")
    h = top(tmp_path)
    pos = [h.index(k) for k in ('class="pk', "top-cut", "col-article", 'class="afoot"', "top-series", 'class="top-progs"',
                                 "top-apps", "top-news")]
    assert pos == sorted(pos)
    m = re.search(r'<a class="afoot-prev" href="([^"]+)"><small>([^<]+)</small>([^<]+)</a>', h)
    assert m and m.group(1) == "/column/2027-01-18-a/" and m.group(2) == "昨日のコラム" and m.group(3) == "昨日のコラム題"
    assert "zukan" not in h and "図鑑" not in h


def test_top_cut_block_uses_latest_cut(tmp_path):
    cut(tmp_path, "2027-01-10-k", "2027-01-10", title="古いカット")
    cut(tmp_path, "2027-01-19-k", "2027-01-19", title="新しいカット")
    h = top(tmp_path)
    block = h[h.index("top-cut"):h.index("top-progs") if "top-series" not in h else h.index("top-series")]
    assert "新しいカット" in block and "古いカット" not in block and "（仮）作品" in block


def test_top_cut_block_says_commentary_follows(tmp_path):
    cut(tmp_path, "2027-01-19-k", "2027-01-19", title="新しいカット")
    h = top(tmp_path)
    block = h[h.index("top-cut"):h.index("top-series") if "top-series" in h else h.index("top-progs")]
    assert "この場面の解説と裏話を読む" in block


def test_top_column_has_no_read_more_clamp(tmp_path):
    # コラムは全文を出す（続きを読むでの切り詰めはしない）
    assert "続きを読む" not in top(tmp_path)


def test_top_apps_link_via_go(tmp_path):
    h = top(tmp_path)
    block = h[h.index('class="top-apps'):h.index("top-news")]
    assert '/go/zettai-lock/ios/' in block
    assert block.index("zettai-lock") < block.index("oyatsu-log")
    assert 'href="/works/"' in block


# ---- つくったもの: LINEスタンプの段 ----
def _stamp(slug, rel, **kw):
    d = {"slug": slug, "name": f"スタンプ{slug}", "count": 40, "visible": True, "release_date": rel,
         "line_url": f"https://line.me/S/sticker/{slug}"}
    d.update(kw)
    return d


def _apps_block(h):
    return h[h.index('class="top-apps'):h.index('class="top-news')]


def test_top_stamps_row_uses_main_image_and_links(tmp_path):
    b = _apps_block(top(tmp_path, apps=APPS, stickers=[_stamp("aa", "2026-12-06", animated=True)]))
    assert 'src="/assets/img/stickers/aa-main.webp"' in b      # 動くスタンプでも、メイン画像
    assert 'href="/stickers/aa/"' in b and "40個入り" in b
    assert "スタンプaa" in re.sub(r"<[^>]+>", "", b)             # 名前は折り返し用の span に分かれるので、タグを除いて見る
    assert 'href="https://line.me/S/sticker/aa"' in b


def test_top_stamps_newest_four_japan_only(tmp_path):
    stk = [_stamp(f"s{i}", f"2026-12-0{i}") for i in range(1, 7)] + [_stamp("tw", "2026-12-09", region="TW", price_label="NT$30")]
    b = _apps_block(top(tmp_path, apps=APPS, stickers=stk))
    assert b.count('class="top-app top-stk"') == 4
    assert "/stickers/tw/" not in b and "/stickers/s6/" in b and "/stickers/s3/" in b and "/stickers/s2/" not in b
    assert b.index("/stickers/s6/") < b.index("/stickers/s5/")


def test_top_stamps_none_no_row(tmp_path):
    b = _apps_block(top(tmp_path, apps=APPS, stickers=[]))
    assert "top-stk" not in b


# ---- ピックアップ ----
def test_pickup_two_slides(tmp_path):
    f = pickup_file(tmp_path, [slide(1), slide(2)], autoplay=True, interval=7)
    col(tmp_path, "2027-01-19-b", "2027-01-19")
    h = top(tmp_path, pickup_path=f)
    assert h.count('class="pk-slide') == 2
    imgs = re.findall(r'<img[^>]*pickup/\d\.png[^>]*>', h)
    assert len(imgs) == 2 and 'loading="lazy"' not in imgs[0] and 'loading="lazy"' in imgs[1]
    assert h.count('aria-label="バナー ') == 2
    assert 'aria-label="バナー 1 / 2"' in h and 'aria-label="バナー 2 / 2"' in h
    assert re.search(r'<button type="button" class="pk-dot"', h)
    assert 'data-autoplay="true"' in h and 'data-interval="7"' in h
    # 最初の1枚だけ最初から表示（JSなしで見える）
    assert h.count("is-active") >= 1 and h.index("is-active") < h.index("pickup/2.png")
    assert 'eval(' not in h and "<script src" not in h


def test_pickup_caption_title_and_subtitle(tmp_path):
    s1 = {**slide(1), "title": "街角の店 第1弾「連れは遅れてやってくる」", "subtitle": "第1話 雨の訪問者｜毎週火曜に更新"}
    f = pickup_file(tmp_path, [s1, slide(2)])
    h = top(tmp_path, pickup_path=f)
    assert h.count('class="pk-cap"') == 1
    assert '<b class="pk-cap-t">街角の店 第1弾「連れは遅れてやってくる」</b>' in h
    assert '<small class="pk-cap-s">第1話 雨の訪問者｜毎週火曜に更新</small>' in h
    assert h.index("pk-cap") < h.index("pickup/2.png")   # 1枚目の中に入っている


def test_pickup_caption_is_escaped_and_optional_subtitle(tmp_path):
    f = pickup_file(tmp_path, [{**slide(1), "title": "<b>題</b>"}])
    h = top(tmp_path, pickup_path=f)
    assert "&lt;b&gt;題&lt;/b&gt;" in h and "pk-cap-s" not in h


def test_pickup_autoplay_off(tmp_path):
    f = pickup_file(tmp_path, [slide(1)], autoplay=False, interval=9)
    h = top(tmp_path, pickup_path=f)
    assert 'data-autoplay="false"' in h and 'data-interval="9"' in h
    assert 'class="pk-dots"' not in h     # 1枚なら丸印なし


def test_pickup_empty_renders_fallback(tmp_path):
    h = top(tmp_path)
    assert "pk-fb" in h and "毎日ひとつ、うれしい発見。" in h and "/assets/img/logo/rubita-3d-256.png" in h and "lubita-lockup-dark.svg" in h
    assert 'class="pk-dots"' not in h


def test_pickup_date_is_today_regardless_of_column(tmp_path):
    col(tmp_path, "2027-01-12-a", "2027-01-12")        # コラムの日付とは無関係に、今日の日付が出る
    h = top(tmp_path)
    m = re.search(r'<time class="pk-date" datetime="([^"]+)">(.*?)</time>', h, re.S)
    assert m and m.group(1) == TODAY
    txt = re.sub(r"<[^>]+>", " ", m.group(2))
    assert "2027" in txt and "1月" in txt and ">20<" in m.group(2) and "水曜日" in txt   # 2027-01-20 は水曜日


def test_pickup_date_present_without_column(tmp_path):
    ser(tmp_path, "2027-01-19-s", "2027-01-19")
    assert 'class="pk-date"' in top(tmp_path)


# ---- 安全性 ----
def test_title_is_escaped(tmp_path):
    col(tmp_path, "2027-01-19-b", "2027-01-19", title="<script>alert(1)</script>")
    ser(tmp_path, "2027-01-19-s", "2027-01-19", title="<script>alert(2)</script>")
    cut(tmp_path, "2027-01-19-k", "2027-01-19", title="<script>alert(3)</script>")
    h = top(tmp_path)
    assert "<script>alert" not in h and "&lt;script&gt;alert(1)" in h


def test_no_fixed_widths_in_inline_styles(tmp_path):
    col(tmp_path, "2027-01-19-b", "2027-01-19")
    f = pickup_file(tmp_path, [slide(1), slide(2)])
    h = top(tmp_path, pickup_path=f)
    for style in re.findall(r'style="([^"]*)"', h):
        assert not re.search(r"(^|;)\s*(min-)?width\s*:\s*\d+px", style), style


def test_meta(tmp_path):
    out = pages_top.build(tmp_path)["/"]
    assert "<title>LUBITA WORKS｜毎日ひとつ、うれしい発見。</title>" in out
    assert 'property="og:title" content="LUBITA WORKS｜毎日ひとつ、うれしい発見。"' in out
    assert 'og:image" content="https://lubitaworks.com/assets/img/og-brand.jpg"' in out


# ---- NEWS ----
APPS = [{"slug": "a-app", "name": "Aアプリ", "tagline": "ひとこと", "devlog": [{"date": f"2026-12-0{i}", "version": f"1.0.{i}", "note": f"更新{i}"} for i in range(1, 8)]}]
STK = [{"slug": "s-one", "name": "スタンプ壱", "count": 24, "release_date": "2026-12-09", "visible": True}]


def test_news_items_newest_first_and_links():
    items = pages_news.news_items(APPS, STK)
    assert items[0]["date"] == "2026-12-09" and items[0]["href"] == "/stickers/s-one/"
    assert items[1]["href"] == "/apps/a-app/"
    assert [i["date"] for i in items] == sorted((i["date"] for i in items), reverse=True)


def test_news_wording_sticker_jp():
    it = pages_news.news_items([], STK)[0]
    assert it["label"] == "つくったもの"
    assert it["note"] == "LINEスタンプ「スタンプ壱」を発売（24個入り）"


def test_news_wording_sticker_region():
    stk = [{"slug": "s-tw", "name": "台湾版", "count": 32, "release_date": "2026-12-07", "visible": True, "region": "TW"}]
    it = pages_news.news_items([], stk)[0]
    assert it["note"] == "LINEスタンプ「台湾版」を台湾のLINEで発売（32個入り。日本では購入できません）"


def test_news_wording_app():
    it = pages_news.news_items(APPS, [])[0]
    assert it["label"] == "つくったもの"
    assert it["note"] == "アプリ「Aアプリ」1.0.7：更新7"


def test_news_row_shape():
    h = pages_news.news_list(pages_news.news_items(APPS, STK))
    assert 'class="news-k">つくったもの<' in h
    assert '<a class="news-t" href="/stickers/s-one/">LINEスタンプ「スタンプ壱」を発売' in h
    assert "news-n" not in h


# ---- 新着の帯（直近14日・最大3行）----
import datetime as _dt

_T = _dt.date.fromisoformat(TODAY)


def _stk(slug, days_ago, **kw):
    d = {"slug": slug, "name": f"名{slug}", "count": 24, "visible": True,
         "release_date": (_T - _dt.timedelta(days=days_ago)).isoformat()}
    d.update(kw)
    return d


def _items(stk, apps=()):
    return pages_news.news_items(list(apps), stk)


def test_strip_boundary():
    h = pages_news.news_strip(_items([_stk("in", 14), _stk("out", 15)]), _T)
    assert "/stickers/in/" in h and "/stickers/out/" not in h


def test_strip_limit_and_order():
    stk = [_stk("a", 1), _stk("b", 1), _stk("c", 1), _stk("d", 1)]
    app = [{"slug": "ap", "name": "Ap", "devlog": [{"date": (_T - _dt.timedelta(days=1)).isoformat(), "version": "1", "note": "n"}]}]
    h = pages_news.news_strip(_items(stk, app), _T)
    assert h.count("<li") == 3 and "/apps/ap/" not in h     # 同日はスタンプが先
    h2 = pages_news.news_strip(_items([_stk("old", 5), _stk("new", 1)]), _T)
    assert h2.index("/stickers/new/") < h2.index("/stickers/old/")


def test_strip_empty(tmp_path):
    assert pages_news.news_strip(_items([_stk("x", 30)]), _T) == ""
    h = top(tmp_path, apps=[], stickers=[_stk("x", 30)])
    assert 'class="top-new"' not in h


def test_strip_position(tmp_path):
    cut(tmp_path, "2027-01-20-k", "2027-01-20")
    h = top(tmp_path, apps=[], stickers=[_stk("n", 2)])
    assert h.index("top-intro") < h.index('class="top-new"') < h.index("top-cut")


def test_strip_region_note_and_link():
    h = pages_news.news_strip(_items([_stk("tw", 1, region="TW", count=32, price_label="NT$30")]), _T)
    assert "日本では購入できません" in h and 'href="/stickers/tw/"' in h and "NEW" in h


def test_top_news_latest_five_and_more_link(tmp_path):
    h = top(tmp_path, apps=APPS, stickers=STK)
    block = h[h.index('class="top-news'):]
    assert block.count('class="news-item') == 5
    assert 'href="/news/"' in block and "更新7" in block and "更新1<" not in block and "更新2<" not in block


def test_news_page_lists_all(tmp_path):
    out = pages_news.build(apps=APPS, stickers=STK)
    h = out["/news/"]
    assert h.count('class="news-item') == 8 and "更新1" in h and "スタンプ壱" in h
    assert h.index("スタンプ壱") < h.index("更新7") < h.index("更新1")


def test_news_hides_future_dates():
    apps = [{"slug": "a", "name": "A", "devlog": [{"date": "2099-01-01", "version": "9", "note": "未来のメモXYZ"}]}]
    assert pages_news.news_items(apps, []) == []


# ---- 見本への寄せ（第2ラウンド） ----
def test_series_card_has_program_label(tmp_path):
    ser(tmp_path, "2027-01-19-s", "2027-01-19", title="連載ラベル")
    h = top(tmp_path)
    assert '<span class="acard-band">ひとり撮影所</span>' in h       # 絵のない記事は、企画名の帯つきの文字カード


def test_app_tile_black_store_buttons_via_go(tmp_path):
    h = top(tmp_path)
    block = h[h.index('class="top-apps'):h.index("top-news")]
    assert block.count('class="top-app"') == 4
    assert '<a href="/go/oyatsu-log/ios/">App Store</a>' in block and '<a href="/go/oyatsu-log/android/">Google Play</a>' in block


def test_column_caption_optional(tmp_path):
    p = tmp_path / "assets/img/column/a.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"\x89PNG")
    col(tmp_path, "2027-01-19-c", "2027-01-19", image="/assets/img/column/a.png", caption="画像の説明です")
    assert '<p class="col-cap">画像の説明です</p>' in top(tmp_path)


# ---- 軽量化: ピックアップ画像の720px版（srcset）・スマホのコラム折りたたみ ----
def test_pickup_webp_slides_get_720_srcset(tmp_path):
    f = pickup_file(tmp_path, [{**slide(1), "image": "/assets/img/pickup/a.webp"}, slide(2)])
    h = top(tmp_path, pickup_path=f)
    tags = re.findall(r"<img[^>]*pickup/[^>]*>", h)
    assert 'srcset="/assets/img/pickup/a-720.webp 720w, /assets/img/pickup/a.webp 1280w"' in tags[0]
    assert 'sizes="(max-width: 1000px) 100vw, 1000px"' in tags[0]
    assert "srcset" not in tags[1]            # PNG には付けない（720版を作らない）


def test_top_column_mobile_fold_is_css_only_and_keeps_full_text(tmp_path):
    col(tmp_path, "2027-01-19-b", "2027-01-19", title="折りたたみ題", body="冒頭です。\n\n最後の段落です。")
    h = top(tmp_path)
    block = h[h.index('class="top-column'):h.index("top-series") if "top-series" in h else None]
    assert 'class="colfold-chk"' in block and 'class="colfold-btn"' in block and "続きを読む" in block
    assert "冒頭です。" in block and "最後の段落です。" in block      # HTMLからは切り詰めない（CSSで隠すだけ）
    assert "onclick" not in block                                        # 折りたたみにJSを使わない（チェックボックスだけ）


def test_column_article_page_has_no_fold(tmp_path):
    import pages_column
    col(tmp_path, "2027-01-19-b", "2027-01-19")
    h = next(v for k, v in pages_column.build(tmp_path).items() if "2027-01-19-b" in k)
    assert "colfold" not in h


def _fold_classes(tmp_path, body):
    col(tmp_path, "2027-01-19-b", "2027-01-19", title="長さ試験", body=body)
    h = top(tmp_path)
    return re.search(r'<div class="(colfold[^"]*)"', h).group(1).split()


def test_top_column_fold_depends_on_length(tmp_path):
    """短いコラムには「続きを読む」を出さない（押しても何も起きないボタンになるため）。PCはスマホより長いときだけ畳む。"""
    short = _fold_classes(tmp_path, "短い本文です。\n")
    mid = _fold_classes(tmp_path, ("あ" * 100 + "\n\n") * 6)       # 約600字: スマホだけ畳む
    long_ = _fold_classes(tmp_path, ("あ" * 100 + "\n\n") * 12)    # 約1200字: スマホもPCも畳む
    assert "cf-m" not in short and "cf-pc" not in short
    assert "cf-m" in mid and "cf-pc" not in mid
    assert "cf-m" in long_ and "cf-pc" in long_


def test_top_column_fold_css_covers_pc_and_mobile():
    css = (Path(__file__).resolve().parent.parent / "assets/css/site.css").read_text(encoding="utf-8")
    assert ".colfold.cf-pc" in css and ".colfold.cf-m" in css
