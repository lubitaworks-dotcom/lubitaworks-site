"""アプリ詳細 /apps/{slug}/ ×6。データは tools/data/apps.json。"""
import hashlib
from html import escape as e
from pathlib import Path

import parts
from content import load_articles
from site_parts import more_block, reads_list, recent_columns

ROOT = Path(__file__).resolve().parent.parent
from lib import MAIL, breadcrumb, page


def _ver(slug, i):
    """画像の内容から作る短い版番号。画像が変わったときだけURLが変わる。"""
    f = Path(__file__).resolve().parent.parent / "assets/img/apps" / slug / f"shot{i}.webp"
    return hashlib.md5(f.read_bytes()).hexdigest()[:8]


def _reads(a, articles):
    """このアプリに紐づく読みもの（app: が一致する公開済みの記事、最大3件）。無ければ最近のコラム3件。＋LINEスタンプへの1行。"""
    rel = [x for x in articles if x.app == a["slug"]][:3]
    heading = "このアプリの読みもの" if rel else "最近のコラム"
    inner = reads_list(rel or recent_columns(articles))
    cross = '<p class="rd-links"><a href="/stickers/">LINEスタンプもつくっています</a></p>'
    return f'<section class="blk" style="padding-top:0">{more_block(heading, inner + cross, "読みもの")}</section>'


def _body(a, apps, articles=()):
    chips = "<span>iOS</span>" + ("<span>Android</span>" if a.get("play_pkg") else "")
    # 公式バッジ（改変しない。高さは両社そろえる。調査: 進行管理/会社サイト_ストアバッジ_調査.md）
    store = (f'<a href="/go/{a["slug"]}/ios/"><img src="/assets/img/badges/appstore-ja.svg" '
             f'alt="App Storeでダウンロード" width="141" height="52"></a>')
    if a.get("play_pkg"):
        store += (f'\n      <a href="/go/{a["slug"]}/android/"><img src="/assets/img/badges/googleplay-ja.png" '
                  f'alt="Google Playで手に入れよう" width="176" height="52"></a>')
    shots = "\n".join(
        f'    <div class="shot"><div class="win-bar dot"><i></i><i></i><i></i><span>shot_{i:02d}</span></div>'
        f'<img src="/assets/img/apps/{a["slug"]}/shot{i}.webp?v={_ver(a["slug"], i)}" alt="{e(s["alt"])}" width="440" height="952" loading="lazy"></div>'
        for i, s in enumerate(a["shots"], 1))
    feats = "\n".join(
        f'    <div><span class="n dot">FEATURE {i:02d}</span><b>{e(f["title"])}</b><span class="s">{e(f["body"])}</span></div>'
        for i, f in enumerate(a["features"], 1))
    faq = ""
    if a.get("faq"):
        qa = "\n".join(f'    <details><summary>{e(x["q"])}</summary><p>{e(x["a"])}</p></details>' for x in a["faq"])
        faq = f"""
<section class="blk" style="padding-top:0">
  <h2 class="hh">よくある質問</h2>
  <div class="faq">
{qa}
  </div>
</section>
"""
    reads = _reads(a, articles)
    others = "\n".join(
        f'    <a href="/apps/{o["slug"]}/"><img src="/assets/img/icons/{o["slug"]}.png" alt="" width="80" height="80" loading="lazy">{e(o["name"])}</a>'
        for o in apps if o["slug"] != a["slug"])
    return f"""<section class="hero">
  <div class="l">
    <div class="ident">
      <img src="/assets/img/icons/{a["slug"]}.png" alt="{e(a["name"])}のアイコン" width="96" height="96">
      <div>
        <h1>{e(a["name"])}</h1>
        <div class="chips dot">{chips}</div>
      </div>
    </div>
    <p class="lead">{e(a["tagline"])}</p>
    <p class="muted" style="margin:0;max-width:540px">{e(a["blurb"])}</p>
    <div class="store">
      {store}
    </div>
  </div>
  <div class="r">
    <div class="bubble">ここが、このアプリのポイントだよ！</div>
    <div class="rubita-frame s"><img src="/assets/img/rubita3d/happy-256.webp" alt="にっこりするルビタ"></div>
  </div>
</section>

<section class="blk" style="padding-top:0">
  <h2 class="hh">画面イメージ</h2>
  <div class="shots" tabindex="0" aria-label="スクリーンショット（横にスクロール）">
{shots}
  </div>
</section>

<section class="blk" style="padding-top:0">
  <h2 class="hh">できること</h2>
  <div class="feat">
{feats}
  </div>
</section>
{faq}
<section class="blk" style="padding-top:0">
  <div class="support">
    <div><b style="color:var(--hd)">サポート・規約</b><br><span class="muted" style="font-size:14px">お困りのときは、メールでお問い合わせください。</span></div>
    <div style="display:flex;flex-wrap:wrap;gap:8px 28px;font-weight:700;font-size:15px">
      <a href="/privacy/{a["slug"]}/">プライバシーポリシー</a>
      <a href="mailto:{MAIL}">{MAIL}</a>
    </div>
  </div>
</section>

{reads}
<section class="blk" style="padding-top:0">
  <h2 class="hh">ほかのアプリ</h2>
  <div class="others">
{others}
  </div>
</section>"""


def build(root=ROOT):
    apps = parts.load_apps()
    articles = load_articles(root)   # 新しい順・公開済みのみ
    out = {}
    for a in apps:
        path = f"/apps/{a['slug']}/"
        crumb = breadcrumb(("つくったもの", "/works/"), (a["slug"], None))
        # iPhoneのSafariで、ページ上部にApp Storeへの案内（スマートアプリバナー）を出す
        head_extra = f'<meta name="apple-itunes-app" content="app-id={a["apple_id"]}">\n'
        # アプリ専用のSNS共有画像があれば使う（assets/img/og/{slug}.png）
        og = f"/assets/img/og/{a['slug']}.png"
        og_image = og if (ROOT / og.lstrip("/")).exists() else "/assets/img/og-site.jpg"
        out[path] = page(title=a["name"], path=path, crumb=crumb, head_extra=head_extra, og_image=og_image,
                         desc=f"{a['name']}（{a['tagline']}）。{a['blurb']}", body=_body(a, apps, articles))
    return out
