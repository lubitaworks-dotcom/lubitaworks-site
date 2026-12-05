"""Xからの流入を測るための転送ページ /x/ ほか。

Cloudflare Web Analytics は URL の「?」以降（utm_source など）を記録しないので、
Xのプロフィール・投稿に貼るURLを、パスが違うこのページにして、アクセス数で数える。
開くと約1秒で本来のページへ移る（その間に解析のスクリプトが送信される）。
検索には載せない（noindex・sitemap対象外）。
"""
from html import escape

import json
from pathlib import Path

from lib import SITE, page

# (このサイトのパス, 転送先, 使い道)
ROUTES = [
    ("/x/", "/", "Xのプロフィールのウェブサイト欄・固定ポスト"),
    ("/x/stickers/", "/stickers/", "Xのスタンプ告知ポスト"),
    ("/x/zukan/", "/zukan/", "Xの敵キャラ図鑑のポスト"),
]


def _redirect(path, to, msg="ページを開いています…", canonical=None):
    head = (
        '<meta name="robots" content="noindex,follow">\n'
        f'<meta http-equiv="refresh" content="1;url={escape(to)}">\n'
        f"<script>setTimeout(function(){{location.replace({to!r})}},700)</script>\n"
    )
    body = f"""<section class="blk" style="padding-top:32px">
  <div class="win">
    <div class="win-bar dot"><i></i><i></i><i></i><span>rubita@lubitaworks:~</span></div>
    <div class="win-body dot">
      <div class="muted">&gt; ようこそ。{escape(msg)}</div>
      <div style="margin-top:12px"><a class="btn" href="{escape(to)}">&gt; 開かないときはこちら</a></div>
    </div>
  </div>
</section>"""
    p = page(title="", path=canonical or to, desc="LUBITA WORKS（ルビタワークス）のサイトへ移動します。",
             body=body, head_extra=head)
    # canonical は転送先のまま（page(path=to) で設定済み）。ページ名だけ元のパスに合わせる必要はない
    return p


# ストアへの移動を数える転送ページ /go/{slug}/ios/・/go/{slug}/android/（2026-12-05追加）
# Cloudflare はサイトの外へのクリックを数えないので、ストアのボタンをこのページ経由にする。
# 見る場所: Cloudflare Web Analytics のパス別。外部URLは canonical にできないので、canonical は自分のパス。
def store_routes():
    apps = json.loads((Path(__file__).resolve().parent / "data/apps.json").read_text(encoding="utf-8"))
    apps = apps if isinstance(apps, list) else apps["apps"]
    out = []
    for a in apps:
        out.append((f"/go/{a['slug']}/ios/", f"https://apps.apple.com/jp/app/id{a['apple_id']}", "App Store を開いています…"))
        if a.get("play_pkg"):
            out.append((f"/go/{a['slug']}/android/", f"https://play.google.com/store/apps/details?id={a['play_pkg']}", "Google Play を開いています…"))
    return out


def build():
    pages = {src: _redirect(src, to) for src, to, _ in ROUTES}
    pages.update({src: _redirect(src, to, msg, canonical=src) for src, to, msg in store_routes()})
    return pages
