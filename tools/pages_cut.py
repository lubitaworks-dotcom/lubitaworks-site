"""今日の1カット: 一覧 /cut/（新しい順）と個別 /cut/<slug>/（画像16:9＋短文）。

frontmatter（cut）: 標準項目に加えて film（作品名）・year（公開年・数字）・director（監督）が必須。summary が「一言」。
権利の確認状況は公開物にもfrontmatterにも持たない（編集部の内部表にだけ書く）。権利に関するキーが
frontmatter に入っていたらビルドを止める（うっかり公開しないための番人）。"""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path

from content import Article, check_article, load_articles, publish_date_jst, today_jst
from lib import breadcrumb, page
from pages_column import _plain
from render import render_body
from site_parts import article_card, article_footer, article_jsonld, home_href, others_block, site_blurb

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = (("film", "作品名"), ("year", "公開年"), ("director", "監督"))
DENY_KEYS = ("rights", "right", "copyright", "cleared", "clear", "license", "licence", "still_ok", "権利", "著作", "確認済")


def _where(a: Article) -> str:
    return f"content/cut/{a.slug}.md"


def _check(arts: list[Article]) -> None:
    for a in arts:
        check_article(a)


def _film(a: Article) -> str:
    return f"{a.meta['film']}（{a.meta['year']}）"


def _ymd_ja(d) -> str:
    return f"{d.year}年{d.month}月{d.day}日"


CUT_TOP = 12   # /cut/ に出す件数（新しい順）。それ以前は月別ページ /cut/YYYY-MM/ へ


def _ym(a: Article) -> str:
    return a.date.strftime("%Y-%m")


def _ym_ja(ym: str) -> str:
    return f"{int(ym[:4])}年{int(ym[5:])}月"


def _chips(months: list[str], current: str | None = None) -> str:
    """月別のチップ（新しい月が先）。記事のある月だけ。現在の月は aria-current。"""
    items = "".join(
        f'<a href="/cut/{m}/"{" aria-current=\"page\"" if m == current else ""}>{_ym_ja(m)}</a>' for m in months)
    return f'<nav class="cut-months" aria-label="月別">{items}</nav>' if months else ""


def _list(shown, months, today, ym: str | None = None) -> str:
    if not shown:
        inner = '<p class="muted">準備中です。もうすこしお待ちください。</p>'
    else:
        lis = "".join(f'<li>{article_card(a, today)}<p class="cut-film">{e(_film(a))}</p></li>' for a in shown)
        inner = f'<ul class="series-grid cut-grid">{lis}</ul>'
    if ym:
        title, path, crumb = f"今日の1カット｜{_ym_ja(ym)}", f"/cut/{ym}/", breadcrumb(("今日の1カット", "/cut/"), (_ym_ja(ym), None))
        desc = f"映画のなかのひとつの場面を、毎日ひとつ。{_ym_ja(ym)}の1カットの一覧です。"
        lead = f"{_ym_ja(ym)}の1カット。"
    else:
        title, path, crumb = "今日の1カット", "/cut/", breadcrumb(("今日の1カット", None))
        desc = "映画のなかのひとつの場面を、毎日ひとつ。最近の1カットと、月ごとの一覧への入口です。"
        lead = "映画のなかの、ひとつの場面から。毎日ひとつ、うれしい発見。"
    body = (f'<section class="blk"><div class="tag">CUT</div><h1 class="hh">{e(title.split("｜")[0])}'
            f'{"｜" + e(_ym_ja(ym)) if ym else ""}</h1><p class="muted">{lead}</p>{_chips(months, ym)}{inner}</section>')
    return page(title=title, desc=desc, path=path, body=body, crumb=crumb)


def _desc(a: Article) -> str:
    """検索結果に出る説明文。作品名・公開年・監督名＋一言。短すぎれば、サイトの説明を足して50字以上にする。"""
    one = a.summary or _plain(a.body)
    d = f"『{a.meta['film']}』（{a.meta['year']}）{a.meta['director']}監督。{one}"
    if len(d) < 50:
        d += " 映画のなかの、ひとつの場面から。毎日ひとつ、うれしい発見。"
    return d


def _detail(a: Article, arts: list[Article], root: Path) -> str:
    same = sorted(arts, key=lambda x: (x.date, x.slug))   # 公開済みだけ（古い→新しい）
    i = same.index(a)
    prev = same[i - 1] if i > 0 else None
    nxt = same[i + 1] if i + 1 < len(same) else None
    text = render_body(a, root)
    alt = f"{a.title}（{a.meta['film']}）"
    fig = (f'<div class="cut-image"><img src="{e(a.image)}" alt="{e(alt)}" width="1280" height="720"></div>'
           if a.image else "")
    nav = ""
    if prev:
        nav += f'<a class="colnav-prev" href="{e(home_href(prev))}"><small>&larr; 前の1カット</small>{e(prev.title)}</a>'
    nav += '<a class="colnav-list" href="/cut/"><small>&uarr;</small>1カットの一覧</a>'
    if nxt:
        nav += f'<a class="colnav-next" href="{e(home_href(nxt))}"><small>次の1カット &rarr;</small>{e(nxt.title)}</a>'
    one = f'<p class="cut-one">{e(a.summary)}</p>' if a.summary else ""
    body = (f'<article class="cut-article"><header class="col-head">'
            f'<p class="col-meta"><a href="/cut/">今日の1カット</a> · '
            f'<time datetime="{a.date.isoformat()}">{_ymd_ja(a.date)}</time></p>'
            f'<h1>{e(a.title)}</h1>'
            f'<p class="cut-credit">{e(a.meta["film"])}（{e(a.meta["year"])}）／監督：{e(a.meta["director"])}</p></header>'
            f'{fig}{one}<div class="cut-body prose">{text}</div>'
            f'<nav class="colnav" aria-label="前後の1カット">{nav}</nav>{article_footer(a, prev=prev)}'
            f'{others_block("ほかの1カット", [x for x in reversed(same) if x is not a])}{site_blurb()}</article>')
    return page(title=f"{a.title}｜今日の1カット", desc=_desc(a), path=home_href(a), body=body,
                crumb=breadcrumb(("今日の1カット", "/cut/"), (a.title, None)),
                og_image=a.image or "/assets/img/og-brand.jpg", og_type="article", head_extra=article_jsonld(a))


def build(root: Path = ROOT) -> dict[str, str]:
    root = Path(root)
    today = today_jst()
    arts = [a for a in load_articles(root, publish_date_jst()) if a.section == "cut"]
    _check(arts)
    months = sorted({_ym(a) for a in arts}, reverse=True)
    out = {"/cut/": _list(arts[:CUT_TOP], months, today)}
    for ym in months:
        out[f"/cut/{ym}/"] = _list([a for a in arts if _ym(a) == ym], months, today, ym)
    for a in arts:
        out[home_href(a)] = _detail(a, arts, root)
    return out
