"""記事本文(Markdownの小さな部分集合)をHTML断片へ変換する。標準ライブラリのみ。

全ての文字は html.escape してから装飾を掛ける。外部スクリプト・追跡は入れない。
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from content import Article, resolve_in_root

ROOT = Path(__file__).resolve().parent.parent
KINDS = {"column", "note", "cut", "script", "report"}

_LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)]*)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_YT = re.compile(
    r"^https?://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/)|youtu\.be/)([A-Za-z0-9_-]{6,})")
_PLACE_KEYS = ("場所", "時間", "休み", "撮影")


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _check_url(url: str) -> None:
    """http(s):// またはサイト内の / パスだけを許す。空白・制御文字・バックスラッシュは拒否。"""
    u = html.unescape(url)
    if re.search(r"[\x00-\x20\x7f\\]", u):
        raise ValueError(f"許可されないURLです(空白・制御文字・バックスラッシュ): {u!r}")
    if u.startswith(("http://", "https://")) or (u.startswith("/") and not u.startswith("//")):
        return
    raise ValueError(f"許可されないURLです: {u}")


_CODE = re.compile(r"`([^`\n]+)`")
_OLI = re.compile(r"^(\d{1,2})\.\s+(.*)$")


def _bold(escaped: str) -> str:
    return _BOLD.sub(r"<strong>\1</strong>", _CODE.sub(r"<code>\1</code>", escaped))


_COLLECT: list[str] | None = None   # render_body が通った画像URLの記録（article_images 用）


def _img(root: Path, path_esc: str, alt_esc: str, extra: str = "") -> str:
    path = html.unescape(path_esc)
    resolve_in_root(root, path)
    if _COLLECT is not None:
        _COLLECT.append(path)
    return f'<img src="{path_esc}" alt="{alt_esc}" loading="lazy"{extra}>'


def _inline(text: str, root: Path) -> str:
    escaped = _esc(text)
    out, pos = [], 0
    for m in _LINK.finditer(escaped):
        out.append(_bold(escaped[pos:m.start()]))
        bang, label, url = m.groups()
        if bang:
            out.append(_img(root, url, label))
        else:
            _check_url(url)
            u = html.unescape(url)
            rel = ' rel="noopener"' if u.startswith(("http://", "https://")) else ""
            out.append(f'<a href="{url}"{rel}>{_bold(label)}</a>')
        pos = m.end()
    out.append(_bold(escaped[pos:]))
    return "".join(out)


def _split_pipe(s: str) -> tuple[str, str]:
    path, _, cap = s.partition("|")
    return path.strip(), cap.strip()


def _kv(t: str) -> tuple[str, str]:
    m = re.match(r"^\s*([^:：]+?)\s*[:：]\s*(.*)$", t)
    return (m.group(1), m.group(2)) if m else (t.strip(), "")


def _where(n: int, msg: str) -> ValueError:
    return ValueError(f"本文の{n}行目: {msg}")


def _render_common(lines: list[tuple[int, str]], root: Path) -> list[str]:
    """空行区切りの段落と見出し。"""
    out: list[str] = []
    para: list[str] = []
    items: list[str] = []   # 箇条書き（- ）/ 番号つき（1. ）の項目
    ordered = False
    quote: list[str] = []   # 引用（> ）
    blanks = 0   # 直前までの連続した空行の数（2行以上なら、増えた分だけ余白を足す＝文体としての間）

    def flush_blocks():
        if items:
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(t, root)}</li>" for t in items) + f"</{tag}>")
            items.clear()
        if quote:
            out.append("<blockquote><p>" + "<br>".join(_inline(t, root) for t in quote) + "</p></blockquote>")
            quote.clear()

    def flush():
        flush_blocks()
        if para:
            # 全体が（…）で囲まれた段落は注記として、少し小さく控えめに出す
            note = para[0].startswith("（") and para[-1].endswith("）")
            out.append(('<p class="note">' if note else "<p>") + "<br>".join(_inline(l, root) for l in para) + "</p>")
            para.clear()

    def gap():
        # 先頭・末尾の空行は無視。段落の間の空行は1行ぶんが標準の間隔で、2行目からは1行ごとに余白を足す
        if out and blanks > 1:
            out.extend('<div class="gap" aria-hidden="true"></div>' for _ in range(blanks - 1))

    for _, line in lines:
        if not line.strip():
            flush()
            blanks += 1
            continue
        gap()
        blanks = 0
        s = line.strip()
        mo = _OLI.match(s)
        if line.startswith("## "):
            flush()
            out.append(f"<h2>{_inline(line[3:].strip(), root)}</h2>")
        elif line.startswith("### "):
            flush()
            out.append(f"<h3>{_inline(line[4:].strip(), root)}</h3>")
        elif s.startswith("- ") or mo:
            want_ol = bool(mo)
            if para or quote or (items and ordered != want_ol):
                flush()
            ordered = want_ol
            items.append(mo.group(2) if mo else s[2:].strip())
        elif s.startswith("> ") or s == ">":
            if para or items:
                flush()
            quote.append(s[1:].strip())
        else:
            flush_blocks()
            para.append(s)
    flush()
    return out


_PUNCT = "。、！？!?,.，．"
_NAME = rf"[^\s「」（）：:_*#■{_PUNCT}]{{1,12}}(?:（[^（）]{{1,10}}）)?"
_QUOTED = re.compile(rf"^({_NAME})(「.*」)$")
_COLON = re.compile(rf"^({_NAME})[：:](.*)$")


def _render_script(lines: list[tuple[int, str]], root: Path) -> list[str]:
    for n, raw in lines:
        if raw.strip().startswith(":::"):
            raise _where(n, "このkindではブロック記法は使えません")
    # 「名前：台詞」形式は、同じ名前が2回以上出る話者だけ台詞とみなす（「注意：…」等の誤判定を避ける）
    seen: dict[str, int] = {}
    for _, raw in lines:
        m = _COLON.match(raw.strip())
        if m:
            seen[m.group(1)] = seen.get(m.group(1), 0) + 1
    out = []
    for n, raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            out.append(f"<h2>{_inline(line[3:].strip(), root)}</h2>")
        elif line.startswith("■") or (line.startswith("**") and line.endswith("**") and len(line) > 4
                                      and line[2:3] in "○■"):
            txt = line[2:-2] if line.startswith("**") else line
            out.append(f'<p class="sc-slug">{_inline(txt, root)}</p>')
        elif line.startswith("（") or (len(line) > 2 and line.startswith("_") and line.endswith("_")):
            txt = line[1:-1] if line.startswith("_") else line
            out.append(f'<p class="sc-dir">{_inline(txt, root)}</p>')
        else:
            who = say = None
            m = _QUOTED.match(line)
            if m:
                who, say = m.groups()
            else:
                m = _COLON.match(line)
                if m and seen.get(m.group(1), 0) >= 2:
                    who, say = m.group(1), "「" + m.group(2).strip() + "」"
            if who is not None:
                out.append(f'<p class="sc-line"><span class="sc-who">{_esc(who)}</span>'
                           f'<span class="sc-say">{_inline(say, root)}</span></p>')
            else:
                out.append(f"<p>{_inline(line, root)}</p>")
    return out


def _fig(root: Path, cls: str, spec: str, n: int, zoom: bool = False) -> str:
    path, cap = _split_pipe(spec)
    if not path:
        raise _where(n, "画像のパスがありません")
    img = _img(root, _esc(path), _esc(cap), " data-zoom" if zoom else "")
    fc = f"<figcaption>{_inline(cap, root)}</figcaption>" if cap else ""
    return f'<figure class="{cls}">{img}{fc}</figure>'


def _video(arg: str, n: int) -> str:
    url = arg
    try:
        _check_url(url)
    except ValueError as e:
        raise _where(n, str(e)) from None
    if re.match(r"^https?://(?:www\.|m\.)?(?:youtube\.com|youtu\.be)/", url):
        m = _YT.match(url)
        if not m:
            raise _where(n, f"YouTubeの動画IDが読めません: {url}")
        return ('<div class="video"><iframe loading="lazy" '
                f'src="https://www.youtube-nocookie.com/embed/{m.group(1)}" title="動画" '
                'allow="encrypted-media; picture-in-picture" allowfullscreen></iframe></div>')
    return f'<div class="video"><video controls preload="none" src="{_esc(url)}"></video></div>'


def _render_report(lines: list[tuple[int, str]], root: Path) -> list[str]:
    out: list[str] = []
    buf: list[tuple[int, str]] = []
    i = 0

    def flush():
        out.extend(_render_common(buf, root))
        buf.clear()

    def block_lines(start: int) -> tuple[list[tuple[int, str]], int]:
        j = start
        got = []
        while j < len(lines) and lines[j][1].strip():
            got.append(lines[j])
            j += 1
        return got, j

    while i < len(lines):
        n, line = lines[i]
        s = line.strip()
        if not s.startswith(":::"):
            buf.append((n, line))
            i += 1
            continue
        flush()
        name, _, arg = s[3:].partition(" ")
        arg = arg.strip()
        i += 1
        if name in ("photo-wide", "photo-tall"):
            out.append(_fig(root, name, arg, n))
        elif name == "photo":   # 1枚だけ、高さを抑えて中央に置く（縦横どちらでも。拡大なし）
            out.append(_fig(root, "photo", arg, n))
        elif name == "pair":    # 本文中の2枚横並び（拡大なし）
            items, i = block_lines(i)
            if not items:
                raise _where(n, "pair に画像がありません")
            figs = "".join(_fig(root, "gallery-item", t, k) for k, t in items)
            out.append(f'<div class="gallery pair">{figs}</div>')
        elif name == "video":
            out.append(_video(arg, n))
        elif name in ("gallery", "screens", "screens3"):   # screens = アプリ画面など縦長の画像を小さく並べる（2列）、screens3 = 3枚を横並び
            items, i = block_lines(i)
            if not items:
                raise _where(n, f"{name} に画像がありません")
            figs = "".join(_fig(root, "gallery-item", t, k, zoom=True) for k, t in items)
            cls = {"screens": "gallery screens", "screens3": "gallery screens screens3"}.get(name, "gallery")
            out.append(f'<div class="{cls}">{figs}</div>')
        elif name == "place":
            items, i = block_lines(i)
            if not items:
                raise _where(n, "place に項目がありません")
            rows = []
            for k, t in items:
                key, val = _kv(t)
                if key not in _PLACE_KEYS or not val.strip():
                    raise _where(k, f"place の項目が読めません: {t.strip()}")
                rows.append(f"<dt>{_esc(key)}</dt><dd>{_inline(val.strip(), root)}</dd>")
            out.append('<dl class="place">' + "".join(rows) + "</dl>")
        else:
            raise _where(n, f"未知のブロックです: :::{name}")
    flush()
    return out


def render_body(article: Article, root: Path | None = None) -> str:
    root = Path(root) if root is not None else ROOT
    if article.kind not in KINDS:
        raise ValueError(f"未知の kind です: {article.kind!r}")
    lines = list(enumerate(article.body.splitlines(), 1))
    if article.kind == "script":
        parts = _render_script(lines, root)
    elif article.kind == "report":
        parts = _render_report(lines, root)
    else:
        for n, l in lines:
            if l.strip().startswith(":::"):
                raise _where(n, "このkindではブロック記法は使えません")
        parts = _render_common(lines, root)
    return "\n".join(parts)


def article_images(article: Article, root: Path | None = None) -> list[str]:
    """記事が使う画像URL（frontmatter の image ＋ 本文のレンダラが検証して通した画像）だけを返す。本文の文字列は拾わない。"""
    global _COLLECT
    _COLLECT = []
    try:
        render_body(article, root)
        found = list(_COLLECT)
    finally:
        _COLLECT = None
    return ([article.image] if article.image else []) + ([article.thumb] if article.thumb else []) + found


def published_images(root: Path, today=None) -> set[str]:
    from content import load_articles
    out: set[str] = set()
    for a in load_articles(root, today):
        out.update(article_images(a, root))
    return out


def unreferenced(tracked: list[str], used: set[str]) -> list[str]:
    """公開側で追跡されている記事画像(assets/img/{column,cut,series}/)のうち、公開済み記事が参照しないもの。"""
    return [p for p in tracked
            if p.startswith(("assets/img/column/", "assets/img/cut/", "assets/img/series/")) and "/" + p not in used]
