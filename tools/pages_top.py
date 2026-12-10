"""トップページ。上から: ピックアップバナー（日めくりの日付つき）→ コラム全文 → 記事末の3点セット → 今日の1カット
→ 連載（6本）→ 企画からえらぶ → つくったもの → お知らせ。図鑑は載せない。
記事は load_articles が「今日まで」に絞るので、未来日付のものはどこにも出ない。"""
from __future__ import annotations

import json
from html import escape as e
from pathlib import Path

import pages_news
from content import Article, load_articles, neighbors, today_jst
from lib import SITE, TAGLINE, X_URL, page
from pages_column import WEEK
from pages_works import FEATURE
from render import render_body
from site_parts import (NEW_DAYS, apply_order, article_card, article_footer, home_href,
                        load_programs, load_pickup, load_works_order, todays_cut)

ROOT = Path(__file__).resolve().parent.parent
TITLE = f"LUBITA WORKS｜{TAGLINE}"
DESC = "LUBITA WORKS（ルビタワークス）は、毎日ひとつ、うれしい発見を届ける読みもののサイト。コラム・連載・今日の1カットと、アプリ・LINEスタンプを並べています。"
SERIES_COUNT = 6      # 連載の欄（3列×2行）
TOP_APPS = 4          # つくったものの欄（もっと見る → /works/）
TOP_NEWS = 5          # お知らせの欄（もっと見る → /news/）

# 外部読み込み・eval なし。JSが無ければ1枚目だけが見え、丸印は出ない（hidden のまま）。
# 自動切り替えは、設定がオン・動きを減らす設定でない・タブが見えている・マウスやフォーカスが乗っていないときだけ。
PICKUP_JS = (
    "<script>(function(){var r=document.querySelector('.pk[data-autoplay]');if(!r)return;"
    "var s=[].slice.call(r.querySelectorAll('.pk-slide')),d=[].slice.call(r.querySelectorAll('.pk-dot')),"
    "w=r.querySelector('.pk-dots');if(s.length<2||!w)return;"
    "var i=0,t=null,hold=false,mq=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)');"
    "function go(n){i=(n+s.length)%s.length;s.forEach(function(el,k){el.classList.toggle('is-active',k===i)});"
    "d.forEach(function(el,k){el.setAttribute('aria-current',k===i?'true':'false')})}"
    "function stop(){if(t){clearInterval(t);t=null}}"
    "function start(){stop();if(r.getAttribute('data-autoplay')!=='true'||hold||document.hidden||(mq&&mq.matches))return;"
    "t=setInterval(function(){go(i+1)},(parseInt(r.getAttribute('data-interval'),10)||6)*1000)}"
    "w.hidden=false;"
    "d.forEach(function(el,k){el.addEventListener('click',function(){go(k);start()})});"
    "r.addEventListener('pointerenter',function(ev){if(ev.pointerType==='mouse'){hold=true;stop()}});"
    "r.addEventListener('pointerleave',function(ev){if(ev.pointerType==='mouse'){hold=false;start()}});"
    "r.addEventListener('focusin',function(){hold=true;stop()});"
    "r.addEventListener('focusout',function(ev){if(!r.contains(ev.relatedTarget)){hold=false;start()}});"
    "document.addEventListener('visibilitychange',start);"
    "if(mq&&mq.addEventListener)mq.addEventListener('change',start);"
    "start()})();</script>")


def _date_ja(d) -> str:
    return f"{d.year}年{d.month}月{d.day}日"


def _head(title: str, more_href: str | None = None, more: str = "もっと見る") -> str:
    link = f'<a href="{more_href}">{more}</a>' if more_href else ""
    return f'<div class="top-hd"><h2>{title}</h2>{link}</div>'


# ---------- ピックアップバナー ----------
def _date_overlay(d) -> str:
    return (f'<time class="pk-date" datetime="{d.isoformat()}"><span class="pk-ym">{d.year}　{d.month}月</span>'
            f'<span class="pk-d">{d.day}</span><span class="pk-w">{WEEK[d.weekday()]}曜日</span></time>')


def _fallback() -> str:
    return ('<div class="pk-slide pk-fb is-active"><div class="pk-fb-in">'
            '<img class="pk-fb-logo" src="/assets/img/logo-rubita@2x.png" width="48" height="60" alt="">'
            f'<div class="pk-fb-tx"><span class="pk-fb-name">LUBITA WORKS</span><span class="pk-fb-tag">{e(TAGLINE)}</span></div>'
            '</div></div>')


def _pickup(pk: dict, latest_col: Article | None) -> str:
    slides = pk["slides"]
    if slides:
        parts = []
        for i, s in enumerate(slides):
            lead = ' fetchpriority="high"' if i == 0 else ' loading="lazy"'
            parts.append(f'<a class="pk-slide{" is-active" if i == 0 else ""}" href="{e(s["href"])}">'
                         f'<img src="{e(s["image"])}" alt="{e(s["alt"])}" width="1280" height="720"{lead}></a>')
        stage = "".join(parts)
    else:
        stage = _fallback()
    dots = ""
    if len(slides) > 1:
        n = len(slides)
        btns = "".join(f'<button type="button" class="pk-dot" aria-label="バナー {i} / {n}" aria-current="{"true" if i == 1 else "false"}"></button>'
                       for i in range(1, n + 1))
        dots = f'<div class="pk-dots" role="group" aria-label="バナーの切り替え" hidden>{btns}</div>'
    date = _date_overlay(latest_col.date) if latest_col else ""
    return (f'<section class="pk" data-autoplay="{"true" if pk["autoplay"] else "false"}" data-interval="{pk["interval_seconds"]}" '
            f'aria-label="ピックアップ"><div class="pk-stage">{stage}</div>{date}{dots}</section>{PICKUP_JS if len(slides) > 1 else ""}')


# ---------- コラム全文（コラムの個別ページと同じ部品・クラス） ----------
def _column(a: Article, cols: list[Article], root: Path, today) -> str:
    prev, _ = neighbors(cols, a)
    new = '<span class="acard-new">NEW</span>' if 0 <= (today - a.date).days <= NEW_DAYS else ""
    if a.image:
        cap = a.meta.get("caption", "").strip()   # 画像の説明（任意）。frontmatter の caption:
        capx = f'<p class="col-cap">{e(cap)}</p>' if cap else ""
        fig = (f'<div class="col-image"><img src="{e(a.image)}" alt="{e(a.title)}" width="780" height="1040" loading="lazy">'
               f'{capx}</div>')
        cls = "col-wrap"
    else:
        fig, cls = "", "col-wrap no-image"
    return (f'<section class="top-column" aria-label="コラム"><article class="col-article"><header class="col-head">'
            f'<p class="col-meta">{new}<a class="col-meta-k" href="/column/">コラム</a><a href="/rubirubita/">るびるびた</a>'
            f'<time datetime="{a.date.isoformat()}">{a.date.strftime("%Y.%m.%d")}</time></p>'
            f'<h2><a href="{e(home_href(a))}">{e(a.title)}</a></h2></header>'
            f'<div class="{cls}"><div class="col-body prose">{render_body(a, root)}'
            f'<p class="col-sign"><a href="/rubirubita/">るびるびた</a></p></div>'
            f'<p class="col-more"><a href="{e(home_href(a))}">続きを読む</a></p>{fig}</div>'
            f'{article_footer(a, prev=prev)}</article></section>')


# ---------- 今日の1カット ----------
def _cut(a: Article, today) -> str:
    new = '<span class="acard-new">NEW</span>' if 0 <= (today - a.date).days <= NEW_DAYS else ""
    img = (f'<img src="{e(a.image)}" alt="" width="1280" height="720" loading="lazy">' if a.image
           else '<span class="acard-ph" aria-hidden="true"></span>')
    credit = f'『{a.meta["film"]}』（{a.meta["year"]}）　{a.meta["director"]}監督'
    one = f'<span class="top-cut-sum">{e(a.summary)}</span>' if a.summary else ""
    return (f'<section class="top-cut top-sec" aria-label="今日の1カット">{_head("今日の1カット", "/cut/")}'
            f'<a class="top-cutcard" href="{e(home_href(a))}"><span class="top-cutimg">{img}</span>'
            f'<span class="top-cuttx"><span class="top-cut-meta">{new}{e(credit)}</span>'
            f'<b>{e(a.title)}</b>{one}</span></a></section>')


# ---------- 連載・企画・アプリ・お知らせ ----------
def _series(arts: list[Article], names: dict[str, str], today) -> str:
    rows = [a for a in arts if a.section == "series"][:SERIES_COUNT]   # 新しい順。コラム・1カットは入れない
    if not rows:
        return ""
    lis = "".join(f'<li>{article_card(a, today, names.get(a.program))}</li>' for a in rows)
    return (f'<section class="top-series top-sec">{_head("連載", "/series/")}'
            f'<ul class="series-grid">{lis}</ul></section>')


def _programs() -> str:
    lis = "".join(f'<li class="top-prog"><a href="/series/{e(p.slug)}/"><span class="top-prog-img">'
                  f'<img src="{e(p.banner)}" alt="{e(p.name)}" width="1280" height="720" loading="lazy"></span></a></li>'
                  for p in load_programs())
    return f'<section class="top-progs-sec top-sec">{_head("企画からえらぶ")}<ul class="top-progs">{lis}</ul></section>'


def _app_tile(a: dict) -> str:
    """つくったものの1枚（見本どおり: アイコン・名前・一言・黒い App Store ボタン）。ストアへは計測つきの /go/<slug>/ の仕組み。"""
    s = e(a["slug"])
    btns = f'<a href="/go/{s}/ios/">App Store</a>'
    if a.get("play_pkg"):
        btns += f'<a href="/go/{s}/android/">Google Play</a>'
    return (f'<div class="top-app"><a class="top-app-ic" href="/apps/{s}/">'
            f'<img src="/assets/img/icons/{s}.png" alt="" width="44" height="44" loading="lazy"></a>'
            f'<a class="top-app-nm" href="/apps/{s}/">{e(a["name"])}</a><span class="top-app-tg">{e(a["tagline"])}</span>'
            f'<div class="top-app-btn">{btns}</div></div>')


def _apps(apps: list[dict]) -> str:
    # 力を入れているアプリ（絶対ロック・二度寝ロック。apps.json に無いものは飛ばす）→ works_order.json の順
    order = load_works_order()   # 並び順は実データで検証し、渡された apps に書かれた slug が無ければ読み飛ばす
    feat = [s for s, _, _ in FEATURE]
    by = {a["slug"]: a for a in apps}
    first = [by[s] for s in feat if s in by]
    rest = apply_order([a for a in apps if a["slug"] not in feat], order["apps"])
    lis = "".join(f'<li>{_app_tile(a)}</li>' for a in (first + rest)[:TOP_APPS])
    return (f'<section class="top-apps top-sec">{_head("つくったもの", "/works/")}'
            f'<ul class="top-appgrid">{lis}</ul></section>')


def _news(items: list[dict]) -> str:
    inner = (pages_news.news_list(items[:TOP_NEWS], fold=3, uid="top") if items else '<p class="muted">お知らせは、まだありません。</p>')
    return f'<section class="top-news top-sec">{_head("お知らせ", "/news/")}{inner}</section>'


def build(root: Path = ROOT, *, apps: list[dict] | None = None, stickers: list[dict] | None = None,
          pickup_path: Path | None = None) -> dict[str, str]:
    root = Path(root)
    today = today_jst()
    arts = load_articles(root, today)          # 新しい順・公開済みのみ
    cols = [a for a in arts if a.section == "column"]
    latest_col = cols[0] if cols else None
    cut = todays_cut(arts, today)
    apps, stickers = pages_news.load_data(apps, stickers)
    names = {p.slug: p.name for p in load_programs()}

    blocks = [
        f'<h1 class="sr-only">{e(TITLE)}</h1>',
        _pickup(load_pickup(pickup_path, root), latest_col),
        _column(latest_col, cols, root, today) if latest_col else "",
        _cut(cut, today) if cut else "",
        _series(arts, names, today),
        _programs(),
        _apps(apps),
        _news(pages_news.news_items(apps, stickers)),
    ]
    body = "\n".join(b for b in blocks if b)

    # 構造化データ: サイト名の別名（カナ・ひらがな）をGoogleに伝える。表示には出ない
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": "LUBITA WORKS",
         "alternateName": ["ルビタワークス", "るびたわーくす"], "inLanguage": "ja"},
        {"@type": "Organization", "@id": f"{SITE}/#org", "url": f"{SITE}/", "name": "LUBITA WORKS",
         "alternateName": ["ルビタワークス", "るびたわーくす"], "sameAs": [X_URL]},
    ]}
    head_extra = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"
    return {"/": page(title="", full_title=TITLE, path="/", body=body, head_extra=head_extra, desc=DESC)}
