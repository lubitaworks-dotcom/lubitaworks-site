"""コラム: 一覧 /column/（月ごと・新しい順）と個別 /column/<slug>/。"""
from __future__ import annotations

import re
from html import escape as e
from pathlib import Path

from content import load_articles, neighbors, publish_date_jst, today_jst
from lib import breadcrumb, page
from paging import page_path, page_title, pager_html, paginate
from render import render_body
from site_parts import (MORE_LINKS, NEW_DAYS, article_footer, article_jsonld, home_href, more_block, reads_list,
                        recent_columns, site_blurb)

ROOT = Path(__file__).resolve().parent.parent
WEEK = "月火水木金土日"


def _plain(body: str, n: int = 80) -> str:
    t = re.sub(r"^\s*(:::.*|#+\s*)", "", body, flags=re.M)
    t = re.sub(r"[*_`>\[\]()!]|\s+", "", t)
    return t[:n] + ("…" if len(t) > n else "")   # 紹介文が空のときの代わり。入りきらない部分は「…」にする


PER_PAGE = 30


def _frame(inner: str, n: int) -> str:
    body = (f'<section class="blk"><div class="tag">COLUMN</div><h1 class="hh">コラム</h1>'
            f'<p class="muted">るびるびたが、思いついたときに書いている小さな読みもの。</p>{inner}</section>')
    desc = "るびるびたが思いついたときに書く、小さな読みもの。バックナンバーを月ごとに並べています。"
    crumb = (breadcrumb(("コラム", None)) if n == 1
             else breadcrumb(("コラム", "/column/"), (page_title("", n).strip("（）"), None)))
    return page(title=page_title("コラム", n), desc=page_title(desc, n), path=page_path("/column/", n),
                body=body, crumb=crumb)


def _page(chunk, n: int, total: int, today) -> str:
    months: dict[tuple[int, int], list] = {}
    for a in chunk:  # load_articles は新しい順。月のまとめはこのページ内だけ
        months.setdefault((a.date.year, a.date.month), []).append(a)
    parts = []
    for (y, m), rows in months.items():
        lis = []
        for a in rows:
            new = '<span class="acard-new">NEW</span>' if 0 <= (today - a.date).days <= NEW_DAYS else ""
            lis.append(
                f'<li><a href="{e(home_href(a))}"><time class="acard-date" datetime="{a.date.isoformat()}">'
                f'{a.date.month:02d}.{a.date.day:02d} ({WEEK[a.date.weekday()]})</time>{new}'
                f'<span class="col-list-title">{e(a.title)}</span></a></li>')
        parts.append(f'<h2 class="col-month">{y}年{m}月</h2><ul class="col-list">{"".join(lis)}</ul>')
    return _frame("".join(parts) + pager_html("/column/", n, total), n)


def _list_pages(arts, today) -> dict[str, str]:
    if not arts:
        return {"/column/": _frame('<p class="muted">準備中です。もうすこしお待ちください。</p>', 1)}
    chunks = paginate(arts, PER_PAGE)
    return {page_path("/column/", n): _page(c, n, len(chunks), today) for n, c in enumerate(chunks, 1)}


def _detail(a, arts, root: Path) -> str:
    prev, nxt = neighbors(arts, a)
    text = render_body(a, root)
    d = a.date
    date_ja = f"{d.year}年{d.month}月{d.day}日"
    if a.image:
        fig = f'<div class="col-image"><img src="{e(a.image)}" alt="{e(a.title)}" width="780" height="1040"></div>'
        cls = "col-wrap"
    else:
        fig, cls = "", "col-wrap no-image"
    nav = ""
    if prev:
        nav += f'<a class="colnav-prev" href="{e(home_href(prev))}"><small>&larr; 前のコラム</small>{e(prev.title)}</a>'
    if nxt:
        nav += f'<a class="colnav-next" href="{e(home_href(nxt))}"><small>次のコラム &rarr;</small>{e(nxt.title)}</a>'
    body = (f'<article class="col-article"><header class="col-head">'
            f'<p class="col-meta"><span>コラム</span> · <span>るびるびた</span> · '
            f'<time datetime="{d.isoformat()}">{date_ja}</time></p><h1>{e(a.title)}</h1></header>'
            f'<div class="{cls}"><div class="col-body prose">{text}'
            f'<p class="col-sign"><a href="/rubirubita/">るびるびた</a></p></div>{fig}</div>'
            f'<nav class="colnav" aria-label="前後のコラム">{nav}</nav>'
            f'{article_footer(a, prev=prev)}'
            f'{more_block("ほかの読みもの", reads_list(recent_columns(arts, a)) + MORE_LINKS)}{site_blurb()}</article>')
    desc = a.summary or _plain(a.body)
    return page(title=f"{a.title}｜コラム", desc=desc, path=home_href(a), body=body,
                crumb=breadcrumb(("コラム", "/column/"), (a.title, None)),
                og_image=a.image or "/assets/img/og-brand.jpg", og_type="article", head_extra=article_jsonld(a))


def build(root: Path = ROOT) -> dict[str, str]:
    root = Path(root)
    today = today_jst()
    arts = [a for a in load_articles(root, publish_date_jst()) if a.section == "column"]
    out = _list_pages(arts, today)
    for a in arts:
        out[home_href(a)] = _detail(a, arts, root)
    return out
