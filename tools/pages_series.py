"""連載: 一覧 /series/、企画ページ /series/<企画>/、各話 /series/<企画>/<slug>/。

frontmatter（連載の記事）: season（弾の番号）・season_title（弾のタイトル）・episode（弾の中の話数）。
備忘録(kind: note)は env（確認した環境）・checked（確認した日）。未来日付の話は /series/<企画>/ に
「公開予定」の日付だけ出し、個別ページは作らない（content.load_upcoming）。"""
from __future__ import annotations

from html import escape as e
from pathlib import Path

from content import Article, Upcoming, load_articles, load_upcoming, publish_date_jst, today_jst
from lib import banner_img, breadcrumb, page
from paging import page_path, page_title, pager_html, paginate
from pages_column import _plain
from render import render_body
from site_parts import Program, article_card, article_footer, article_jsonld, home_href, load_programs, others_block, site_blurb

ROOT = Path(__file__).resolve().parent.parent
ROW_PER_PAGE = 20    # 行の一覧（制作のつまずき備忘録）
CARD_PER_PAGE = 12   # カードの一覧

def _where(a: Article) -> str:
    return f"content/series/{a.program or ''}/{a.slug}.md".replace("//", "/")


def _season(a: Article | Upcoming) -> int:
    raw = a.meta.get("season") if isinstance(a, Article) else a.season
    if not raw:
        return 0
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{_where(a) if isinstance(a, Article) else a.program}: season が整数ではありません: {raw!r}") from None


def _ymd_ja(d) -> str:
    return f"{d.year}年{d.month}月{d.day}日"


def _order_key(a: Article):
    return (_season(a), a.episode or 0, a.date, a.slug)


def _check(arts: list[Article], ups: list[Upcoming], progs: list[Program]) -> None:
    known = {p.slug for p in progs}
    for a in arts:
        if a.program is None:
            raise ValueError(f"{_where(a)}: 連載の記事は content/series/<企画>/ の中に置いてください")
        if a.program not in known:
            raise ValueError(f"{_where(a)}: 企画 {a.program!r} が tools/data/programs.json にありません")
        if a.kind == "script" and a.app:
            raise ValueError(f"{_where(a)}: 脚本(script)には app を指定できません")
    for u in ups:
        if u.program not in known:
            raise ValueError(f"content/series/{u.program}/: 企画 {u.program!r} が tools/data/programs.json にありません")


def _sub(p: Program) -> str:
    return f'<small class="ser-sub">{e(p.subtitle)}</small>' if p.subtitle else ""


def _banner(p: Program, lazy: bool = True, sizes: str = "(max-width: 640px) 100vw, 320px") -> str:
    return banner_img(p.banner, sizes, lazy=lazy)


# ---------- /series/ ----------
def _row(p: Program, pub: list[Article]) -> str:
    if pub:
        a = pub[0]  # 新しい順
        latest = (f'<p class="ser-latest"><small>最新</small> <a href="{e(home_href(a))}">{e(a.title)}</a> '
                  f'<time datetime="{a.date.isoformat()}">{_ymd_ja(a.date)}</time></p>')
    else:
        latest = '<p class="ser-latest muted">準備中</p>'
    href = f"/series/{p.slug}/"
    count = f'<p class="ser-count">公開{len(pub)}本</p>' if pub else ""
    return (f'<li class="ser-row"><a class="ser-banner" href="{e(href)}">{_banner(p)}</a>'
            f'<div class="ser-info"><h2><a href="{e(href)}">{e(p.name)}{_sub(p)}</a></h2>'
            f'<p class="ser-lead">{e(p.lead)}</p>{count}{latest}</div></li>')


def _others(p: Program, progs: list[Program], by_prog: dict[str, list[Article]]) -> str:
    """準備中の連載ページの行き止まりをなくす「ほかの連載」。記事のある連載だけ。"""
    rows = "".join(_row(q, by_prog[q.slug]) for q in progs if q.slug != p.slug and by_prog.get(q.slug))
    if not rows:
        return ""
    return f'<aside class="rd-more" aria-label="ほかの連載"><h2 class="rd-h">ほかの連載</h2><ul class="ser-rows">{rows}</ul></aside>'


def _index(progs: list[Program], by_prog: dict[str, list[Article]]) -> str:
    rows = [_row(p, by_prog.get(p.slug, [])) for p in progs]
    body = (f'<section class="blk"><div class="tag">SERIES</div><h1 class="hh">連載</h1>'
            f'<p class="muted">毎日ひとつ、うれしい発見。続きものの読みものを、企画ごとに。</p>'
            f'<ul class="ser-rows">{"".join(rows)}</ul></section>')
    return page(title="連載", desc="ひとり撮影所・Cafe de 桃色・制作のつまずき備忘録・街角レポ。企画ごとの連載の入口です。",
                path="/series/", body=body, crumb=breadcrumb(("連載", None)))


# ---------- /series/<企画>/ ----------
def _filter_bar(p: Program, active_tag: str | None, arts: list[Article], page_no: int = 1) -> str:
    """「すべて」＋記事のあるタグへの静的リンク。JavaScriptなし。tag_keys のないタグ・記事0本のタグは出さない。"""
    base = f"/series/{p.slug}/"
    keys = dict(p.tag_keys)
    tags = [t for t in keys if any(t in a.tags for a in arts)]
    if not tags:
        return ""

    def link(href: str, label: str, on: bool) -> str:
        # 1ページ目: 現在のページ。2ページ目以降: 絞り込みの選択中（現在ページはページ送りのspanだけが持つ）
        cur = (' aria-current="page"' if page_no <= 1 else ' aria-current="true"') if on else ""
        return f'<a href="{e(href)}"{cur}>{e(label)}</a>'
    items = link(base, "すべて", active_tag is None)
    items += "".join(link(f"{base}tag/{keys[t]}/", t, t == active_tag) for t in tags)
    return f'<div class="tagfilter" role="group" aria-label="タグで絞り込む">{items}</div>'


def _cards(arts, today, cls: str) -> str:
    lis = "".join(f"<li>{article_card(a, today)}</li>" for a in arts)
    return f'<ul class="series-grid {cls}">{lis}</ul>'


def _rows(arts) -> str:
    lis = []
    for a in arts:
        tags = f'<span class="muted ser-tags">{e("・".join(a.tags))}</span>' if a.tags else ""
        lis.append(f'<li><a href="{e(home_href(a))}">'
                   f'<time class="acard-date" datetime="{a.date.isoformat()}">{a.date.strftime("%Y.%m.%d")}</time>'
                   f'<span class="col-list-title">{e(a.title)}</span>{tags}</a></li>')
    return f'<ul class="col-list">{"".join(lis)}</ul>'


def _seasons(arts: list[Article], ups: list[Upcoming]) -> str:
    seasons: dict[int, list] = {}
    for a in arts:
        seasons.setdefault(_season(a), []).append(("pub", a.episode or 0, a))
    for u in ups:
        seasons.setdefault(_season(u), []).append(("up", u.episode or 0, u))
    parts = []
    for s in sorted(seasons):
        items = sorted(seasons[s], key=lambda t: (t[1], t[2].date))
        title = next((a.meta.get("season_title") for k, _, a in items if k == "pub" and a.meta.get("season_title")), "")
        head = f"第{s}弾 {title}".strip() if s else (title or "")
        lis = []
        for kind, ep, x in items:
            label = f"第{ep}話" if ep else ""
            if kind == "pub":
                time = f'<time class="acard-date" datetime="{x.date.isoformat()}">{x.date.strftime("%Y.%m.%d")}</time>'
                if x.image:   # 画像つきの話は、左に小さく出す（飾りなので alt は空）
                    thumb = (f'<span class="ep-thumb"><img src="{e(x.image)}" alt="" width="1280" height="720" loading="lazy"></span>')
                    lis.append(f'<li><a class="has-thumb" href="{e(home_href(x))}">{thumb}<span class="ep-tx">'
                               f'<span class="ep-no">{label}</span><span class="col-list-title">{e(x.title)}</span>{time}</span></a></li>')
                else:
                    lis.append(f'<li><a href="{e(home_href(x))}"><span class="ep-no">{label}</span>'
                               f'<span class="col-list-title">{e(x.title)}</span>{time}</a></li>')
            else:
                lis.append(f'<li class="ep-upcoming"><span class="ep-no">{label}</span>'
                           f'<span class="muted">公開予定 {_ymd_ja(x.date)}</span></li>')
        h2 = f'<h2 class="ser-season">{e(head)}</h2>' if head else ""
        parts.append(f'{h2}<ol class="ep-list">{"".join(lis)}</ol>')
    return "".join(parts)


def _hero(p: Program) -> str:
    return (f'<div class="ser-hero"><div class="ser-hero-img">{_banner(p, lazy=False, sizes="(max-width: 640px) 100vw, 500px")}</div>'
            f'<div><div class="tag">SERIES</div><h1 class="hh">{e(p.name)}{_sub(p)}</h1><p class="ser-lead">{e(p.lead)}</p></div></div>')


def _program_pages(p: Program, arts: list[Article], ups: list[Upcoming], today, others: str = "") -> dict[str, str]:
    """企画ページ /series/<企画>/（と …/page/N/）、タグの一覧 …/tag/<キー>/（と …/page/N/）。"""
    base = f"/series/{p.slug}/"
    desc = p.lead
    if p.slug == "machikado-no-mise":   # 話数一覧はページ分けしない
        inner = _seasons(arts, ups) if (arts or ups) else '<p class="muted">準備中です。もうすこしお待ちください。</p>' + others
        body = f'<section class="blk">{_hero(p)}{inner}</section>'
        return {base: page(title=f"{p.name}｜連載", desc=desc, path=base, body=body,
                           crumb=breadcrumb(("連載", "/series/"), (p.name, None)), og_image=p.banner)}
    if not arts:
        body = f'<section class="blk">{_hero(p)}<p class="muted">準備中です。もうすこしお待ちください。</p>{others}</section>'
        return {base: page(title=f"{p.name}｜連載", desc=desc, path=base, body=body,
                           crumb=breadcrumb(("連載", "/series/"), (p.name, None)), og_image=p.banner)}
    rows = p.slug == "tsumazuki-memo"
    per = p.per_page if p.per_page > 0 else (ROW_PER_PAGE if rows else CARD_PER_PAGE)
    cls = "big" if p.slug == "machikado-report" else ""
    pub = sorted(arts, key=lambda a: (a.date, a.slug), reverse=True)   # 新しい順
    keys = dict(p.tag_keys)
    out: dict[str, str] = {}

    def emit(items: list[Article], list_base: str, tag: str | None) -> None:
        chunks = paginate(items, per)
        for n, chunk in enumerate(chunks, 1):
            path = page_path(list_base, n)
            inner = (_rows(chunk) if rows else _cards(chunk, today, cls)) + pager_html(list_base, n, len(chunks))
            body = f'<section class="blk">{_hero(p)}{_filter_bar(p, tag, pub, n)}{inner}</section>'
            if tag is None:
                title, last = page_title(f"{p.name}｜連載", n), page_title(p.name, n)
                crumb = breadcrumb(("連載", "/series/"), (last, None)) if n == 1 else \
                    breadcrumb(("連載", "/series/"), (p.name, base), (page_title("", n).strip("（）"), None))
            else:
                title = page_title(f"{p.name}：{tag}｜連載", n)
                crumb = breadcrumb(("連載", "/series/"), (p.name, base),
                                   (tag if n == 1 else f"{tag}{page_title('', n)}", None))
            d = p.lead if tag is None else f"{p.lead}（{tag}の記事）"
            out[path] = page(title=title, desc=page_title(d, n), path=path, body=body, crumb=crumb, og_image=p.banner)
    emit(pub, base, None)
    for tag, key in keys.items():
        mine = [a for a in pub if tag in a.tags]
        if mine:
            emit(mine, f"{base}tag/{key}/", tag)
    return out


# ---------- 各話 ----------
def episode_label(a: Article) -> str:
    """フィードとSNS用の話数の表示（各話ページの見出しと同じ数え方）。無ければ空。"""
    s = _season(a)
    if s:
        return f"第{s}弾 第{a.episode}話" if a.episode else f"第{s}弾"
    return f"第{a.episode}回" if a.episode else ""


def _kicker(a: Article, p: Program) -> str:
    name = f'<a href="/series/{e(p.slug)}/">{e(p.name)}</a>'
    s = _season(a)
    parts = [name]
    if s:
        t = a.meta.get("season_title")
        parts.append(f"第{s}弾（{e(t)}）" if t else f"第{s}弾")
        if a.episode:
            parts.append(f"第{a.episode}話")
    elif a.episode:
        parts.append(f"第{a.episode}回")
    return f'<p class="ser-kicker">{" ＞ ".join(parts)}</p>'


def _env_box(a: Article) -> str:
    env, checked = a.meta.get("env"), a.meta.get("checked")
    if not env and not checked:
        return ""
    rows = ""
    if env:
        rows += f"<dt>環境</dt><dd>{e(env)}</dd>"
    if checked:
        rows += f"<dt>確認した日</dt><dd>{e(checked)}</dd>"
    return f'<dl class="note-env" aria-label="確認した環境と日付">{rows}</dl>'


def _detail(a: Article, p: Program, same: list[Article], root: Path) -> str:
    i = same.index(a)
    prev = same[i - 1] if i > 0 else None
    nxt = same[i + 1] if i + 1 < len(same) else None
    text = render_body(a, root)
    prog_href = f"/series/{p.slug}/"
    nav = ""
    if prev:
        nav += f'<a class="colnav-prev" href="{e(home_href(prev))}"><small>&larr; 前の話</small>{e(prev.title)}</a>'
    nav += f'<a class="colnav-list" href="{prog_href}"><small>&uarr;</small>{e(p.name)}の一覧</a>'
    if nxt:
        nav += f'<a class="colnav-next" href="{e(home_href(nxt))}"><small>次の話 &rarr;</small>{e(nxt.title)}</a>'
    nav_html = f'<nav class="colnav" aria-label="前後の話">{nav}</nav>'
    date = f'<time datetime="{a.date.isoformat()}">{_ymd_ja(a.date)}</time>'
    head = f'<header class="col-head">{_kicker(a, p)}<h1>{e(a.title)}</h1></header>'
    others = [x for x in reversed(same) if x is not a]   # same は古い順。新しい順の他の話
    foot = article_footer(a) + others_block("同じ連載のほかの話", others) + site_blurb()
    if a.kind == "script":
        hero = (f'<figure class="ep-hero"><img src="{e(a.image)}" alt="{e(a.title)}" width="1280" height="720"></figure>'
                if a.image else "")
        body = (f'<article class="series-single">{head}{hero}<div class="prose sc-body">{text}</div>'
                f'<p class="ser-date">{date}</p>{nav_html}{foot}</article>')
    elif a.kind == "report":
        body = (f'<article class="series-wide">{head}<p class="ser-date">{date}</p>'
                f'<div class="prose rp-body">{text}</div>{nav_html}{foot}</article>')
    else:  # column / note: コラムと同じ本文＋画像の並び
        if a.image:
            fig = f'<div class="col-image"><img src="{e(a.image)}" alt="{e(a.title)}" width="780" height="1040"></div>'
            cls = "col-wrap"
        else:
            fig, cls = "", "col-wrap no-image"
        env = _env_box(a) if a.kind == "note" else ""
        body = (f'<article class="col-article">{head}<p class="ser-date">{date}</p>'
                f'<div class="{cls}"><div class="col-body prose">{text}{env}</div>{fig}</div>{nav_html}{foot}</article>')
    return page(title=f"{a.title}｜連載", desc=a.summary or _plain(a.body), path=home_href(a), body=body,
                crumb=breadcrumb(("連載", "/series/"), (p.name, prog_href), (a.title, None)),
                og_image=a.image or p.banner, og_type="article", head_extra=article_jsonld(a, p.banner))


def build(root: Path = ROOT) -> dict[str, str]:
    root = Path(root)
    today = today_jst()
    progs = load_programs()
    pub = publish_date_jst()
    arts = [a for a in load_articles(root, pub) if a.section == "series"]
    ups = load_upcoming(root, pub)
    _check(arts, ups, progs)
    by_prog = {p.slug: [a for a in arts if a.program == p.slug] for p in progs}   # 新しい順
    out = {"/series/": _index(progs, by_prog)}
    for p in progs:
        mine = by_prog[p.slug]
        out.update(_program_pages(p, mine, [u for u in ups if u.program == p.slug and p.slug == "machikado-no-mise"], today, _others(p, progs, by_prog)))
        same = sorted(mine, key=_order_key)
        for a in mine:
            out[home_href(a)] = _detail(a, p, same, root)
    return out
