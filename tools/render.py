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

_LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]*)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_YT = re.compile(
    r"^https?://(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^#]*&)?v=|embed/)|youtu\.be/)([A-Za-z0-9_-]{6,})")
_PLACE_KEYS = ("場所", "時間", "休み", "撮影")


def _esc(s: str) -> str:
    return html.escape(s, quote=True)


def _check_url(url: str) -> None:
    """http(s):// またはサイト内の / パスだけを許す。"""
    u = html.unescape(url).strip()
    if u.startswith(("http://", "https://")) or (u.startswith("/") and not u.startswith("//")):
        return
    raise ValueError(f"許可されないURLです: {u}")


def _bold(escaped: str) -> str:
    return _BOLD.sub(r"<strong>\1</strong>", escaped)


def _img(root: Path, path_esc: str, alt_esc: str, extra: str = "") -> str:
    path = html.unescape(path_esc)
    resolve_in_root(root, path)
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

    def flush():
        if para:
            out.append("<p>" + "<br>".join(_inline(l, root) for l in para) + "</p>")
            para.clear()

    for _, line in lines:
        if not line.strip():
            flush()
        elif line.startswith("## "):
            flush()
            out.append(f"<h2>{_inline(line[3:].strip(), root)}</h2>")
        else:
            para.append(line.strip())
    flush()
    return out


_DIALOGUE = re.compile(r"^([^\s「」（）：:_*#■]{1,20})(「.*」|[：:].*)$")


def _render_script(lines: list[tuple[int, str]], root: Path) -> list[str]:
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
            m = _DIALOGUE.match(line)
            if m:
                who, say = m.groups()
                if not say.startswith("「"):
                    say = "「" + say[1:].strip() + "」"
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
    url = arg.strip()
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
        elif name == "video":
            out.append(_video(arg, n))
        elif name == "gallery":
            items, i = block_lines(i)
            if not items:
                raise _where(n, "gallery に画像がありません")
            figs = "".join(_fig(root, "gallery-item", t, k, zoom=True) for k, t in items)
            out.append(f'<div class="gallery">{figs}</div>')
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
