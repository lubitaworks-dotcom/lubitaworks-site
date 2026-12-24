"""トップページ。上から: ピックアップバナー（日めくりの日付つき）→ コラム全文 → 記事末の3点セット → 今日の1カット
→ 連載（6本）→ 企画からえらぶ → つくったもの → お知らせ。図鑑は載せない。
記事は load_articles が「今日まで」に絞るので、未来日付のものはどこにも出ない。"""
from __future__ import annotations

import json
import re
from html import escape as e
from pathlib import Path

import pages_news
import parts
from content import Article, load_articles, neighbors, publish_date_jst, today_jst
from lib import SITE, SNS, TAGLINE, banner_img, page
from pages_column import WEEK
from pages_works import FEATURE
from render import render_body
from site_parts import (NEW_DAYS, app_tile, apply_order, article_card, article_footer, home_href,
                        load_programs, load_pickup, load_works_order, todays_cut)

ROOT = Path(__file__).resolve().parent.parent
TITLE = f"LUBITA WORKS｜{TAGLINE}"
DESC = "LUBITA WORKS（ルビタワークス）は、毎日ひとつ、うれしい発見を届ける読みもののサイト。コラム・連載・今日の1カットと、アプリ・LINEスタンプを並べています。"
SERIES_COUNT = 6      # 連載の欄（3列×2行）
TOP_STAMPS = 4        # つくったものの欄に出すスタンプのセット数（日本向けの新しい順）
TOP_APPS = 4          # つくったものの欄（もっと見る → /works/）
INTRO_BASE = "LUBITA WORKS は、アプリやLINEスタンプをつくる個人のサイトです。"   # 初見向けの説明（運営者の氏名・住所は出さない）
INTRO = INTRO_BASE + "毎日ひとつ、読みものを更新しています。"


def intro_text(today, pub) -> str:
    """トップの紹介文。プレオープン中（記事を出す基準日が今日より先）は、更新を始める日を案内する。その日を過ぎれば通常の文に戻る。"""
    if pub > today:
        return INTRO_BASE + f"{pub.year}年{pub.month}月{pub.day}日から、毎日更新をはじめます。"
    return INTRO
TOP_NEWS = 5          # お知らせの欄（もっと見る → /news/）

# 外部読み込み・eval なし。JSが無ければ1枚目だけが見え、丸印は出ない（hidden のまま）。
# 自動切り替えは、設定がオン・動きを減らす設定でない・タブが見えている・マウスやフォーカスが乗っていないときだけ。
PICKUP_JS = (
    "<script>(function(){var r=document.querySelector('.pk[data-autoplay]');if(!r)return;"
    "var s=[].slice.call(r.querySelectorAll('.pk-slide')),d=[].slice.call(r.querySelectorAll('.pk-dot')),"
    "w=r.querySelector('.pk-dots'),ar=[].slice.call(r.querySelectorAll('.pk-arrow'));if(s.length<2||!w)return;"
    "var i=0,t=null,hold=false,mq=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)');"
    "function go(n){i=(n+s.length)%s.length;s.forEach(function(el,k){el.classList.toggle('is-active',k===i)});"
    "d.forEach(function(el,k){el.setAttribute('aria-current',k===i?'true':'false')})}"
    "function stop(){if(t){clearInterval(t);t=null}}"
    "function start(){stop();if(r.getAttribute('data-autoplay')!=='true'||hold||document.hidden||(mq&&mq.matches))return;"
    "t=setInterval(function(){go(i+1)},(parseInt(r.getAttribute('data-interval'),10)||6)*1000)}"
    "var sx=0,sy=0;r.addEventListener('touchstart',function(ev){var t=ev.touches[0];sx=t.clientX;sy=t.clientY},{passive:true});"
    "r.addEventListener('touchend',function(ev){var t=ev.changedTouches[0],dx=t.clientX-sx,dy=t.clientY-sy;if(Math.abs(dx)>40&&Math.abs(dx)>Math.abs(dy)*1.5){go(i+(dx<0?1:-1));start()}},{passive:true});"
    "w.hidden=false;ar.forEach(function(el){el.hidden=false;el.addEventListener('click',function(){go(i+(el.getAttribute('data-dir')==='prev'?-1:1));start()})});"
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
            '<img class="pk-fb-logo" src="/assets/img/logo/rubita-3d-256.png" width="188" height="256" alt="">'
            '<img class="pk-fb-lockup" src="/assets/img/logo/lubita-lockup-dark.svg" width="1658" height="345" '
            f'alt="LUBITA WORKS {e(TAGLINE)}">'
            '</div></div>')


def _pickup(pk: dict, today) -> str:
    slides = pk["slides"]
    if slides:
        parts = []
        for i, s in enumerate(slides):
            lead = ' fetchpriority="high"' if i == 0 else ' loading="lazy"'
            cap = ""
            if s.get("title"):
                sub = f'<small class="pk-cap-s">{e(s["subtitle"])}</small>' if s.get("subtitle") else ""
                cap = f'<span class="pk-cap"><b class="pk-cap-t">{e(s["title"])}</b>{sub}</span>'
            img = s["image"]
            sset = ""
            if img.endswith(".webp"):   # 720px版はビルドが作る（build.pickup_variant）。スマホは小さい方を読む
                sset = f' srcset="{e(img[:-5])}-720.webp 720w, {e(img)} 1280w" sizes="(max-width: 1000px) 100vw, 1000px"'
            parts.append(f'<a class="pk-slide{" is-active" if i == 0 else ""}" href="{e(s["href"])}">'
                         f'<img src="{e(img)}"{sset} alt="{e(s["alt"])}" width="1280" height="720"{lead}>{cap}</a>')
        stage = "".join(parts)
    else:
        stage = _fallback()
    dots = ""
    if len(slides) > 1:
        n = len(slides)
        btns = "".join(f'<button type="button" class="pk-dot" aria-label="バナー {i} / {n}" aria-current="{"true" if i == 1 else "false"}"></button>'
                       for i in range(1, n + 1))
        dots = f'<div class="pk-dots" role="group" aria-label="バナーの切り替え" hidden>{btns}</div>'
        dots += ('<button type="button" class="pk-arrow pk-prev" data-dir="prev" aria-label="前のバナー" hidden>◀</button>'
                 '<button type="button" class="pk-arrow pk-next" data-dir="next" aria-label="次のバナー" hidden>▶</button>')
    date = _date_overlay(today)          # 日めくり: コラムに関係なく、ビルドした日（日本時間）の日付
    return (f'<section class="pk" data-autoplay="{"true" if pk["autoplay"] else "false"}" data-interval="{pk["interval_seconds"]}" '
            f'aria-label="ピックアップ"><div class="pk-stage">{stage}</div>{date}{dots}</section>{PICKUP_JS if len(slides) > 1 else ""}')


# ---------- コラム全文（コラムの個別ページと同じ部品・クラス） ----------
FOLD_MOBILE_CHARS = 400   # この文字数以上のコラムは、スマホで途中まで折りたたむ
FOLD_PC_CHARS = 800       # PCで折りたたむ文字数（PCは横が広く、同じ文字数でも短く見える）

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
    body_html = render_body(a, root)
    n = len(re.sub(r"<[^>]+>", "", body_html).strip())   # 本文の文字数（タグを除く）
    fold = ("" + (" cf-m" if n >= FOLD_MOBILE_CHARS else "") + (" cf-pc" if n >= FOLD_PC_CHARS else ""))
    return (f'<section class="top-column" aria-label="コラム"><article class="col-article"><header class="col-head">'
            f'<p class="col-meta">{new}<a class="col-meta-k" href="/column/">コラム</a><a href="/rubirubita/">るびるびた</a>'
            f'<time datetime="{a.date.isoformat()}">{a.date.strftime("%Y.%m.%d")}</time></p>'
            f'<h2><a href="{e(home_href(a))}">{e(a.title)}</a></h2></header>'
            # 長いコラムは、本文を途中まで見せて「続きを読む」で開く（CSSだけ。HTMLの本文は全文のまま）。
            # スマホは約400字から、PCは約800字から。短いコラムには出さない（cf-m / cf-pc が付かなければボタンも出ない）
            f'<div class="colfold{fold}"><input type="checkbox" class="colfold-chk" id="colfold" aria-label="コラムの続きを読む">'
            f'<div class="{cls}"><div class="col-body prose">{body_html}'
            f'<p class="col-sign"><a href="/rubirubita/">るびるびた</a></p></div>'
            f'{fig}</div>'
            f'<label class="colfold-btn" for="colfold"><span class="cf-open">続きを読む</span><span class="cf-close">閉じる</span></label></div>'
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
            f'<b>{e(a.title)}</b>{one}'
            f'<span class="top-cut-more">この場面の解説と裏話を読む</span></span></a></section>')


# ---------- 連載・企画・アプリ・お知らせ ----------
def _series(arts: list[Article], names: dict[str, str], today) -> str:
    ser = [a for a in arts if a.section == "series"]   # 新しい順。コラム・1カットは入れない
    # どの連載も1本は載るように、まず各連載の最新1本を選び、残りの枠を新しい順に埋める（並びは新しい順のまま）
    picked, seen = set(), set()
    for k, a in enumerate(ser):
        if a.program not in seen and len(picked) < SERIES_COUNT:
            seen.add(a.program)
            picked.add(k)
    for k in range(len(ser)):
        if len(picked) >= SERIES_COUNT:
            break
        picked.add(k)
    rows = [ser[k] for k in sorted(picked)]
    if not rows:
        return ""
    lis = "".join(f'<li>{article_card(a, today, names.get(a.program))}</li>' for a in rows)
    return (f'<section class="top-series top-sec">{_head("連載", "/series/")}'
            f'<ul class="series-grid">{lis}</ul></section>')


def _programs() -> str:
    lis = "".join(f'<li class="top-prog"><a href="/series/{e(p.slug)}/"><span class="top-prog-img">'
                  f'{banner_img(p.banner, "(max-width: 899px) 50vw, 230px", alt=p.name)}</span></a></li>'
                  for p in load_programs())
    return f'<section class="top-progs-sec top-sec">{_head("企画からえらぶ")}<ul class="top-progs">{lis}</ul></section>'


def _stamp_tile(x: dict) -> str:
    """スタンプ1セットのタイル。画像はスタンプのメイン画像（動くスタンプも同じ）。アプリのタイルと同じ寸法・並び。"""
    s = e(x["slug"])
    btns = f'<a href="/stickers/{s}/">詳しく見る</a>'
    if x.get("line_url"):
        btns += f'<a href="{e(x["line_url"])}">LINEで見る</a>'
    return (f'<div class="top-app top-stk"><a class="top-app-ic" href="/stickers/{s}/">'
            f'<img src="/assets/img/stickers/{s}-main.webp" alt="" width="240" height="240" loading="lazy"></a>'
            f'<a class="top-app-nm" href="/stickers/{s}/">{parts.nb(x["name"])}</a>'
            f'<span class="top-app-tg">{x["count"]}個入り</span><div class="top-app-btn">{btns}</div></div>')


def _apps(apps: list[dict], stickers: list[dict]) -> str:
    # 注目のアプリ（絶対ロック・二度寝ロック。apps.json に無いものは飛ばす）→ works_order.json の順
    order = load_works_order()   # 並び順は実データで検証し、渡された apps に書かれた slug が無ければ読み飛ばす
    feat = [s for s, _, _ in FEATURE]
    by = {a["slug"]: a for a in apps}
    first = [by[s] for s in feat if s in by]
    rest = apply_order([a for a in apps if a["slug"] not in feat], order["apps"])
    lis = "".join(f'<li>{app_tile(a)}</li>' for a in (first + rest)[:TOP_APPS])
    stamps = parts.jp_stickers(parts.newest_first(x for x in stickers if x.get("visible")))[:TOP_STAMPS]
    stk = ""
    if stamps:   # 海外限定版は出さない（日本では買えない）。新しい順
        slis = "".join(f'<li>{_stamp_tile(x)}</li>' for x in stamps)
        stk = f'<h3 class="top-sub">LINEスタンプ</h3><ul class="top-appgrid top-stkgrid">{slis}</ul>'
    return (f'<section class="top-apps top-sec">{_head("つくったもの", "/works/")}'
            f'<h3 class="top-sub">アプリ</h3><ul class="top-appgrid">{lis}</ul>{stk}</section>')


def _news(items: list[dict]) -> str:
    inner = (pages_news.news_list(items[:TOP_NEWS], fold=3, uid="top") if items else '<p class="muted">お知らせは、まだありません。</p>')
    return f'<section class="top-news top-sec">{_head("お知らせ", "/news/")}{inner}</section>'


def build(root: Path = ROOT, *, apps: list[dict] | None = None, stickers: list[dict] | None = None,
          pickup_path: Path | None = None) -> dict[str, str]:
    root = Path(root)
    today = today_jst()                        # 実際の今日（日めくり・NEW・新着の帯）
    pub = publish_date_jst()                   # 記事を出す基準日（プレオープン中は開設日まで先に出す）
    arts = load_articles(root, pub)            # 新しい順・公開済みのみ
    cols = [a for a in arts if a.section == "column"]
    latest_col = cols[0] if cols else None
    cut = todays_cut(arts, pub)
    apps, stickers = pages_news.load_data(apps, stickers)
    news = pages_news.news_items(apps, stickers)
    names = {p.slug: p.name for p in load_programs()}

    blocks = [
        f'<h1 class="sr-only">{e(TITLE)}</h1>',
        _pickup(load_pickup(pickup_path, root, pub), today),
        f'<p class="top-intro">{e(intro_text(today, pub))}</p>',
        pages_news.news_strip(news, today),   # 直近14日の新作（なければ出さない）
        _cut(cut, today) if cut else "",   # 毎日変わる今日の1カットを、コラム全文より先に見せる
        _column(latest_col, cols, root, today) if latest_col else "",
        _series(arts, names, today),
        _programs(),
        _apps(apps, stickers),
        _news(news),
    ]
    body = "\n".join(b for b in blocks if b)

    # 構造化データ: サイト名の別名（カナ・ひらがな）をGoogleに伝える。表示には出ない
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": f"{SITE}/#website", "url": f"{SITE}/", "name": "LUBITA WORKS",
         "alternateName": ["ルビタワークス", "るびたわーくす"], "inLanguage": "ja"},
        {"@type": "Organization", "@id": f"{SITE}/#org", "url": f"{SITE}/", "name": "LUBITA WORKS",
         "alternateName": ["ルビタワークス", "るびたわーくす"], "sameAs": [url for _, url, _ in SNS]},
    ]}
    head_extra = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"
    return {"/": page(title="", full_title=TITLE, path="/", body=body, head_extra=head_extra, desc=DESC)}
