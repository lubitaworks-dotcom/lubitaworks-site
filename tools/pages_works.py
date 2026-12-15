"""つくったもの /works/。上に「注目のアプリ」（絶対ロック。二度寝ロックは公開後）、その下にアプリ、LINEスタンプ。
並び順は tools/data/works_order.json（書かれた順→書かれていないものは新しい順）。図鑑は載せない。"""
from __future__ import annotations

import json
from html import escape as e
from pathlib import Path

import parts
from content import load_articles
from lib import breadcrumb, icon_src, page, shot_img, sticker_thumb
from pages_apps import _ver
from site_parts import DATA, app_tile, apply_order, home_href, load_works_order

ROOT = Path(__file__).resolve().parent.parent
STORY_PROGRAM = "hitori-satsueijo"
# 注目のアプリ。apps.json に無い間（公開前）に使う名前と一言。ストア情報（apple_id）が入れば、ボタンが出る。
# apps.json に shots / blurb / features があれば、紹介文・特徴・スクリーンショット（横スクロール）も出す
FEATURE = [("zettai-lock", "絶対ロック", "時間が来るまで、本当に何もできないスマホ時間"),
           ("nidone-lock", "二度寝ロック", "朝の二度寝を防ぐ")]
HIDE_UNTIL_REGISTERED = {"nidone-lock"}   # apps.json に無い間は、注目のアプリにも出さない（公開前のアプリ）
# 注目のスタンプ（slug）。stickers.json に無い／visible でないものは飛ばす
SHOTS_MAX = 4   # 注目のアプリに並べるスクリーンショットの上限（詳細ページには全部ある）
FEATURE_STICKERS = ["round-face-postcard-everyday", "round-face-postcard-seasons"]


def _feature_sticker(x: dict) -> str:
    s = e(x["slug"])
    line = f'<a class="btn" href="{e(x["line_url"])}">LINEで見る</a>' if x.get("line_url") else ""
    return (f'<div class="wf-card wf-stk"><div class="wf-ic"><img src="{sticker_thumb(x["slug"])}" alt="" '
            f'width="240" height="240" loading="lazy"></div><div class="wf-tx"><h3><a href="/stickers/{s}/">{parts.nb(x["name"])}</a></h3>'
            f'<p class="wf-cnt">{x["count"]}個入り</p></div>'
            f'<div class="wf-more"><p class="wf-blurb">{e(x.get("blurb", ""))}</p>'
            f'<div class="wf-btn">{line}<a class="btn line" href="/stickers/{s}/">詳しく見る</a></div></div></div>')


def _story_link(root: Path, slug: str) -> str:
    """ひとり撮影所の、app が slug に一致する公開済みの記事のうち、いちばん新しいものへの入口。無ければ空。"""
    for a in load_articles(root):   # 新しい順・公開済みのみ
        if a.section == "series" and a.program == STORY_PROGRAM and a.app == slug:
            return f'<a class="btn line" href="{e(home_href(a))}">企画の話を読む</a>'
    return ""


def _feature(root: Path, apps: list[dict], slug: str, fb_name: str, fb_tag: str) -> str:
    a = next((x for x in apps if x["slug"] == slug), None)
    name, tag = (a["name"], a["tagline"]) if a else (fb_name, fb_tag)
    if (root / f"assets/img/icons/{slug}.png").is_file():
        ic = f'<img src="{icon_src(slug)}" alt="" width="96" height="96" loading="lazy">'
    else:
        ic = '<span class="wf-ph" aria-hidden="true"></span>'
    if a and a.get("apple_id"):
        btns = f'<a class="btn" href="/go/{e(slug)}/ios/">App Store</a>'
        if a.get("play_pkg"):
            btns += f'<a class="btn line" href="/go/{e(slug)}/android/">Google Play</a>'
        name_h = f'<a href="/apps/{e(slug)}/">{e(name)}</a>'
    else:
        btns = '<span class="wf-soon">近日公開</span>'
        name_h = e(name)
    more = _more(a) if a else ""
    return (f'<div class="wf-card"><div class="wf-ic">{ic}</div><div class="wf-tx"><h3>{name_h}</h3>'
            f'<p>{e(tag)}</p><div class="wf-btn">{btns}{_story_link(root, slug)}</div></div>{more}</div>')


def _more(a: dict) -> str:
    """紹介文・特徴の見出し・スクリーンショット・詳細リンク。apps.json に無い項目は出さない（公開前は空）。"""
    out = ""
    if a.get("blurb"):
        out += f'<p class="wf-blurb">{e(a["blurb"])}</p>'
    if a.get("features"):
        out += '<ul class="wf-feats">' + "".join(f'<li>{e(f["title"])}</li>' for f in a["features"]) + "</ul>"
    if a.get("shots"):
        # 詳細ページ（全部のスクリーンショットがある）への入口があるときは、ここでは先頭の数枚だけ。入口が無い間（公開前）は全部
        shown = list(enumerate(a["shots"], 1))
        if a.get("apple_id"):
            shown = shown[:SHOTS_MAX]
        imgs = "".join(shot_img(a["slug"], i, _ver(a["slug"], i), s["alt"], sizes="(max-width: 640px) 120px, 167px")
                       for i, s in shown)
        out += f'<div class="wf-shots" tabindex="0" aria-label="{e(a["name"])}のスクリーンショット（横にスクロール）">{imgs}</div>'
    if out and a.get("apple_id"):
        out += f'<p class="wf-detail"><a href="/apps/{e(a["slug"])}/">アプリの詳細を見る</a></p>'
    return f'<div class="wf-more">{out}</div>' if out else ""


def build(root: Path = ROOT, *, apps: list[dict] | None = None, stickers: list[dict] | None = None,
          order_path: Path | None = None) -> dict[str, str]:
    root = Path(root)
    if apps is None:
        apps = json.loads((DATA / "apps.json").read_text(encoding="utf-8"))
    if stickers is None:
        stickers = json.loads((DATA / "stickers.json").read_text(encoding="utf-8"))
    order = load_works_order(order_path, apps=apps, stickers=stickers)
    feat_slugs = {s for s, _, _ in FEATURE}
    others = apply_order([a for a in apps if a["slug"] not in feat_slugs], order["apps"])
    jp = apply_order(parts.jp_stickers(parts.newest_first(x for x in stickers if x.get("visible"))), order["stickers"])

    feat_st = [x for slug in FEATURE_STICKERS for x in stickers if x["slug"] == slug and x.get("visible")]
    jp_rest = [x for x in jp if x["slug"] not in set(FEATURE_STICKERS)]
    st_feature = (f"""<section class="works-feature wf-stickers" aria-labelledby="wfs-h">
  <div class="tag">FEATURED</div>
  <h2 class="hh" id="wfs-h">注目のスタンプ</h2>
  <div class="wf-list wf-stk-list">{"".join(_feature_sticker(x) for x in feat_st)}</div>
</section>

""" if feat_st else "")
    have = {a["slug"] for a in apps}
    # 二度寝ロックは未公開の間は出さない（apps.json に登録されたら、自動で載る）
    feature = "".join(_feature(root, apps, s, n, t) for s, n, t in FEATURE if s in have or s not in HIDE_UNTIL_REGISTERED)
    app_cards = "".join(f"<li>{app_tile(a, 64)}</li>" for a in others)
    body = f"""<h1 class="sr-only">つくったもの</h1>
<section class="works-feature" aria-labelledby="wf-h">
  <div class="tag">FEATURED</div>
  <h2 class="hh" id="wf-h">注目のアプリ</h2>
  <div class="wf-list">{feature}</div>
</section>

<section class="blk works-apps" id="apps">
  <h2 class="hh">アプリ</h2>
  <ul class="works-list">{app_cards}</ul>
</section>

{st_feature}<section class="blk works-stickers" id="stickers">
  <h2 class="hh">LINEスタンプ</h2>
  <ul class="works-list stk-tiles">
{parts.sticker_tiles(jp_rest)}
  </ul>
  <p><a class="btn line" href="/stickers/">スタンプをすべて見る（{len(jp)}セット）</a></p>
</section>"""
    return {"/works/": page(title="つくったもの", path="/works/", body=body, crumb=breadcrumb(("つくったもの", None)),
                            desc="LUBITA WORKSがつくったもの。アプリ（絶対ロックほか）とLINEスタンプの一覧です。")}
