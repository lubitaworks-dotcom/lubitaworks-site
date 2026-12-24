"""運営について /company/。会社概要（company.json・空欄の行は出さない）・事業内容・お仕事・取材・画像と引用・このサイトについて。
元は旧 /about/ の本文（事業内容・画像と文章・リンク・免責・アクセス解析・フォント・商標）。"""
from __future__ import annotations

import json
from html import escape as e
from pathlib import Path

from lib import MAIL, SNS, analytics_token, breadcrumb, page

DATA = Path(__file__).resolve().parent / "data"

# 会社概要の行（company.json のキー, 表示名）。値が空の行は出さない（田代さんの確認が済むまで載せない項目がある）
ROWS = [("brand", "屋号"), ("operator", "運営者"), ("address", "所在地"), ("base", "拠点"),
        ("contact", "連絡先"), ("since", "開始")]

# アクセス解析を入れたときだけ表示する説明。Cloudflare公式FAQで確認できた範囲だけを書く
# （「Cookieを使わない」「個人を特定しない」等は、公式の記載を確認できていないので書かない）。
ANALYTICS = """
    <h3>アクセス解析について</h3>
    <ul>
      <li>このサイトでは、閲覧数などの傾向を把握するために、Cloudflare Web Analytics でアクセス状況を集計しています。ページの閲覧数、流入元、国、端末の種類などを、サイト全体の集計として見ています。</li>
      <li>解析のために、お使いのブラウザは Cloudflare のサーバー（static.cloudflareinsights.com、cloudflareinsights.com）と通信します。</li>
      <li>Cloudflare は、Web Analytics について「個々の訪問者を追跡しない」と説明しています（Cloudflare ダッシュボードの表示）。当サイトでも、広告やプロフィール作成のための追跡は行っていません。</li>
    </ul>
"""

TOC = [("overview", "会社概要"), ("business", "事業内容"), ("work", "お仕事のご依頼"),
       ("press", "取材・掲載のご依頼"), ("usage", "画像・引用・リンクについて"), ("site", "このサイトについて")]


def load_company(path: Path | None = None) -> dict[str, str]:
    path = Path(path or DATA / "company.json")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {k: str(raw.get(k, "") or "").strip() for k, _ in ROWS}
    except (ValueError, AttributeError) as ex:
        raise ValueError(f"{path.name}: {ex!r}") from None


def _value(key: str, v: str) -> str:
    if key == "contact" and "@" in v:
        return f'<a href="mailto:{e(v)}">{e(v)}</a>'
    return e(v)


def build(company_path: Path | None = None) -> dict[str, str]:
    c = load_company(company_path)
    rows = "".join(f"<tr><th scope=\"row\">{label}</th><td>{_value(k, c[k])}</td></tr>"
                   for k, label in ROWS if c[k])
    rows += "".join(f'<tr><th scope="row">公式{name}</th><td><a href="{url}">@lubitaworks</a></td></tr>'
                    for name, url, _ in SNS)
    rows += ('<tr><th scope="row">販売業者の表示</th><td><a href="/tokushoho/">特定商取引法に基づく表記</a></td></tr>')
    toc = "".join(f'<a class="toc-btn" href="#{i}">{e(t)}</a>' for i, t in TOC)
    analytics = ANALYTICS if analytics_token() else ""
    body = f"""<section class="blk company" style="padding-top:8px">
  <div class="tag">COMPANY</div>
  <h1 class="hh">運営について</h1>
  <nav class="toc" aria-label="このページの目次">{toc}</nav>

  <div class="about">
    <h2 id="overview">会社概要</h2>
    <table class="co-table"><tbody>{rows}</tbody></table>

    <h2 id="business">事業内容</h2>
    <ul>
      <li>映像制作：テレビ番組の制作（企画から編集まで）と、企業の公式SNS向けショート動画の制作。AIツールも取り入れた映像編集にも取り組んでいます。</li>
      <li>アプリ開発・LINEスタンプ制作：暮らしにそっと寄りそう小さなアプリと、LINEスタンプをつくっています。</li>
      <li>読みもの・サイト運営：コラムや連載、映画のひとこと紹介など、毎日の読みものを、このサイトでお届けしています。</li>
    </ul>

    <h2 id="work">お仕事のご依頼</h2>
    <ul>
      <li>鹿児島を拠点に、全国のご依頼に対応しています。映像制作のご相談・お見積りは、<a href="mailto:{MAIL}">{MAIL}</a> までお気軽にご連絡ください。</li>
    </ul>

    <h2 id="press">取材・掲載のご依頼</h2>
    <ul>
      <li>アプリやサイトの取材・ご紹介をご希望の方は、<a href="mailto:{MAIL}">{MAIL}</a> までメールでご連絡ください。</li>
    </ul>

    <h2 id="usage">画像・引用・リンクについて</h2>
    <h3>このサイトの画像・文章について</h3>
    <ul>
      <li>アプリのアイコン・画面写真は、LUBITA WORKS が制作したものです。</li>
      <li>「ルビタ」のドット絵は、LUBITA WORKS が制作したオリジナルキャラクターです。</li>
      <li>画像・文章の無断での転載・再配布はご遠慮ください。</li>
      <li>画像・文章の引用や、SNS・ブログでのご紹介は歓迎です。出典として、サイト名またはURLを添えてください。</li>
    </ul>

    <h3>リンクについて</h3>
    <ul>
      <li>このサイトへのリンクは、自由にどうぞ。ご連絡は不要です。</li>
    </ul>

    <h2 id="site">このサイトについて</h2>
    <h3>免責</h3>
    <ul>
      <li>掲載している情報は、できる限り正確を心がけていますが、内容を保証するものではありません。アプリの機能・価格・対応状況は、変更されることがあります。最新の情報は、各ストアのページをご確認ください。</li>
      <li>アプリの利用に関する詳細は、各アプリのプライバシーポリシーをご覧ください（<a href="/support/">サポート</a>からご確認いただけます）。</li>
    </ul>

{analytics}
    <h3>使用しているフォント</h3>
    <ul>
      <li>Archivo Black、Noto Sans JP、Noto Sans（いずれも SIL Open Font License 1.1）。ライセンス文は <a href="/assets/fonts/OFL.txt">OFL.txt</a> をご覧ください。</li>
    </ul>

    <h3>商標</h3>
    <ul>
      <li>App Store は Apple Inc. のサービスマークです。Google Play は Google LLC の商標です。X は X Corp. の商標です。</li>
    </ul>

    <h3>関連ページ</h3>
    <ul>
      <li><a href="/tokushoho/">特定商取引法に基づく表記</a></li>
      <li><a href="/support/#privacy">プライバシーポリシー</a>・<a href="/support/">アプリのサポート</a></li>
    </ul>
  </div>
</section>"""
    return {"/company/": page(title="運営について", path="/company/", body=body, crumb=breadcrumb(("運営について", None)),
                              desc="LUBITA WORKS（映像制作・アプリ開発・LINEスタンプ・サイト運営）の会社概要、事業内容、お仕事・取材のご依頼、画像・引用・リンクについて。")}
