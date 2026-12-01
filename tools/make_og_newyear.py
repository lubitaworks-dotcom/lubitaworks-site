"""あけおめ特集用のOGP画像（1200x630）を作る。使い方: python tools/make_og_newyear.py [出力先]
特集の期間だけ /stickers/ のOGPに使う（tools/data/seasonal.json の og）。
構成: 赤い地に青海波、右に宝船の絵を1枚大きく（金の額縁）、絵の太陽にヒツジを重ねる。左に文字（絵と重ならない幅）。
原本は環境変数 LUBITA_NEWYEAR_ROOT（既定は休憩室の 図鑑/あけおめスタンプ2027）。"""
import io
import math
import os
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("LUBITA_NEWYEAR_ROOT", r"c:\Users\tashi\OneDrive\Desktop\LUBITA WORKS\休憩室\LINEスタンプ試作\図鑑\あけおめスタンプ2027"))
RED_TOP, RED_BOT = (176, 28, 34), (122, 14, 22)
RED_PAT = (146, 20, 28)           # 青海波の線（地より少し暗い）
GOLD, GOLD_DK, CREAM, INK = (236, 188, 70), (168, 118, 28), (255, 246, 222), (28, 36, 34)
ART = 540                          # 絵の一辺
AX, AY = 620, 45                   # 絵の左上


def font(name, size):
    f = TTFont(ROOT / "assets/fonts" / name)
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return ImageFont.truetype(b, size)


def background():
    c = Image.new("RGB", (1200, 630))
    d = ImageDraw.Draw(c)
    for y in range(630):
        t = y / 629
        d.line([(0, y), (1200, y)], fill=tuple(round(RED_TOP[i] + (RED_BOT[i] - RED_TOP[i]) * t) for i in range(3)))
    # 青海波（同心の半円を、半段ずらしながら重ねる）
    r = 46
    for row in range(-1, 630 // (r // 2) + 2):
        y = row * (r // 2)
        for col in range(-1, 1200 // (2 * r) + 2):
            x = col * 2 * r + (r if row % 2 else 0)
            for k in (r, round(r * .72), round(r * .44)):
                d.arc([x - k, y - k, x + k, y + k], 180, 360, fill=RED_PAT, width=2)
    return c


def sparkle(d, x, y, s, fill):
    d.polygon([(x, y - s), (x + s * .22, y - s * .22), (x + s, y), (x + s * .22, y + s * .22),
               (x, y + s), (x - s * .22, y + s * .22), (x - s, y), (x - s * .22, y - s * .22)], fill=fill)


def main():
    c = background()
    d = ImageDraw.Draw(c)
    # 額縁（金の二重枠）
    for pad, col, w in ((20, GOLD_DK, 6), (12, GOLD, 8), (5, CREAM, 3)):
        d.rectangle([AX - pad, AY - pad, AX + ART + pad, AY + ART + pad], outline=col, width=w)
    art = Image.open(SRC / "宝船_七福神.png").convert("RGB").resize((ART, ART), Image.LANCZOS).convert("RGBA")
    # 絵の太陽にヒツジ（旗の2027）を重ねる
    sheep = Image.open(SRC / "絵_透過/03_新年一番乗り！.png").convert("RGBA")
    h = 330
    sheep = sheep.resize((round(sheep.width * h / sheep.height), h), Image.LANCZOS)
    art.alpha_composite(sheep, (40, 62))
    c.paste(art.convert("RGB"), (AX, AY))
    # 金の星
    for (x, y, s) in ((560, 90, 16), (585, 560, 12), (400, 70, 11), (520, 600, 10), (1175, 40, 12)):
        sparkle(d, x, y, s, GOLD)
    # 文字（左の列。絵との間は60px以上あける）
    d.text((64, 44), "LUBITA WORKS_", font=font("ArchivoBlack.woff2", 28), fill=CREAM)
    tf = font("DotGothic16.woff2", 28)
    tw = d.textlength("NEW YEAR 2027", font=tf)
    d.rectangle([64, 104, 64 + tw + 28, 104 + 44], fill=GOLD)
    d.text((78, 110), "NEW YEAR 2027", font=tf, fill=INK)
    big = font("ZenKakuGothicNew-900.woff2", 118)
    for i, line in enumerate(("あけおめ", "スタンプ")):
        d.text((64, 170 + i * 128), line, font=big, fill=CREAM, stroke_width=5, stroke_fill=RED_BOT)
    sub = font("ZenKakuGothicNew-700.woff2", 32)
    d.text((64, 446), "ひつじ年のLINEスタンプ、", font=sub, fill=GOLD)
    d.text((64, 490), "ぞくぞく発売中！", font=sub, fill=GOLD)
    kf = font("DotGothic16.woff2", 30)
    x0, y0, x1, y1 = d.textbbox((0, 0), "静止画・動く版", font=kf)   # 枠は文字の実寸から作る（上下左右14/10px）
    bx, by = 64, 548
    d.rectangle([bx, by, bx + (x1 - x0) + 28, by + (y1 - y0) + 22], outline=CREAM, width=3)
    d.text((bx + 14 - x0, by + 11 - y0), "静止画・動く版", font=kf, fill=CREAM)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets/img/og-stickers-newyear.png"
    c.save(out, optimize=True)
    print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
