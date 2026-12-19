"""共通部品。ページ生成（build.py）から使う。クラス名は assets/css/site.css と同じ。"""
import datetime
import json
import re
from html import escape
from pathlib import Path

SITE = "https://lubitaworks.com"
X_URL = "https://x.com/LUBITAWORKS"
MAIL = "info@lubitaworks.com"
FIRST_YEAR = 2026


_ROOT = Path(__file__).resolve().parent.parent


def has_asset(url: str) -> bool:
    return (_ROOT / url.split("?")[0].lstrip("/")).is_file()


def icon_src(slug: str) -> str:
    """アプリアイコン。軽いwebp版（tools/optimize_assets.py variants で作る）があればそれ、無ければPNG。"""
    return f"/assets/img/icons/{slug}.webp" if has_asset(f"/assets/img/icons/{slug}.webp") else f"/assets/img/icons/{slug}.png"


def sticker_thumb(slug: str) -> str:
    """スタンプ一覧用の画像。動くスタンプは1コマ目の静止画（-thumb.webp）、静止画のスタンプはメイン画像そのまま。"""
    t = f"/assets/img/stickers/{slug}-thumb.webp"
    return t if has_asset(t) else f"/assets/img/stickers/{slug}-main.webp"


def banner_img(url: str, sizes: str, *, lazy: bool = True, alt: str = "") -> str:
    """企画バナー。-480/-720/-960 のwebp版があれば srcset で選ばせる。無ければ元の画像（16:9）。"""
    base = url.rsplit(".", 1)[0]
    lz = ' loading="lazy"' if lazy else ""
    if all(has_asset(f"{base}-{w}.webp") for w in (480, 720, 960)):
        return (f'<img src="{escape(base)}-960.webp" srcset="{escape(base)}-480.webp 480w, {escape(base)}-720.webp 720w, {escape(base)}-960.webp 960w" '
                f'sizes="{sizes}" alt="{escape(alt)}" width="960" height="540"{lz}>')
    return f'<img src="{escape(url)}" alt="{escape(alt)}" width="1280" height="720"{lz}>'


def shot_img(slug: str, i: int, ver: str, alt: str, *, sizes: str, lazy: bool = True) -> str:
    """アプリのスクリーンショット（440x952）。-320 の縮小版があれば srcset で選ばせる。"""
    b = f"/assets/img/apps/{slug}/shot{i}"
    lz = ' loading="lazy"' if lazy else ""
    srcset = (f' srcset="{b}-320.webp?v={ver} 320w, {b}.webp?v={ver} 440w" sizes="{sizes}"'
              if has_asset(f"{b}-320.webp") else "")
    return f'<img src="{b}.webp?v={ver}"{srcset} alt="{escape(alt)}" width="440" height="952"{lz}>'


_LAZY_IMG = re.compile(r'<img\b(?=[^>]*\bloading="lazy")(?![^>]*\bdecoding=)')


def analytics_token():
    """Cloudflare Web Analytics のビーコントークン（未設定なら None＝解析スクリプトを入れない）。"""
    p = Path(__file__).resolve().parent / "data" / "analytics.json"
    return json.loads(p.read_text(encoding="utf-8")).get("cloudflare_web_analytics_token") if p.exists() else None


def _beacon():
    t = analytics_token()
    if not t:
        return ""
    attr = json.dumps({"token": t})
    return ("<script type='module' src='https://static.cloudflareinsights.com/beacon.min.js' "
            f"data-cf-beacon='{attr}'></script>" + chr(10))


def _years():
    y = datetime.date.today().year
    return str(FIRST_YEAR) if y <= FIRST_YEAR else f"{FIRST_YEAR}–{y}"


BRAND = "LUBITA WORKS（ルビタワークス）"   # トップのタイトル等。カナの検索で見つかるように読みを併記する


# 日本語以外のページ（/en/・/zh-hant/・/ko/。v1.2.0の絶対ロック海外版から）のヘッダー・フッターの文言
FOOTER_TEXT = {
    "ja": {"nav": "メイン", "about": "このサイトについて", "support": "サポート", "tokushoho": "特定商取引法に基づく表記", "contact": "お問い合わせ：",
           "legal": "App Store は Apple Inc. のサービスマークです。Google Play は Google LLC の商標です。X は X Corp. の商標です。LINE はLINEヤフー株式会社の商標または登録商標です。"},
    "en": {"nav": "Main", "about": "About this site (Japanese)", "support": "Support", "tokushoho": None, "contact": "Contact: ",
           "legal": "App Store is a service mark of Apple Inc."},
    "zh-Hant": {"nav": "主選單", "about": "關於本網站（日文）", "support": "支援", "tokushoho": None, "contact": "聯絡我們：",
                "legal": "App Store 是 Apple Inc. 的服務標章。"},
    "ko": {"nav": "메인", "about": "이 사이트에 대하여(일본어)", "support": "지원", "tokushoho": None, "contact": "문의: ",
           "legal": "App Store는 Apple Inc.의 서비스 마크입니다."},
}
SUPPORT_PATH = {"ja": "/support/", "en": "/en/support/", "zh-Hant": "/zh-hant/support/", "ko": "/ko/support/"}


TAGLINE = "毎日ひとつ、うれしい発見。"
MENU = [("コラム", "/column/", ""), ("連載", "/series/", ""), ("つくったもの", "/works/", ""), ("るびるびた", "/rubirubita/", "")]
# メニューの現在地。パスの先頭がこれに当たる項目に aria-current を付ける（そのページ自体なら "page"、配下の詳細なら "true"）。
# アプリ・スタンプの詳細は「つくったもの」の配下として扱う。メニューに無いページ（今日の1カット・運営・お知らせ等）は付けない
SECTION_PREFIX = {"/column/": "/column/", "/series/": "/series/", "/works/": "/works/", "/apps/": "/works/", "/stickers/": "/works/",
                  "/rubirubita/": "/rubirubita/"}


def current_section(path):
    """path（'/column/x/' の形）が属するメニュー項目の href。属さなければ None。"""
    for pre, href in SECTION_PREFIX.items():
        if path.startswith(pre):
            return href
    return None
LANG_LINKS = [("English (Support)", "/en/support/"), ("한국어 (Support)", "/ko/support/"), ("繁體中文 (Support)", "/zh-hant/support/")]


def _header(lang, f, path=""):
    brand = ('<a class="logo" href="/" aria-label="LUBITA WORKS">'
             '<img src="/assets/img/logo/rubita-bust-68.png" srcset="/assets/img/logo/rubita-bust-68.png 2x, /assets/img/logo/rubita-bust-102.png 3x" '
             'width="29" height="34" alt="" aria-hidden="true"><span class="logo-t" aria-hidden="true"></span></a>')
    if lang != "ja":  # 多言語ページ: ロゴだけ（日本語のメニュー・ひとことは出さない）
        return f'<header class="site"><div class="brand">{brand}</div></header>'
    cur = current_section(path)

    def item(label, href, cls):
        mark = ""
        if href == cur:
            mark = f' aria-current="{"page" if path == href else "true"}"'
        return f'<a class="m{cls}" href="{href}"{mark}>{label}</a>'
    items = "".join(item(*m) for m in MENU)
    return (f'<header class="site"><div class="brand">{brand}<span class="tagline">{TAGLINE}</span></div>'
            f'<nav class="site" aria-label="{f["nav"]}">{items}</nav></header>')


def _footer(lang, f):
    if lang == "ja":
        links = (f'<a href="/company/">運営について</a><a href="mailto:{MAIL}">お問い合わせ</a>'
                 '<a href="/support/#privacy">プライバシーポリシー</a><a href="/tokushoho/">特定商取引法に基づく表記</a>'
                 '<a href="/support/">アプリのサポート</a>')
        langs = "".join(f'<a href="{h}" hreflang="{h.strip("/").split("/")[0]}">{n}</a>' for n, h in LANG_LINKS)
        follow = f'<a href="{X_URL}" rel="noopener">X（@LUBITAWORKS）</a><a href="/feed.xml">RSS</a>'
        return (f'<footer class="site"><div class="fl fl-follow">{follow}</div><div class="fl">{links}</div><div class="fl fl-lang">{langs}</div>'
                f'<div class="copy">© {_years()} LUBITA WORKS</div></footer>')
    tokushoho = f'<a href="/tokushoho/">{f["tokushoho"]}</a>' if f["tokushoho"] else ""
    return (f'<footer class="site"><div class="fl"><a href="/company/">{f["about"]}</a><a href="{SUPPORT_PATH[lang]}">{f["support"]}</a>{tokushoho}</div>'
            f'<div class="fl">{f["contact"]}<a href="mailto:{MAIL}">{MAIL}</a></div>'
            f'<div class="copy">© {_years()} LUBITA WORKS</div></footer>')


def page(*, title, desc, path, body, crumb="", head_extra="", og_image="/assets/img/og-brand.jpg", lang="ja", full_title=None, og_type="website"):
    """共通のヘッド・ヘッダー・フッターで包んだHTMLを返す。path は '/apps/gensyu-log/' の形。
    lang は ja（既定）・en・zh-Hant・ko。日本語以外はフッターの文言とサポートのリンク先が変わる。"""
    if full_title is None:   # full_title を渡すと、そのままタイトルにする（トップ用）
        full_title = BRAND if title == "" else f"{title} | LUBITA WORKS"
    f = FOOTER_TEXT[lang]
    html = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(full_title)}</title>
<meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:title" content="{escape(full_title)}">
<meta property="og:description" content="{escape(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:type" content="{og_type}">
<meta property="og:image" content="{SITE}{escape(og_image)}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" href="/assets/img/favicon-64.png">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="stylesheet" href="/assets/css/site.css">
<link rel="alternate" type="application/atom+xml" title="LUBITA WORKS" href="/feed.xml">
{head_extra}</head>
<body>
<div class="wrap">

{_header(lang, f, path)}
{crumb}
{body}

{_footer(lang, f)}
<p class="legal">{f["legal"]}</p>

</div>
{_beacon()}</body>
</html>
"""
    if " data-zoom" in body:
        html = html.replace("</body>", ZOOM_JS + "</body>", 1)
    return _LAZY_IMG.sub('<img decoding="async"', html)


ZOOM_JS = ("<script>(function(){var im=[].slice.call(document.querySelectorAll('img[data-zoom]'));if(!im.length||!window.HTMLDialogElement)return;"
           "var d=document.createElement('dialog');d.className='zoom';d.setAttribute('aria-label','拡大表示');"
           "d.innerHTML='<img alt=\"\"><button type=\"button\">閉じる</button>';document.body.appendChild(d);"
           "var z=d.querySelector('img');function open(el){z.src=el.currentSrc||el.src;z.alt=el.alt||'';d.showModal()}"
           "d.addEventListener('click',function(){d.close()});"
           "im.forEach(function(el){el.tabIndex=0;el.setAttribute('role','button');"
           "el.addEventListener('click',function(){open(el)});"
           "el.addEventListener('keydown',function(ev){if(ev.key==='Enter'||ev.key===' '){ev.preventDefault();open(el)}})})})();</script>")


def breadcrumb(*parts):
    """parts は (表示, href or None) の並び。先頭に「トップ」を付ける。"""
    items = ['<a href="/">トップ</a>']
    for label, href in parts:
        items.append(f'<a href="{href}">{escape(label)}</a>' if href else escape(label))
    return f'<div class="crumb">{" / ".join(items)}</div>'
