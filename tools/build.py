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
import time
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
SKIP_DIRS = {".build_tmp", ".build_old", ".git", ".superpowers", "tools", "assets", "tests", "content", "node_modules"}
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


def validate_future(root: Path = ROOT, today=None, apps=None):
    """未来日（date > today）の記事も、frontmatter・画像の存在・本文の書式を検証だけする（何も出力しない）。
    日付が来て初めてビルドが落ちるのを防ぐ。問題があれば ValueError。"""
    from content import _load_one, check_article, check_duplicates, content_root, publish_date_jst
    from render import render_body
    today = today or publish_date_jst()
    content_dir = content_root(root) / "content"
    if apps is None:
        apps = {x["slug"] for x in json.loads((TOOLS / "data" / "apps.json").read_text(encoding="utf-8"))}
    stickers = {x["slug"] for x in json.loads((TOOLS / "data" / "stickers.json").read_text(encoding="utf-8"))}
    errors, arts = [], []
    for p in sorted(content_dir.rglob("*.md")):
        try:
            a = _load_one(p, root, content_dir)
            arts.append(a)
            check_article(a, apps, stickers)
            if a.date > today:
                render_body(a, root)
        except ValueError as e:
            errors.append(f"{p.relative_to(root).as_posix()}: {e}")
    try:
        check_duplicates(arts)
    except ValueError as e:
        errors.append(str(e))
    if errors:
        raise ValueError("記事の検証に失敗:\n" + "\n".join(errors))


STAGE = ".build_tmp"   # 出力を一旦ここへ全部書いてから入れ替える（.gitignore 対象）
OLD = ".build_old"


def stage_pages(pages, stage: Path):
    """pages を stage の下に書き出す（公開ルートはまだ触らない）。stage 内のパスを返す。"""
    written = []
    for url_path, html in pages.items():
        out = stage / (url_path.lstrip("/") + ("index.html" if url_path.endswith("/") else ""))
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8", newline="\n")
        written.append(out)
    return written


def _clean(path: Path):
    """残っていたステージ用フォルダを消す。消せなければ原因を明示して止める（黙って進めない）。"""
    try:
        shutil.rmtree(path)
    except FileNotFoundError:
        pass
    except OSError as e:
        raise RuntimeError(f"前回の作業フォルダ {path.name} を消せません（開いているファイルを閉じてから消してください）: {e}") from e


def pickup_variant(src: Path, dst: Path, width: int = 720) -> None:
    """ピックアップ画像の幅720px版を作る（スマホで半分の重さにするため。srcset の候補）。失敗したら例外（候補だけ404になるのを防ぐ）。"""
    from PIL import Image
    with Image.open(src) as im:
        h = round(im.height * width / im.width)
        out = im.convert("RGB").resize((width, h), Image.LANCZOS)
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst, "WEBP", quality=80, method=6)


def jpeg_variant(src: Path, dst: Path) -> None:
    """今日の1カットの画像のJPEG版を作る（ThreadsはWebPを受け付けないため）。失敗したら例外。"""
    from PIL import Image
    with Image.open(src) as im:
        out = im.convert("RGB")
    out.save(dst, "JPEG", quality=88, optimize=True)


def font_source(name: str) -> Path:
    """フォント原本のパス。無ければ取得する。"""
    src_name, url = FONTS[name][:2]
    src = FONT_SRC / src_name
    if not src.exists():
        FONT_SRC.mkdir(parents=True, exist_ok=True)
        print(f"download {src_name}")
        # 配信元の一時的な混雑（503など）で毎朝のビルドが落ちないよう、間をあけて最大4回試す
        for attempt in range(4):
            try:
                urllib.request.urlretrieve(url, src)
                break
            except OSError as e:
                src.unlink(missing_ok=True)
                if attempt == 3:
                    raise
                wait = 5 * (attempt + 1)
                print(f"  取得に失敗（{e}）。{wait}秒後に再試行 {attempt + 2}/4")
                time.sleep(wait)
    return src


def instagram_variant(src: Path | None, dst: Path, title: str = "", label: str = "") -> None:
    """Instagram用の縦長（4:5）のJPEG。絵は切らずに中央へ置き、上の余白に label、下の余白に title を書く。"""
    from PIL import Image, ImageDraw, ImageFont
    width, height, bg, ink, accent = 1080, 1350, "#f5f6f1", "#1c2422", "#0e7c74"
    canvas = Image.new("RGB", (width, height), bg)
    if src:
        with Image.open(src) as im:
            art = im.convert("RGB")
        scale = min(width / art.width, (height - 2 * 120) / art.height)  # 縦長の絵は、下のブランド名を避けて全体を収める
        art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
        art_height = art.height
        canvas.paste(art, ((width - art.width) // 2, (height - art_height) // 2))
    else:   # 画像のない記事は、中央に題名を置く
        art_height = 0
    top = (height - art_height) // 2
    draw = ImageDraw.Draw(canvas)

    def font(size):
        f = ImageFont.truetype(str(font_source("NotoSansJP")), size)
        f.set_variation_by_name("Bold")
        return f

    def center(text, y, f, color):
        draw.text((width / 2, y), text, font=f, fill=color, anchor="mm")

    if label:
        center(label, top / 2 if src else 300, font(56), accent)
    if title:
        f = font(60)
        if draw.textlength(title, font=f) > 2 * (width - 120):   # 3行以上になる長い題名は小さくする
            f = font(50)
        count = int(draw.textlength(title, font=f) // (width - 120)) + 1
        size = -(-len(title) // count)   # 行の長さをそろえる（最後の行だけが短くならないように）
        lines = [title[i:i + size] for i in range(0, len(title), size)]
        middle = top + art_height + (height - top - art_height) / 2 - 50 if src else height / 2
        for i, line in enumerate(lines):
            center(line, middle + (i - (len(lines) - 1) / 2) * 84, f, ink)
    center("LUBITA WORKS", height - 60, font(34), accent)
    dst.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dst, "JPEG", quality=90, optimize=True)


def series_sns_images(croot: Path, stage: Path, articles):
    """連載の新着をSNSに出すための画像。share/＝X・Threads用、ig/＝Instagram用。名前は <企画>-<記事>。"""
    from pages_series import episode_label
    from site_parts import load_programs
    names = {p.slug: p.name for p in load_programs()}
    out = []
    for a in articles:
        if a.section != "series":
            continue
        sid = f"{a.program}-{a.slug}"
        share, tall = stage / "assets/img/share" / f"{sid}.jpg", stage / "assets/img/ig" / f"{sid}.jpg"
        art = a.image or a.thumb   # 画像のない備忘録は、ジャンルごとの画像を使う
        src = next((base / art.lstrip("/") for base in (croot, ROOT) if art and (base / art.lstrip("/")).is_file()), None)
        label = f"{names.get(a.program, '連載')}　{episode_label(a)}".strip()
        try:
            instagram_variant(src, tall, title=a.title, label=label)
            if src:
                share.parent.mkdir(parents=True, exist_ok=True)
                jpeg_variant(src, share)
            else:
                share.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tall, share)
        except OSError as e:   # SNS用の画像が作れなくても、サイトの公開は止めない
            print(f"警告: SNS用の画像を作れません: {sid} {e}", file=sys.stderr)
            continue
        out += [tall, share]
    return out


def stage_assets(root: Path, stage: Path, today=None):
    """公開済み（date <= today）の記事が使う画像だけを、原稿リポジトリから stage/assets/img/... へコピーする。
    対象はレンダラ・frontmatter が検証して通した画像URLだけ（本文の文字列は拾わない）。
    コピーしてよいのは /assets/img/(column|cut|series)/ 配下だけ。css・fonts・og.png などの既存アセットを
    原稿リポジトリから上書きしようとしたらエラー（公開側にあるものを参照するだけなら可）。未来日の記事の画像はコピーしない。
    原稿ルート＝本リポジトリのときは何もしない。失敗は ValueError（stage までなので既存の出力は残る）。"""
    from content import COPYABLE_IMAGE_RE, content_root, load_articles
    from render import article_images
    croot = content_root(root)
    if croot.resolve() == root.resolve():
        return []
    img_base = (stage / "assets" / "img").resolve()
    copied = []
    for a in load_articles(root, today):
        for rel in sorted(set(article_images(a, root))):
            src = croot / rel.lstrip("/")
            if not COPYABLE_IMAGE_RE.fullmatch(rel):
                if src.is_file():
                    raise ValueError(f"{a.slug}: 原稿リポジトリから公開側へコピーできない場所の画像です（/assets/img/column|cut|series/ 配下のみ）: {rel}")
                continue   # 公開側にある共通の素材を参照するだけ（resolve 済み）
            if not src.is_file():
                if (root / rel.lstrip("/")).is_file():
                    continue
                raise ValueError(f"{a.slug}: 画像が見つかりません: {rel}")
            dst = (stage / rel.lstrip("/")).resolve()
            if not dst.is_relative_to(img_base):
                raise ValueError(f"{a.slug}: コピー先が想定の場所の外です: {rel}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            copied.append(dst)
            if rel.startswith("/assets/img/cut/") and rel.endswith(".webp"):
                jpg = dst.with_suffix(".jpg")
                jpeg_variant(src, jpg)
                copied.append(jpg)
                if a.section == "cut":
                    tall = stage / "assets" / "img" / "ig" / f"{Path(rel).stem}.jpg"
                    instagram_variant(src, tall, title=a.title, label="今日の1カット")
                    copied.append(tall)
    copied += series_sns_images(croot, stage, load_articles(root, today))
    # ピックアップのスライドが使う画像（原稿リポジトリ側にあるもの）。出すスライド（from が今日まで）の分だけ
    from site_parts import load_pickup
    for s in load_pickup(root=root, today=today)["slides"]:
        rel = s["image"]
        src = croot / rel.lstrip("/")
        own = root / rel.lstrip("/")
        if rel.endswith(".webp") and (own.is_file() or src.is_file()):   # srcset の720px版（ページ側が必ず参照する）
            v = stage / (rel[:-5] + "-720.webp").lstrip("/")
            pickup_variant(own if own.is_file() else src, v)
            copied.append(v)
        if own.is_file() or not src.is_file():
            continue
        if not COPYABLE_IMAGE_RE.fullmatch(rel):
            raise ValueError(f"ピックアップ: 原稿リポジトリから公開側へコピーできない場所の画像です: {rel}")
        dst = (stage / rel.lstrip("/")).resolve()
        if not dst.is_relative_to(img_base):
            raise ValueError(f"ピックアップ: コピー先が想定の場所の外です: {rel}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(dst)
    return copied


def require_published(root: Path, today=None):
    """LUBITA_REQUIRE_CONTENT=1 のとき、公開済み記事が0件ならエラー（原稿リポジトリの取得失敗・空チェックアウトで
    記事ページを空にして公開してしまうのを防ぐ）。開設前の空状態は、この変数を付けない通常実行で維持する。"""
    if os.environ.get("LUBITA_REQUIRE_CONTENT") != "1":
        return
    from content import load_articles
    if not load_articles(root, today):
        raise ValueError("LUBITA_REQUIRE_CONTENT=1 ですが、公開済みの記事が0件です（原稿リポジトリが読めていない可能性があります）")


def swap_in(stage: Path, root: Path):
    """stage の中身を公開ルートへ入れ替える。GENERATED_DIRS は1つずつ丸ごと入れ替え（無くなったものは消える）、
    それ以外（index.html・404.html・privacy/・sitemap.xml 等）は1ファイルずつ入れ替える。
    置き換わる旧物は先に .build_old へ退避し、途中で失敗したら退避したものを元に戻し、入れたものを取り除いて例外を再送出する
    （.build_old は入れ替えが全部成功したか、巻き戻しが済んだ後に消す。OS が途中で止まった場合までの保証はしない）。"""
    old = root / OLD
    _clean(old)
    (old / "_files").mkdir(parents=True)
    undo = []   # (種類, 公開側パス, 退避先 or None)。成功した操作だけ積む
    try:
        for d in GENERATED_DIRS:
            cur, new = root / d, stage / d
            moved = None
            if cur.exists():
                moved = old / d
                os.replace(cur, moved)
                undo.append(("moved", cur, moved))
            if new.exists():
                os.replace(new, cur)
                undo.append(("placed_dir", cur, None))
        for f in sorted(p for p in stage.rglob("*") if p.is_file()):
            rel = f.relative_to(stage)
            if rel.parts[0] in GENERATED_DIRS:
                continue
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if dst.exists():
                bak = old / "_files" / rel
                bak.parent.mkdir(parents=True, exist_ok=True)
                os.replace(dst, bak)
                undo.append(("moved", dst, bak))
            os.replace(f, dst)
            undo.append(("placed_file", dst, None))
    except BaseException as cause:
        failed = []
        for kind, path, bak in reversed(undo):   # 1つ失敗しても残りは戻し続ける
            try:
                if kind == "placed_dir":
                    shutil.rmtree(path)
                elif kind == "placed_file":
                    path.unlink(missing_ok=True)
                else:
                    os.replace(bak, path)
            except OSError as e:
                failed.append(f"{kind}: {path} ({e})")
        if failed:
            raise RuntimeError(
                f"入れ替えの巻き戻しに失敗しました。公開側が不整合です。退避した旧物は {old} に残っています。"
                f"失敗した操作: {'; '.join(failed)}") from cause
        shutil.rmtree(old, ignore_errors=True)   # 戻し終えた後の空の退避フォルダ
        raise
    try:
        _clean(old)
    except RuntimeError as e:   # 公開の入れ替えは完了済み。後片付けの失敗では落とさない
        print(f"警告: 入れ替えは完了しましたが、退避フォルダを消せませんでした（次回ビルド前に手で消してください）: {e}", file=sys.stderr)


def write_seo(written, root: Path = ROOT, base: Path | None = None):
    """sitemap.xml と robots.txt を base（既定は root）に書く。404 は載せない。privacy は既存ページなので、あるものだけ載せる。"""
    from lib import SITE
    base = base or root
    urls = ["/" if p == base / "index.html" else "/" + p.parent.relative_to(base).as_posix() + "/"
            for p in written if p.name == "index.html" and p.relative_to(base).parts[0] not in ("x", "go", "about")]  # /x/・/go/ は計測用の転送ページ、/about/ は /company/ への転送ページ
    for b in {root, base}:
        urls += ["/privacy/" + d.name + "/" for d in sorted((b / "privacy").glob("*/")) if (d / "index.html").exists()]
    nl = chr(10)
    rows = "".join(f"  <url><loc>{SITE}{u}</loc></url>{nl}" for u in sorted(set(urls)))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>' + nl
           + '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + nl + rows + "</urlset>" + nl)
    (base / "sitemap.xml").write_text(xml, encoding="utf-8", newline=nl)
    robots = f"User-agent: *{nl}Allow: /{nl}" + "".join(f"Disallow: /{d}/{nl}" for d in ("content", "tools", "tests", "docs")) + f"{nl}Sitemap: {SITE}/sitemap.xml{nl}"
    (base / "robots.txt").write_text(robots, encoding="utf-8", newline=nl)


def build_site(root: Path = ROOT, generate=generate_pages, validate=validate_future, today=None):
    """検証・生成・sitemap を全部 stage に書いて成功してから、公開ルートへ入れ替える。
    途中で失敗したら例外のまま（既存の出力は残る）。"""
    validate(root)
    require_published(root, today)
    pages = generate()
    stage = root / STAGE
    _clean(stage)
    stage.mkdir()
    try:
        written = stage_pages(pages, stage)
        stage_assets(root, stage, today)
        write_seo(written, root, base=stage)
        swap_in(stage, root)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return [root / p.relative_to(stage) for p in written]


def _published_md(root: Path):
    """content/ の md のうち、公開済み（date <= today）のものだけ。未来日の記事の文字はフォントに入れない。"""
    from content import content_root, parse_frontmatter, publish_date_jst
    import datetime
    today = publish_date_jst()
    out = []
    for p in sorted((content_root(root) / "content").rglob("*.md")):
        try:
            meta, _ = parse_frontmatter(p.read_text(encoding="utf-8"))
            if datetime.date.fromisoformat(meta["date"]) > today:
                continue
        except (ValueError, KeyError):
            pass  # 読めないものは入れる側に倒す（記事の検証は validate_future が別に落とす）
        out.append(p)
    return out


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
    sources += _published_md(root)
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
        src = font_source(name)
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
