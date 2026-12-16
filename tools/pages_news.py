"""お知らせ /news/ と、トップの NEWS 欄で使う一覧づくり。
データは apps.json の devlog（アプリの更新）と stickers.json の release_date（スタンプの発売）。新しい順。"""
from __future__ import annotations

import datetime
import json
from html import escape as e

import parts
from content import today_jst
from lib import breadcrumb, page
from site_parts import DATA


LABEL = "つくったもの"   # お知らせの種類（サイトのメニュー名と同じ）


def news_items(apps: list[dict], stickers: list[dict]) -> list[dict]:
    """{date, label, note, href} の新しい順。日付が無い・未来の項目は載せない。
    同じ日付なら、スタンプ（先に入れる）→アプリの更新の順（sort は安定ソート）。"""
    today = today_jst().isoformat()
    items = []
    for s in stickers:
        if not s.get("release_date"):
            continue
        if s.get("region"):   # 海外限定版は、買える場所を前に出し、日本では買えないことを注記に残す
            nm = parts.REGIONS[s["region"]]["name"]
            note = f'LINEスタンプ「{s["name"]}」を{nm}のLINEで発売（{s["count"]}個入り。{nm}のみ・日本では購入できません）'
        else:
            note = f'LINEスタンプ「{s["name"]}」を発売（{s["count"]}個入り）'
        items.append({"date": s["release_date"], "label": LABEL, "note": note, "href": f"/stickers/{s['slug']}/"})
    for a in apps:
        for d in a.get("devlog", []):
            if d.get("date"):
                items.append({"date": d["date"], "label": LABEL,
                              "note": f'アプリ「{a["name"]}」{d["version"]}：{d["note"]}', "href": f'/apps/{a["slug"]}/'})
    items = [i for i in items if i["date"] <= today]
    items.sort(key=lambda i: i["date"], reverse=True)
    return items


def news_strip(items: list[dict], today, *, days: int = 14, limit: int = 3) -> str:
    """トップの紹介文の下に出す「新着の帯」。直近 days 日以内（境界を含む）の新作を新しい順に最大 limit 行。0件なら空文字。"""
    since = (today - datetime.timedelta(days=days)).isoformat()
    rows = [i for i in items if i["date"] >= since][:limit]   # items は新しい順（同日はスタンプが先）
    if not rows:
        return ""
    lis = "".join(
        f'<li><span class="acard-new top-new-badge">NEW</span><span class="news-k">{e(i["label"])}</span>'
        f'<a class="top-new-link" href="{e(i["href"])}">{e(i["note"])} →</a></li>' for i in rows)
    return f'<section class="top-new" aria-label="新着"><ul class="top-new-list">{lis}</ul></section>'


def news_list(items: list[dict], *, fold: int = 0, uid: str = "news") -> str:
    """fold>0: スマホ(幅640px以下)では先頭 fold 件だけ見せ、残りは「もっと見る」（CSSだけのチェックボックス）で開く。
    PCでは全件を今までどおり見せる（チェックボックスとボタンはCSSで隠す）。"""
    rows = "".join(
        f'<li class="news-item{" nx" if fold and n >= fold else ""}"><time class="news-d" datetime="{e(i["date"])}">{e(i["date"].replace("-", "."))}</time>'
        f'<span class="news-k">{e(i["label"])}</span><a class="news-t" href="{e(i["href"])}">{e(i["note"])}</a></li>'
        for n, i in enumerate(items))
    ul = f'<ul class="news-list">{rows}</ul>'
    if not fold or len(items) <= fold:
        return ul
    return (f'<div class="news-fold"><input type="checkbox" class="nm-chk" id="nm-{e(uid)}" aria-label="お知らせをすべて表示">'
            f'{ul}<label class="nm-btn" for="nm-{e(uid)}"><span class="nm-open">もっと見る（残り{len(items) - fold}件）</span>'
            f'<span class="nm-close">閉じる</span></label></div>')


def load_data(apps=None, stickers=None) -> tuple[list[dict], list[dict]]:
    if apps is None:
        apps = json.loads((DATA / "apps.json").read_text(encoding="utf-8"))
    if stickers is None:
        stickers = parts.load_stickers()   # 公開中（visible）のスタンプだけ
    return apps, stickers


def build(*, apps: list[dict] | None = None, stickers: list[dict] | None = None) -> dict[str, str]:
    apps, stickers = load_data(apps, stickers)
    items = news_items(apps, stickers)
    inner = news_list(items, fold=5) if items else '<p class="muted">お知らせは、まだありません。</p>'
    body = (f'<section class="blk"><div class="tag">NEWS</div><h1 class="hh">お知らせ</h1>'
            f'<p class="muted">アプリの更新と、LINEスタンプの発売を、新しい順に。</p>{inner}</section>')
    return {"/news/": page(title="お知らせ", path="/news/", body=body, crumb=breadcrumb(("お知らせ", None)),
                           desc="LUBITA WORKSのお知らせ。アプリの更新とLINEスタンプの発売を、新しい順に並べています。")}
