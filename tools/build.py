"""静的サイトのビルド。使い方: python tools/build.py

1. pages_*.py が返すページを、リポジトリ直下（公開ルート）へ書き出す
2. 書き出したHTML・CSS・データに出てくる文字だけで、フォントをサブセット化して assets/fonts/*.woff2 に出力する
標準ライブラリ＋fonttools＋brotli（フォントのサブセット化のみ）。
"""
import importlib
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))

# フォント原本（OFL。リポジトリには入れず、無ければ取得する）
FONT_SRC = Path(os.environ.get("LUBITA_FONT_SRC", r"C:\dev\fonts_src"))
GF = "https://raw.githubusercontent.com/google/fonts/main/ofl"
FONTS = {  # 出力名: (原本ファイル, 取得URL[, 使う文字を限る場合の文字])
    # ロゴ専用: ASCIIだけ（ロゴの英字しか使わない）
    "ArchivoBlack": ("ArchivoBlack-Regular.ttf", f"{GF}/archivoblack/ArchivoBlack-Regular.ttf", "".join(chr(c) for c in range(0x20, 0x7F))),
    # 本文: 可変フォント（wght軸を残す）。日本語はNoto Sans JP、英数字はNoto Sans
    "NotoSansJP": ("NotoSansJP[wght].ttf", f"{GF}/notosansjp/NotoSansJP%5Bwght%5D.ttf"),
    "NotoSans": ("NotoSans[wdth,wght].ttf", f"{GF}/notosans/NotoSans%5Bwdth%2Cwght%5D.ttf", "".join(chr(c) for c in range(0x20, 0x7F)) + "–—‘’“”…·•©®™×→←↑↓"),
    # CSSでは読み込まない。make_og_*.py（OGP画像の生成）が使う
    "DotGothic16": ("DotGothic16-Regular.ttf", f"{GF}/dotgothic16/DotGothic16-Regular.ttf"),
}
# 常に含める文字: ASCII・ひらがな・カタカナ・全角記号。新しい文字は build のたびに自動で追加される
BASE_RANGES = [(0x20, 0x7E), (0x3000, 0x303F), (0x3041, 0x3096), (0x30A0, 0x30FF), (0xFF01, 0xFF5E), (0x2190, 0x2193), (0x25A0, 0x25CF), (0x2605, 0x2606)]
# 公開物の走査から外すもの
GENERATED_DIRS = ["go", "apps", "zukan", "stickers", "en", "zh-hant", "ko", "column", "series", "cut", "works", "rubirubita", "company", "news"]  # build が全部作り直すディレクトリ（手で置かない）
SKIP_DIRS = {".git", ".superpowers", "tools", "assets", "tests", "content", "node_modules"}
INTL_DIRS = {"en", "zh-hant", "ko"}  # 日本語以外のページ（pages_intl.py）


def generate_pages():
    """tools/pages_*.py の build() が返す {公開パス: HTML} を、メモリ上で全部集める。ここでは何も書かない。
    公開パスは '/apps/x/' か '/404.html' の形。どれか1つでも失敗したら例外で止まり、既存の出力は触らない。"""
    pages = {}
    for mod_path in sorted(TOOLS.glob("pages_*.py")):
        mod = importlib.import_module(mod_path.stem)
        try:
            built = mod.build()
        except Exception as e:
            raise RuntimeError(f"{mod_path.name} のビルドに失敗: {e}") from e
        pages.update(built)
    return pages


def validate_future(root: Path = ROOT, today=None):
    """未来日（date > today）の記事も、frontmatter・画像の存在・本文の書式を検証だけする（何も出力しない）。
    日付が来て初めてビルドが落ちるのを防ぐ。問題があれば ValueError。"""
    from content import _load_one, today_jst
    from render import render_body
    today = today or today_jst()
    content_dir = root / "content"
    errors = []
    for p in sorted(content_dir.rglob("*.md")):
        try:
            a = _load_one(p, root, content_dir)
            if a.date > today:
                render_body(a, root)
        except ValueError as e:
            errors.append(f"{p.relative_to(root).as_posix()}: {e}")
    if errors:
        raise ValueError("記事の検証に失敗:\n" + "\n".join(errors))


def write_pages(pages, root: Path = ROOT):
    """生成が全部成功した後でだけ呼ぶ。前回の生成物を消してから書き出す（階層が減る・名前が変わったときに古いHTMLを残さない）。"""
    written = []
    for d in GENERATED_DIRS:
        shutil.rmtree(root / d, ignore_errors=True)
    for url_path, html in pages.items():
        out = root / (url_path.lstrip("/") + ("index.html" if url_path.endswith("/") else ""))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8", newline="\n")
        written.append(out)
    return written


def write_seo(written, root: Path = ROOT):
    """sitemap.xml と robots.txt。404 は載せない。privacy は既存ページなので、あるものだけ載せる。"""
    from lib import SITE
    urls = ["/" if p == root / "index.html" else "/" + p.parent.relative_to(root).as_posix() + "/"
            for p in written if p.name == "index.html" and p.relative_to(root).parts[0] not in ("x", "go", "about")]  # /x/・/go/ は計測用の転送ページ、/about/ は /company/ への転送ページ
    urls += ["/privacy/" + d.name + "/" for d in sorted((root / "privacy").glob("*/")) if (d / "index.html").exists()]
    nl = chr(10)
    rows = "".join(f"  <url><loc>{SITE}{u}</loc></url>{nl}" for u in sorted(set(urls)))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>' + nl
           + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + nl + rows + "</urlset>" + nl)
    (root / "sitemap.xml").write_text(xml, encoding="utf-8", newline=nl)
    robots = f"User-agent: *{nl}Allow: /{nl}{nl}Sitemap: {SITE}/sitemap.xml{nl}"
    (root / "robots.txt").write_text(robots, encoding="utf-8", newline=nl)


def build_site(root: Path = ROOT, generate=generate_pages, validate=validate_future):
    """検証と生成を先に全部終えてから、出力を入れ替える。失敗したら例外のまま（既存の出力は残る）。"""
    validate(root)
    pages = generate()
    written = write_pages(pages, root)
    write_seo(written, root)
    return written


def collect_chars(root: Path = ROOT):
    """フォントに入れる文字を集める。ASCII等の基本文字＋公開HTML・CSS・tools/data/*.json・content/**/*.md の全文字。"""
    chars = set()
    for lo, hi in BASE_RANGES:
        chars.update(chr(c) for c in range(lo, hi + 1))
    sources = [root / "assets/css/site.css"]
    for p in root.rglob("*.html"):
        rel = p.relative_to(root).parts
        # 多言語ページ（/en/・/zh-hant/・/ko/）は端末の書体で表示するので、和文フォントの文字集めに入れない
        # （繁体字の漢字まで入ると、日本語ページのフォントが約22KB重くなる）
        if not set(rel[:-1]) & SKIP_DIRS and rel[0] not in INTL_DIRS:
            sources.append(p)
    sources += list((root / "tools" / "data").glob("*.json"))
    sources += list((root / "content").rglob("*.md"))
    for p in sources:
        if p.is_file():
            chars.update(p.read_text(encoding="utf-8"))
    chars.discard("\n")
    return "".join(sorted(chars))


def subset_fonts():
    from fontTools import subset
    text = collect_chars()
    out_dir = ROOT / "assets/fonts"
    out_dir.mkdir(parents=True, exist_ok=True)
    FONT_SRC.mkdir(parents=True, exist_ok=True)
    for name, (src_name, url, *only) in FONTS.items():
        src = FONT_SRC / src_name
        if not src.exists():
            print(f"download {src_name}")
            urllib.request.urlretrieve(url, src)
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["*"]
        opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]  # ライセンス表記を残す
        font = subset.load_font(str(src), opts)
        sub = subset.Subsetter(opts)
        sub.populate(text=only[0] if only else text)
        sub.subset(font)
        dst = out_dir / f"{name}.woff2"
        subset.save_font(font, str(dst), opts)
        print(f"{dst.name}: {dst.stat().st_size / 1024:.0f} KB ({len(text)} chars)")


def main():
    try:
        pages = build_site()
    except Exception as e:
        print(f"ビルド失敗（既存の出力はそのまま）: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"{len(pages)} pages")
    subset_fonts()


if __name__ == "__main__":
    main()
