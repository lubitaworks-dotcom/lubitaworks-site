"""公開用に画像を縮小する（原本は秘書室・実験室のまま。リポジトリには縮小版だけ入れる）。
使い方: python tools/optimize_assets.py（軽い派生ファイルだけなら `python tools/optimize_assets.py variants`）
- アイコン: 実験室 handoff の角丸PNG（透過）-> 192px PNG（表示は最大96px。2倍）
- 画面イメージ: 秘書室の {アプリ名}_AppStore素材 の ios_ss_* -> 幅440px の webp（表示は最大220px。2倍）
"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
import os

# 原本の場所（ローカル専用の素材置き場）。環境変数で指定する
LAB = Path(os.environ.get("LUBITA_LAB_ASSETS", "."))      # 実験室/会社サイト_デザイン検証/handoff/assets
STORE = Path(os.environ.get("LUBITA_STORE_ROOT", "."))    # 秘書室（{アプリ名}_AppStore素材 がある場所）
ICON_SRC = {"gensyu-log": "gensyu_log", "oyatsu-log": "oyatsu_log", "plants-biyori": "plants_biyori",
            "medaka-biyori": "medaka_biyori", "hakko-biyori": "hakko_biyori", "zettai-lock": "zettai_lock"}
STORE_DIR = {"gensyu-log": "減酒ログ", "oyatsu-log": "おやつログ", "plants-biyori": "プランツびより",
             "medaka-biyori": "めだかびより", "hakko-biyori": "発酵びより", "zettai-lock": "絶対ロック"}


def icons():
    out = ROOT / "assets/img/icons"
    out.mkdir(parents=True, exist_ok=True)
    for slug, stem in ICON_SRC.items():
        im = Image.open(LAB / f"{stem}_rounded.png").convert("RGBA").resize((192, 192), Image.LANCZOS)
        im.save(out / f"{slug}.png", optimize=True)
        print("icon", slug, (out / f"{slug}.png").stat().st_size // 1024, "KB")


def shots():
    apps = json.loads((ROOT / "tools/data/apps.json").read_text(encoding="utf-8"))
    for a in apps:
        out = ROOT / "assets/img/apps" / a["slug"]
        out.mkdir(parents=True, exist_ok=True)
        for i, s in enumerate(a["shots"], 1):
            im = Image.open(STORE / f"{STORE_DIR[a['slug']]}_AppStore素材" / s["file"]).convert("RGB")
            im = im.resize((440, round(im.height * 440 / im.width)), Image.LANCZOS)
            dst = out / f"shot{i}.webp"
            im.save(dst, "WEBP", quality=82, method=6)
            print("shot", a["slug"], i, dst.stat().st_size // 1024, "KB")


LOGO = ROOT / "assets/img/logo"


def _rubita_head(size: int) -> Image.Image:
    """立体ルビタの頭とアンテナ（正方形・透過）。小さいアイコン用に、体は入れない。"""
    full = Image.open(LOGO / "rubita-3d-512.png").convert("RGBA")
    w, h = full.size
    head = full.crop((0, 0, w, round(h * 0.67)))
    side = max(head.size)
    sq = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    sq.alpha_composite(head, ((side - head.width) // 2, (side - head.height) // 2))
    return sq.resize((size, size), Image.LANCZOS)


def favicons():
    """立体ルビタの頭から favicon 一式を作る（assets/img/logo/rubita-3d-512.png が元）。"""
    head = _rubita_head(256)
    head.resize((64, 64), Image.LANCZOS).save(ROOT / "assets/img/favicon-64.png", optimize=True)
    head.save(ROOT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    # iOSのホーム画面用: paper地に少し余白を付ける
    tile = Image.new("RGBA", (180, 180), (245, 246, 241, 255))
    tile.alpha_composite(_rubita_head(144), (18, 18))
    tile.convert("RGB").save(ROOT / "assets/img/apple-touch-icon.png", optimize=True)


def og():
    """SNS共有用の予備 1200x630（og.png）。paper地に新しいタイトルロゴ（明るい背景用）と立体ルビタ。"""
    img = Image.new("RGB", (1200, 630), (245, 246, 241))
    logo = Image.open(LOGO / "lubita-lockup-light.png").convert("RGBA")
    logo = logo.resize((880, round(logo.height * 880 / logo.width)), Image.LANCZOS)
    img.paste(logo, ((1200 - logo.width) // 2, 90), logo)
    r = Image.open(LOGO / "rubita-3d-256.png").convert("RGBA")
    r = r.resize((round(r.width * 300 / r.height), 300), Image.LANCZOS)
    img.paste(r, ((1200 - r.width) // 2, 290), r)
    img.save(ROOT / "assets/img/og.png", optimize=True)


# ---- 表示用の軽い派生ファイル（原本は消さない。リポジトリ内の画像から作る。外部の原本は不要） ----
def _webp(im: Image.Image, dst: Path, q: int):
    im.save(dst, "WEBP", quality=q, method=6)


def variants():
    """ページが読み込む軽い版を作る。元のPNG/webpはそのまま残す。
    - icons/<slug>.webp（192px。表示は最大96px）
    - banner/<名前>-480.webp / -720.webp / -960.webp（表示は最大約300px。srcsetで選ばせる）
    - stickers/<slug>-thumb.webp（動くスタンプの1コマ目。一覧用の静止画。動く本体は詳細ページだけで使う）
    - stickers/<slug>-sheet-720.webp（スマホ用の一覧シート）
    - apps/<slug>/shot<N>-320.webp（スクリーンショットの縮小版。表示は高さ260〜360px）
    """
    img = ROOT / "assets/img"
    for f in sorted((img / "icons").glob("*.png")):
        _webp(Image.open(f).convert("RGBA"), f.with_suffix(".webp"), 90)
    for f in sorted((img / "banner").glob("*.png")):
        im = Image.open(f).convert("RGB")
        _webp(im, f.with_name(f.stem + "-960.webp"), 80)
        for w, q in ((720, 78), (480, 78)):
            _webp(im.resize((w, round(im.height * w / im.width)), Image.LANCZOS), f.with_name(f"{f.stem}-{w}.webp"), q)
    for f in sorted((img / "stickers").glob("*-main.webp")):
        im = Image.open(f)
        if getattr(im, "n_frames", 1) > 1:
            im.seek(0)
            _webp(im.convert("RGBA"), f.with_name(f.name.replace("-main.webp", "-thumb.webp")), 85)
    for f in sorted((img / "stickers").glob("*-sheet.webp")):
        im = Image.open(f).convert("RGBA" if Image.open(f).mode == "RGBA" else "RGB")
        _webp(im.resize((720, round(im.height * 720 / im.width)), Image.LANCZOS), f.with_name(f.name.replace("-sheet.webp", "-sheet-720.webp")), 80)
    for f in sorted((img / "apps").glob("*/shot[0-9]*.webp")):
        if f.stem.endswith("-320"):
            continue
        im = Image.open(f).convert("RGB")
        _webp(im.resize((320, round(im.height * 320 / im.width)), Image.LANCZOS), f.with_name(f.stem + "-320.webp"), 78)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["variants"]:   # 外部の原本なしで、リポジトリ内の画像から軽い版だけ作り直す
        variants()
        raise SystemExit
    icons()
    favicons()
    og()
    if (ROOT / "tools/data/apps.json").exists():
        shots()
    variants()
