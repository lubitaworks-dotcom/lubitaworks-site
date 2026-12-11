"""サポート /support/ と 404。"""
from html import escape as e

import parts
from lib import MAIL, breadcrumb, page


def _support():
    apps = parts.load_apps()
    policies = "\n".join(
        f'      <a href="/privacy/{a["slug"]}/">{e(a["name"])}</a>' for a in apps)
    body = f"""<section class="blk" style="padding-top:8px">
  <div class="tag">[ 04 ] SUPPORT</div>
  <div class="zhead">
    <div class="rubita-frame s"><img src="/assets/img/rubita3d/happy-256.webp" alt="にっこりするルビタ"></div>
    <div class="t">
      <h1 class="hh hs">サポート</h1>
      <p class="muted">アプリのご質問・ご要望・不具合のご連絡は、メールでお問い合わせください。件名か本文に、アプリの名前を添えていただけると助かります。</p>
    </div>
  </div>
  <div class="support">
    <div><b style="color:var(--hd)">お問い合わせ</b><br><span class="muted" style="font-size:14px">メールアドレス</span></div>
    <div style="display:flex;flex-wrap:wrap;gap:8px 28px;font-weight:700;font-size:15px">
      <a href="mailto:{MAIL}">{MAIL}</a>
    </div>
  </div>
  <h2 class="hh" style="margin-top:12px">映像制作のご相談</h2>
  <div class="support">
    <div class="muted" style="font-size:14px">テレビ番組・企業SNS動画などの映像制作のご依頼・ご相談も、同じメールアドレスで受け付けています。内容と、ご希望の時期をお書きください。<a href="/company/#work">事業内容はこちら</a></div>
  </div>
  <h2 class="hh" id="privacy" style="margin-top:12px">プライバシーポリシー</h2>
  <div class="support">
    <div style="display:flex;flex-wrap:wrap;gap:8px 28px;font-weight:700;font-size:15px">
{policies}
    </div>
  </div>
</section>"""
    return page(title="サポート", path="/support/", crumb=breadcrumb(("support", None)),
                desc="LUBITA WORKS のアプリに関するお問い合わせ先と、各アプリのプライバシーポリシーへのリンクです。", body=body)


def _not_found():
    body = """<section class="blk" style="padding-top:24px;align-items:center;text-align:center">
  <img src="/assets/img/404.jpg" width="960" height="540" alt="本棚が続く夜の図書室で、ランタンを持って迷子になっているルビタ" style="width:100%;max-width:640px;height:auto">
  <h1 class="hh">ページが見つかりません</h1>
  <p class="muted">あれれ、迷子になっちゃった？ お探しのページは、移動したか、なくなったのかもしれません。</p>
  <div style="display:flex;flex-wrap:wrap;gap:12px;justify-content:center;margin-top:8px">
    <a class="btn" href="/">トップへ戻る</a>
    <a class="btn line" href="/column/">コラム</a>
    <a class="btn line" href="/series/">連載</a>
    <a class="btn line" href="/cut/">今日の1カット</a>
  </div>
</section>"""
    return page(title="ページが見つかりません", path="/404.html", desc="お探しのページは見つかりませんでした。", body=body)


def build():
    return {"/support/": _support(), "/404.html": _not_found()}
