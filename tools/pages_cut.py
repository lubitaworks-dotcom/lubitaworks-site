"""今日の1カット: 一覧 /cut/（新しい順）と個別 /cut/<slug>/（画像16:9＋短文）。

frontmatter（cut）: 標準項目に加えて film（作品名）・year（公開年・数字）・director（監督）が必須。summary が「一言」。
権利の確認状況は公開物にもfrontmatterにも持たない（編集部の内部表にだけ書く）。権利に関するキーが
frontmatter に入っていたらビルドを止める（うっかり公開しないための番人）。"""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path

from content import Article, load_articles, today_jst
from lib import breadcrumb, page
from pages_column import _plain
from render import render_body
from site_parts import article_card, article_footer, home_href

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = (("film", "作品名"), ("year", "公開年"), ("director", "監督"))
DENY_KEYS = ("rights", "right", "copyright", "cleared", "clear", "license", "licence", "still_ok", "権利", "著作", "確認済")


def _where(a: Article) -> str:
    return f"content/cut/{a.slug}.md"


def _check(arts: list[Article]) -> None:
    for a in arts:
        for k in a.meta:
            if any(d in k.lower() for d in DENY_KEYS):
                raise ValueError(f"{_where(a)}: 権利に関する項目 {k!r} は frontmatter に書けません（編集部の内部表にだけ書く）")
        for key, label in REQUIRED:
            if not a.meta.get(key, "").strip():
                raise ValueError(f"{_where(a)}: 今日の1カットには {key}（{label}）が必要です")
        if not re.fullmatch(r"\d{4}", a.meta["year"].strip()):
            raise ValueError(f"{_where(a)}: year は西暦4桁の数字にしてください: {a.meta['year']!r}")


def _film(a: Article) -> str:
    return f"{a.meta['film']}（{a.meta['year']}）"


def _ymd_ja(d) -> str:
    return f"{d.year}年{d.month}月{d.day}日"


def _list(arts, today) -> str:
    if not arts:
        inner = '<p class="muted">準備中です。もうすこしお待ちください。</p>'
    else:
        lis = "".join(f'<li>{article_card(a, today)}<p class="cut-film">{e(_film(a))}</p></li>' for a in arts)
        inner = f'<ul class="series-grid cut-grid">{lis}</ul>'
    body = (f'<section class="blk"><div class="tag">CUT</div><h1 class="hh">今日の1カット</h1>'
            f'<p class="muted">映画のなかの、ひとつの場面から。毎日ひとつ、うれしい発見。</p>{inner}</section>')
    return page(title="今日の1カット", desc="映画のなかのひとつの場面を、毎日ひとつ。これまでの1カットを新しい順に並べています。",
                path="/cut/", body=body, crumb=breadcrumb(("今日の1カット", None)))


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
            f'<nav class="colnav" aria-label="前後の1カット">{nav}</nav>{article_footer(a, prev=prev)}</article>')
    return page(title=f"{a.title}｜今日の1カット", desc=a.summary or _plain(a.body), path=home_href(a), body=body,
                crumb=breadcrumb(("今日の1カット", "/cut/"), (a.title, None)),
                og_image=a.image or "/assets/img/og.png")


def build(root: Path = ROOT) -> dict[str, str]:
    root = Path(root)
    today = today_jst()
    arts = [a for a in load_articles(root, today) if a.section == "cut"]
    _check(arts)
    out = {"/cut/": _list(arts, today)}
    for a in arts:
        out[home_href(a)] = _detail(a, arts, root)
    return out
