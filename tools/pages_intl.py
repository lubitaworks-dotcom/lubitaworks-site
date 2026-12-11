"""日本語以外のページ（2026-12、絶対ロック v1.2.0 の海外版から）。

- /{en|zh-hant|ko}/privacy/zettai-lock/ … プライバシーポリシーと利用規約（#terms）。本文は tools/data/intl/{dir}/zettai-lock.html
  （日本語の原文 tools/data/privacy/zettai-lock.html の訳。原文を改定したら、こちらも同じ内容に直す）
- /{en|zh-hant|ko}/support/ … お問い合わせ先と、その言語のポリシーへのリンク
アプリ（Shared/Localizable.xcstrings の url.privacy・url.terms）とApp Store ConnectのサポートURLが、このURLを指す。
"""
from html import escape as e
from pathlib import Path

from lib import MAIL, page

DATA = Path(__file__).resolve().parent / "data" / "intl"

# 中国語・韓国語はサイトの和文フォント（Zen Kaku Gothic New）に字形がない・日本の字形になるため、端末の書体を先に使う
FONT_CSS = {
    "zh-Hant": "<style>body{font-family:'PingFang TC','Microsoft JhengHei','Noto Sans TC',sans-serif}</style>\n",
    "ko": "<style>body{font-family:'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',sans-serif;word-break:keep-all;overflow-wrap:anywhere}</style>\n",
}
POLICY_NOTE_CSS = "<style>.policy .note{font-size:14px;color:var(--mu);border-left:3px solid var(--ac);padding-left:10px}</style>\n"

LANGS = {
    "en": {
        "dir": "en",
        "policy_title": "Absolute Lock Privacy Policy & Terms of Use",
        "policy_desc": "Privacy Policy and Terms of Use for Absolute Lock (LUBITA WORKS).",
        "support_title": "Support",
        "support_desc": "How to contact LUBITA WORKS about our apps.",
        "support_head": "Support",
        "support_lead": "For questions, requests, or bug reports about our apps, please email us. Including the app name in the subject or message helps us a lot.",
        "contact": "Contact",
        "email": "Email",
        "policies": "Privacy Policy & Terms",
        "app": "Absolute Lock",
    },
    "zh-Hant": {
        "dir": "zh-hant",
        "policy_title": "絕對鎖 隱私權政策與使用條款",
        "policy_desc": "「絕對鎖」的隱私權政策與使用條款（LUBITA WORKS）",
        "support_title": "支援",
        "support_desc": "關於 LUBITA WORKS App 的聯絡方式。",
        "support_head": "支援",
        "support_lead": "關於 App 的問題、建議或錯誤回報，請寄電子郵件給我們。若能在主旨或內文寫上 App 名稱，將對我們很有幫助。",
        "contact": "聯絡我們",
        "email": "電子郵件",
        "policies": "隱私權政策與使用條款",
        "app": "絕對鎖",
    },
    "ko": {
        "dir": "ko",
        "policy_title": "절대 잠금 개인정보 처리방침 및 이용약관",
        "policy_desc": "‘절대 잠금’의 개인정보 처리방침 및 이용약관(LUBITA WORKS)",
        "support_title": "지원",
        "support_desc": "LUBITA WORKS 앱에 관한 문의처입니다.",
        "support_head": "지원",
        "support_lead": "앱에 관한 질문, 요청, 오류 제보는 이메일로 보내 주세요. 제목이나 본문에 앱 이름을 적어 주시면 큰 도움이 됩니다.",
        "contact": "문의",
        "email": "이메일",
        "policies": "개인정보 처리방침 및 이용약관",
        "app": "절대 잠금",
    },
}


def _crumb(items):
    parts = ['<a href="/">top</a>'] + [f'<a href="{h}">{e(t)}</a>' if h else e(t) for t, h in items]
    return f'<div class="crumb">{" / ".join(parts)}</div>'


def _policy(lang, t):
    d = t["dir"]
    inner = (DATA / d / "zettai-lock.html").read_text(encoding="utf-8").rstrip("\n")
    body = f'<section class="blk" style="padding-top:8px">\n<article class="policy">\n{inner}\n</article>\n</section>'
    path = f"/{d}/privacy/zettai-lock/"
    return path, page(title=t["policy_title"], desc=t["policy_desc"], path=path, body=body, lang=lang,
                      head_extra=FONT_CSS.get(lang, "") + POLICY_NOTE_CSS,
                      crumb=_crumb([(d, None), ("privacy", None), ("zettai-lock", None)]))


def _support(lang, t):
    d = t["dir"]
    body = f"""<section class="blk" style="padding-top:8px">
  <div class="tag">[ 04 ] SUPPORT</div>
  <h1 class="hh hs">{e(t["support_head"])}</h1>
  <p class="muted">{e(t["support_lead"])}</p>
  <div class="support">
    <div><b style="color:var(--hd)">{e(t["contact"])}</b><br><span class="muted" style="font-size:14px">{e(t["email"])}</span></div>
    <div style="display:flex;flex-wrap:wrap;gap:8px 28px;font-weight:700;font-size:15px">
      <a href="mailto:{MAIL}">{MAIL}</a>
    </div>
  </div>
  <h2 class="hh" style="margin-top:12px">{e(t["policies"])}</h2>
  <div class="support">
    <div style="display:flex;flex-wrap:wrap;gap:8px 28px;font-weight:700;font-size:15px">
      <a href="/{d}/privacy/zettai-lock/">{e(t["app"])}</a>
    </div>
  </div>
</section>"""
    path = f"/{d}/support/"
    return path, page(title=t["support_title"], desc=t["support_desc"], path=path, body=body, lang=lang,
                      head_extra=FONT_CSS.get(lang, ""), crumb=_crumb([(d, None), ("support", None)]))


def build():
    out = {}
    for lang, t in LANGS.items():
        for make in (_policy, _support):
            path, html = make(lang, t)
            out[path] = html
    return out
