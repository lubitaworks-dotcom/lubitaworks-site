r"""あけおめ特集用のOGP画像（1200x630）を作る。使い方: python tools/make_og_newyear.py [出力先]
特集の期間だけ /stickers/ のOGPに使う（tools/data/seasonal.json の og）。
DomoAIの下絵（16:9。右に空の太陽）に、筆文字（2行・マゼンタ背景を抜く）を左に、最終版スタンプ「新年一番乗り！」1枚（白縁つき）を太陽の中心に大きく重ねる。
素材: 秘書室/SNS素材/ブランド素材/年末年始2027/DomoAI素材/（環境変数 LUBITA_NEWYEAR_DOMOAI）の 下絵_*.png（最後の番号を使う）・筆文字_2行_*.png（最初）。
スタンプ: 休憩室のあけおめスタンプ2027/色調整後（環境変数 LUBITA_NEWYEAR_ROOT）。
フォント: ArchivoBlack・DotGothic16 は assets/fonts、ZenKakuGothicNew は LUBITA_FONT_SRC のTTF。"""
import io
import os
import sys
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOMOAI = Path(os.environ.get("LUBITA_NEWYEAR_DOMOAI", "c:/Users/tashi/OneDrive/Desktop/LUBITA WORKS/秘書室/SNS素材/ブランド素材/年末年始2027/DomoAI素材"))
NY = Path(os.environ.get("LUBITA_NEWYEAR_ROOT", "c:/Users/tashi/OneDrive/Desktop/LUBITA WORKS/休憩室/LINEスタンプ試作/図鑑/あけおめスタンプ2027"))
GOLD, CREAM, INK, RED_BOT = (236, 188, 70), (255, 246, 222), (28, 36, 34), (122, 14, 22)
# 太陽の中心に重ねるスタンプ: (ファイル, 中心x, 中心y, 高さ)。太陽の中心は下絵_02のとき (834, 283)
STICKERS = [("色調整後/03.png", 834, 283, 400)]


# サイトが配信するフォントは assets/fonts にある。ZenKakuGothicNew は新サイトでは配信しない（画像を作るときだけ使う）ので、
# 環境変数 LUBITA_FONT_SRC（既定 C:\dev\fonts_src）のTTFを直接読む。
FONT_SRC = Path(os.environ.get("LUBITA_FONT_SRC", r"C:\dev\fonts_src"))
_TTF_ALIAS = {"ZenKakuGothicNew-900.woff2": "ZenKakuGothicNew-Black.ttf", "ZenKakuGothicNew-700.woff2": "ZenKakuGothicNew-Bold.ttf"}


def font(name, size):
    if name in _TTF_ALIAS:
        return ImageFont.truetype(str(FONT_SRC / _TTF_ALIAS[name]), size)
    f = TTFont(ROOT / "assets/fonts" / name)
    f.flavor = None
    b = io.BytesIO(); f.save(b); b.seek(0)
    return ImageFont.truetype(b, size)


def key_magenta(im, t0=70, t1=170):
    """マゼンタ(#FF00FF)背景を透過にする。縁の半透明部分は、混ざったマゼンタを引いて色を戻す。"""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    m = np.array([255, 0, 255], np.float32)
    d = np.sqrt(((a - m) ** 2).sum(-1))
    alpha = np.clip((d - t0) / (t1 - t0), 0, 1)
    af = np.maximum(alpha, 1e-3)[..., None]
    rgb = np.clip((a - (1 - af) * m) / af, 0, 255)
    out = Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8), "RGBA")
    bbox = out.getchannel("A").point(lambda v: 255 if v > 24 else 0).getbbox()
    return out.crop(bbox) if bbox else out


def outlined(im, h, w_out=7):
    """スタンプに白い縁（ステッカー風）を付ける。"""
    im = im.convert("RGBA")
    im = im.resize((round(im.width * h / im.height), h), Image.LANCZOS)
    pad = w_out + 2
    canvas = Image.new("RGBA", (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    canvas.alpha_composite(im, (pad, pad))
    a = canvas.getchannel("A").filter(ImageFilter.MaxFilter(2 * w_out + 1)).filter(ImageFilter.GaussianBlur(1))
    white = Image.new("RGBA", canvas.size, (255, 255, 255, 0))
    white.putalpha(a)
    white.alpha_composite(canvas)
    return white


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets/img/og-stickers-newyear.png"
    arts = sorted((DOMOAI / "下絵").glob("下絵_*.png"))
    texts = sorted((DOMOAI / "筆文字").glob("筆文字_2行_*.png"))
    if not arts or not texts:
        raise SystemExit(f"素材がありません: {DOMOAI}（下絵_*.png と 筆文字_2行_*.png）")
    art = Image.open(arts[-1]).convert("RGB")
    art = art.resize((1200, round(art.height * 1200 / art.width)), Image.LANCZOS)
    top = round((art.height - 630) * 0.5)
    c = art.crop((0, top, 1200, top + 630)).convert("RGBA")
    for rel, cx, cy, h in STICKERS:
        st = outlined(Image.open(NY / rel), h)
        c.alpha_composite(st, (cx - st.width // 2, cy - st.height // 2))
    t = key_magenta(Image.open(texts[0]))
    tw = 450
    t = t.resize((tw, round(t.height * tw / t.width)), Image.LANCZOS)
    c.alpha_composite(t, (44, 104))
    d = ImageDraw.Draw(c)
    tf = font("DotGothic16.woff2", 28)
    x0, y0, x1, y1 = d.textbbox((0, 0), "NEW YEAR 2027", font=tf)
    d.rectangle([52, 40, 52 + (x1 - x0) + 28, 40 + (y1 - y0) + 18], fill=GOLD)
    d.text((66 - x0, 49 - y0), "NEW YEAR 2027", font=tf, fill=INK)
    sub = font("ZenKakuGothicNew-900.woff2", 30)
    for i, line in enumerate(("ひつじ年のLINEスタンプ、", "ぞくぞく発売中！")):
        d.text((54, 104 + t.height + 16 + i * 44), line, font=sub, fill=CREAM, stroke_width=5, stroke_fill=RED_BOT)
    c.convert("RGB").save(out, optimize=True)
    print(out, out.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
