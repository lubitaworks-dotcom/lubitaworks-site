"""LINEスタンプ: /stickers/。データは tools/data/stickers.json（visible のものだけ載せる）。"""
import json
from html import escape as e

import parts
from lib import breadcrumb, has_asset, page, sticker_thumb
from site_parts import DATA, apply_order, load_works_order, more_block

AUTHOR = "https://line.me/S/shop/sticker/author/6779143"


def _sheet_img(x, h):
    """全個数のシート。スマホ向けの720px版があれば srcset で選ばせる。"""
    s = x["slug"]
    srcset = (f' srcset="/assets/img/stickers/{s}-sheet-720.webp 720w, /assets/img/stickers/{s}-sheet.webp 960w" '
              f'sizes="(max-width: 640px) calc(100vw - 32px), 960px"'
              if has_asset(f"/assets/img/stickers/{s}-sheet-720.webp") else "")
    return (f'<img src="/assets/img/stickers/{s}-sheet.webp"{srcset} alt="{e(x["alt"])}" width="960" height="{h}" loading="lazy">')


def _set(x):
    reg = parts.REGIONS[x["region"]] if x.get("region") else None   # 海外限定版（日本では購入できない）
    if x.get("line_url"):
        label = f'{reg["name"]}のLINEストアで見る' if reg else "LINEストアで見る"
        go = f'<a class="btn" href="{e(x["line_url"])}">&gt; {label}</a>'
        if reg:
            go += f'<p class="muted" style="font-size:14px;margin:8px 0 0">日本から開くと、見られない場合があります。</p>'
    else:
        go = '<span class="muted">LINEストアのリンクは準備中です。</span>'
    price = e(x["price_label"]) if x.get("price_label") else f'¥{x["price"]}'
    chips = (f'<span>{"動く " if x.get("animated") else ""}{x["count"]}個</span><span>{price}</span>'
             f'<span>{e(x["chara"])}</span>' + (f'<span>{reg["name"]}限定</span>' if reg else ""))
    # 現地語のスタンプ名（LINEでの登録名）は、あれば日本語名の下に添える（言語を指定して、正しいフォントで表示させる）
    local = (f'\n        <p class="muted" lang="{reg["lang"]}" style="margin:0;font-weight:700">{e(x["name_local"])}</p>'
             if reg and x.get("name_local") else "")
    return f"""  <article class="stk stk-li" id="{x["slug"]}">
    <div class="top">
      <div class="art"><img src="{sticker_thumb(x["slug"])}" alt="{e(x["name"])}のメイン画像" width="240" height="240" loading="lazy"></div>
      <div class="info">
        <h2 class="hh"><span>{parts.nb(x["name"])}{parts.NEWB if parts.is_new(x) else ""}</span></h2>{local}
        <div class="chips dot">{chips}</div>
        <p class="muted" style="margin:0">{e(x["blurb"])}</p>
        <div>{go}</div>
        <a class="muted" style="font-size:14px;font-weight:700" href="/stickers/{x["slug"]}/">詳しく見る &gt;</a>
      </div>
    </div>
    <details class="shbox">
      <summary class="shcap dot"><span class="c">▼ 全{x["count"]}個を見る</span><span class="o">▲ 一覧を閉じる</span></summary>
      <p class="shnote dot">{"一覧は1コマ目です。動きはLINEストアで見られます。" if x.get("animated") else "LINEストアで拡大して見られます。"}</p>
      <div class="sheet">{_sheet_img(x, (240 if x.get("animated") else 208) * ((x["count"] + 3) // 4))}</div>
    </details>
  </article>"""


def _jp_date(d):
    y, m, dd = d.split("-")
    return f"{y}年{int(m)}月{int(dd)}日"


def _others(x, all_sets):
    """同じ種別（日本向け／海外向け）の別のスタンプ3つ（新しい順）。アプリ詳細への1行つき（「つくったものへ」は上のボタン）。"""
    same = [y for y in all_sets if y["slug"] != x["slug"] and bool(y.get("region")) == bool(x.get("region"))][:3]
    lis = "".join(f'<li><a href="/stickers/{y["slug"]}/"><span>{parts.nb(y["name"])}</span></a></li>' for y in same)
    kind = "海外限定版" if x.get("region") else "LINEスタンプ"
    inner = (f'<ul class="reads reads-stk">{lis}</ul>' if lis else "")
    inner += ('<p class="rd-links"><a href="/works/#apps">アプリもつくっています</a></p>')
    return more_block(f"ほかの{kind}", inner, "ほかのスタンプ")


def _detail(x, all_sets=()):
    """個別詳細 /stickers/<slug>/ の本文。一覧（_set）と同じ見た目で、全体シートは最初から開いて見せる。価格は出さない。"""
    reg = parts.REGIONS[x["region"]] if x.get("region") else None
    if x.get("line_url"):
        label = f'{reg["name"]}のLINEストアで見る' if reg else "LINEで見る"
        go = f'<a class="btn" href="{e(x["line_url"])}">&gt; {label}</a>'
        if reg:
            go += '<p class="muted" style="font-size:14px;margin:8px 0 0">日本から開くと、見られない場合があります。</p>'
    else:
        go = '<span class="muted">LINEストアのリンクは準備中です。</span>'
    chips = f'<span>{"動く " if x.get("animated") else ""}{x["count"]}個</span><span>{e(x["chara"])}</span>'
    if reg:
        chips += f'<span>{reg["name"]}限定</span>'
    if x.get("release_date"):
        chips += f'<span>{_jp_date(x["release_date"])} 販売開始</span>'
    local = (f'\n        <p class="muted" lang="{reg["lang"]}" style="margin:0;font-weight:700">{e(x["name_local"])}</p>'
             if reg and x.get("name_local") else "")
    notice = (f'  <p class="muted" style="margin:0">このスタンプは、{reg["name"]}のLINEストアだけで販売しています。<b>日本のLINEストアでは購入できません</b>。</p>\n'
              if reg else "")
    note = "一覧は1コマ目です。動きはLINEストアで見られます。" if x.get("animated") else "LINEストアで拡大して見られます。"
    h = (240 if x.get("animated") else 208) * ((x["count"] + 3) // 4)
    return f"""<section class="blk" style="padding-top:8px">
  <div class="tag">[ 01 ] LINE STICKER</div>
{notice}  <article class="stk" id="{x["slug"]}">
    <div class="top">
      <div class="art"><img src="/assets/img/stickers/{x["slug"]}-main.webp" alt="{e(x["name"])}のメイン画像" width="240" height="240"></div>
      <div class="info">
        <h1 class="hh"><span>{parts.nb(x["name"])}{parts.NEWB if parts.is_new(x) else ""}</span></h1>{local}
        <div class="chips dot">{chips}</div>
        <p class="muted" style="margin:0">{e(x["blurb"])}</p>
        <div>{go}</div>
      </div>
    </div>
    <p class="shcap dot">全{x["count"]}個のスタンプ</p>
    <p class="shnote dot">{note}</p>
    <div class="sheet">{_sheet_img(x, h)}</div>
  </article>
  <div style="display:flex;flex-wrap:wrap;gap:8px 16px"><a class="btn line dot" href="/stickers/">&gt; スタンプ一覧へ</a><a class="btn line dot" href="/works/">&gt; つくったものへ</a></div>
  {_others(x, all_sets)}
</section>"""


def build_details(sets=None):
    """visible な全セット（日本向け・海外限定版）の /stickers/<slug>/。"""
    out = {}
    sets = parts.load_stickers() if sets is None else sets
    for x in sets:
        path = f'/stickers/{x["slug"]}/'
        reg = parts.REGIONS[x["region"]] if x.get("region") else None
        title = f'{x["name"]}（LINEスタンプ）'
        desc = x["blurb"] + (f'（{reg["name"]}のLINEストア限定。日本では購入できません）' if reg else "")
        out[path] = page(title=title, path=path,
                         crumb=breadcrumb(("つくったもの", "/works/"), (x["name"], None)),
                         og_image=f'/assets/img/stickers/{x["slug"]}-main.webp', desc=desc, body=_detail(x, sets))
    return out


def build(order_path=None, all_stickers=None):
    sets = parts.load_stickers()
    if all_stickers is None:
        all_stickers = json.loads((DATA / "stickers.json").read_text(encoding="utf-8"))
    # 並びは works_order.json（書かれた順→書かれていないものは新しい順）。日本向け・海外限定版それぞれに適用される
    sets = apply_order(sets, load_works_order(order_path, stickers=all_stickers)["stickers"])
    jp, overseas = parts.jp_stickers(sets), parts.overseas_stickers(sets)
    # 海外限定版は、日本向けの下に、別の見出しで載せる（日本では購入できないことを明記）
    names = "・".join(dict.fromkeys(parts.REGIONS[x["region"]]["name"] for x in overseas))
    overseas_html = f"""
  <h2 class="hh" id="overseas" style="margin-top:24px">海外限定版（{names}）</h2>
  <p class="muted" style="margin:0">次のスタンプは、{names}のLINEストアだけで販売しています。<b>日本のLINEストアでは購入できません</b>。</p>
{chr(10).join(_set(x) for x in overseas)}""" if overseas else ""
    body = f"""<section class="blk" style="padding-top:8px">
  <div class="tag">[ 01 ] LINE STICKER</div>
{parts.zhead(parts.STICKER_LEAD, "LINEスタンプ", "rubita3d/happy-256.webp", "にっこりするルビタ")}
{parts.sticker_toc(sets)}
{chr(10).join(_set(x) for x in jp)}{overseas_html}
  <div><a class="btn line dot" href="{AUTHOR}">&gt; 作者ページ（LINEストア）</a></div>
  <p class="muted" style="font-size:14px;margin:0">スタンプの絵は、画像生成AIを使って制作しています。価格はLINEストアの表示が優先されます。</p>
</section>"""
    return {**build_details(), "/stickers/": page(title="LINEスタンプ", path="/stickers/", crumb=breadcrumb(("stickers", None)),
                               og_image=(parts.seasonal(sets) or {}).get("og", "/assets/img/og-stickers-2.png"),
                               desc="LUBITA WORKSのLINEスタンプ。ドット絵のモンスターから、色で気分が伝わる丸顔の漢字・オノマトペまで、返事に使えるスタンプを販売中です。", body=body)}
