"""あけおめ特集用のOGP画像（1200x630）を作る。使い方: python tools/make_og_newyear.py [出力先]
特集の期間だけ /stickers/ のOGPに使う（tools/data/seasonal.json の og）。
原本は環境変数 LUBITA_NEWYEAR_ROOT（既定は休憩室の 図鑑/あけおめスタンプ2027）。"""
import io
import os
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("LUBITA_NEWYEAR_ROOT", r"c:\Users\tashi\OneDrive\Desktop\LUBITA WORKS\休憩室\LINEスタンプ試作\図鑑\あけおめスタンプ2027"))
PAPER, INK, TEAL, SHADOW, AMBER, AMBER_BG = (245, 246, 241), (28, 36, 34), (14, 124, 116), (60, 199, 183), (138, 95, 20), (185, 130, 43)

# (素材, カードの左上x, y)。左上から右下へ、少し重ねて並べる
CARDS = [
    ("main_あけおめ.png", 650, 50),          # メイン（宝船・七福神に専用フレーム）
    ("色調整後/03.png", 800, 215),           # 新年一番乗り！
    ("色調整後/15.png", 950, 380),           # 初詣いこう！
]
CARD_SIZE = 200


def font(name, size):
    f = TTFont(ROOT / "assets/fonts" / name)
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return ImageFont.truetype(b, size)


def card(im, x, y, size, d, canvas):
    d.rectangle([x + 10, y + 10, x + size + 10, y + size + 10], fill=SHADOW)
    d.rectangle([x, y, x + size, y + size], fill=PAPER, outline=TEAL, width=4)
    box = size - 8
    k = min(box / im.width, box / im.height)
    w, h = round(im.width * k), round(im.height * k)
    a = im.resize((w, h), Image.LANCZOS)
    canvas.paste(a, (x + 4 + (box - w) // 2, y + 4 + (box - h) // 2), a)


def main():
    c = Image.new("RGB", (1200, 630), PAPER)
    d = ImageDraw.Draw(c)
    for gx in range(0, 1200, 24):
        d.line([gx, 0, gx, 630], fill=(236, 240, 235))
    for gy in range(0, 630, 24):
        d.line([0, gy, 1200, gy], fill=(236, 240, 235))
    d.text((64, 56), "LUBITA WORKS_", font=font("ArchivoBlack.woff2", 34), fill=INK)
    # 「NEW YEAR 2027」の札（アンバー地に濃い文字。サイトのNEWバッジと同じ配色）
    tf = font("DotGothic16.woff2", 30)
    tw = d.textlength("NEW YEAR 2027", font=tf)
    d.rectangle([64, 150, 64 + tw + 28, 150 + 46], fill=AMBER_BG)
    d.text((78, 156), "NEW YEAR 2027", font=tf, fill=INK)
    d.text((64, 222), "あけおめスタンプ", font=font("ZenKakuGothicNew-900.woff2", 78), fill=INK)
    d.text((64, 340), "ひつじ年のLINEスタンプ、", font=font("ZenKakuGothicNew-700.woff2", 34), fill=INK)
    d.text((64, 388), "ぞくぞく発売中", font=font("ZenKakuGothicNew-700.woff2", 34), fill=INK)
    d.text((64, 490), "静止画・動く版", font=font("DotGothic16.woff2", 34), fill=AMBER)
    for (rel, x, y) in CARDS:
        im = Image.open(SRC / rel).convert("RGBA")
        card(im, x, y, CARD_SIZE, d, c)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets/img/og-stickers-newyear.png"
    c.save(out, optimize=True)
    print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
