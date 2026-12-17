"""新サイトの共通部品（記事カード・記事末の3点セット・アプリカード）と企画/ピックアップのデータ。
ページは作らない。HTML文字列を返す関数とJSONローダーだけ。"""
from __future__ import annotations

import datetime
import json
from dataclasses import dataclass
from html import escape as e
from pathlib import Path

from content import Article, today_jst
from lib import MAIL, SITE, X_URL, has_asset, icon_src, sticker_thumb

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "data"
NEW_DAYS = 3


@dataclass(frozen=True)
class Program:
    slug: str
    name: str
    lead: str
    banner: str
    order: int
    tags: tuple[str, ...]
    subtitle: str = ""   # 見出しの2行目（小さい文字）。任意
    tag_thumbs: tuple[tuple[str, str], ...] = ()   # タグ→新着カード用の画像（記事に thumb が無いときの既定）。任意
    tag_keys: tuple[tuple[str, str], ...] = ()   # タグ→URL用の英数字キー（/series/<企画>/tag/<キー>/）。無いタグは一覧ページを作らない。任意
    per_page: int = 0   # 一覧の1ページの件数。0は既定（行の一覧20・カード12）


def load_programs(path: Path | None = None) -> list[Program]:
    path = path or DATA / "programs.json"
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
        progs = [Program(r["slug"], r["name"], r["lead"], r["banner"], int(r["order"]), tuple(r["tags"]), str(r.get("subtitle", "")), tuple((str(k), str(v)) for k, v in (r.get("tag_thumbs") or {}).items()),
                         tuple((str(k), str(v)) for k, v in (r.get("tag_keys") or {}).items()), int(r.get("per_page", 0))) for r in rows]
    except (KeyError, TypeError, ValueError) as ex:
        raise ValueError(f"{path.name}: {ex!r}") from None
    return sorted(progs, key=lambda p: p.order)


def load_pickup(path: Path | None = None, root: Path | None = None, today: datetime.date | None = None) -> dict:
    """tools/data/pickup.json（編集部が管理するトップの大バナー設定）を検証して返す。
    スライドの `from`（YYYY-MM-DD・任意）が today より先なら、そのスライドはまだ出さない（予約公開の記事の入口用）。
    画像は公開側（本リポジトリ）か、原稿リポジトリのどちらかにあればよい（原稿側の画像はビルド時に公開側へコピーされる）。"""
    root = Path(root or ROOT)
    today = today or today_jst()
    if path is None and root.resolve() != ROOT.resolve():
        # テスト用の一時フォルダなど: そのフォルダに設定があれば使い、無ければスライドなし
        own = root / "tools" / "data" / "pickup.json"
        if not own.is_file():
            return {"autoplay": True, "interval_seconds": 6, "slides": []}
        path = own
    path = Path(path or DATA / "pickup.json")

    def bad(msg: str):
        return ValueError(f"{path.name}: {msg}")
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as ex:
        raise bad(f"JSONが読めません ({ex})") from None
    if not isinstance(d, dict) or not isinstance(d.get("autoplay"), bool):
        raise bad("autoplay は true/false にしてください")
    iv = d.get("interval_seconds")
    if isinstance(iv, bool) or not isinstance(iv, int) or not 3 <= iv <= 30:
        raise bad("interval_seconds は3〜30の整数にしてください")
    if not isinstance(d.get("slides"), list):
        raise bad("slides は配列にしてください")
    from content import content_root
    croot = content_root(root)
    shown = []
    for i, s in enumerate(d["slides"], 1):
        if not isinstance(s, dict):
            raise bad(f"slides[{i}] がオブジェクトではありません")
        img, href, alt = s.get("image"), s.get("href"), s.get("alt")
        start = None
        if "from" in s:
            try:
                start = datetime.date.fromisoformat(str(s["from"]))
            except ValueError:
                raise bad(f"slides[{i}] の from は YYYY-MM-DD にしてください: {s['from']!r}") from None
        waiting = start is not None and start > today
        if not isinstance(img, str):
            raise bad(f"slides[{i}] の image が見つかりません: {img}")
        if not waiting and not any((r / img.lstrip("/")).is_file() for r in (root, croot)):
            raise bad(f"slides[{i}] の image が見つかりません: {img}")
        if not isinstance(href, str) or not (href.startswith("/") or href.startswith("https://")):
            raise bad(f"slides[{i}] の href は / か https:// で始めてください")
        if not isinstance(alt, str) or not alt.strip():
            raise bad(f"slides[{i}] の alt が空です")
        for key, limit in (("title", 40), ("subtitle", 60)):   # 画像に重ねる題・副題（任意）
            v = s.get(key)
            if key in s and (not isinstance(v, str) or not v.strip() or len(v) > limit):
                raise bad(f"slides[{i}] の {key} は1〜{limit}字の文字列にしてください")
        if "subtitle" in s and "title" not in s:
            raise bad(f"slides[{i}] は subtitle だけでは使えません（title も入れてください）")
        if not waiting:
            shown.append(s)
    d["slides"] = shown
    return d


def load_works_order(path: Path | None = None, apps: list[dict] | None = None,
                     stickers: list[dict] | None = None) -> dict[str, list[str]]:
    """tools/data/works_order.json（つくったもの・スタンプ一覧の並び順）。_ で始まるキーは読み飛ばす。
    apps / stickers には「存在するもの全部」（非公開含む）を渡す。省略時は apps.json / stickers.json から読む。
    書かれた slug が存在しなければ、ファイル名つきの ValueError。"""
    path = Path(path or DATA / "works_order.json")

    def bad(msg: str):
        return ValueError(f"{path.name}: {msg}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as ex:
        raise bad(f"JSONが読めません ({ex})") from None
    if not isinstance(raw, dict):
        raise bad("オブジェクトにしてください")
    if apps is None:
        apps = json.loads((DATA / "apps.json").read_text(encoding="utf-8"))
    if stickers is None:
        stickers = json.loads((DATA / "stickers.json").read_text(encoding="utf-8"))
    known = {"stickers": {x["slug"] for x in stickers}, "apps": {x["slug"] for x in apps}}
    out: dict[str, list[str]] = {}
    for key in ("stickers", "apps"):
        slugs = raw.get(key, [])
        if not isinstance(slugs, list) or not all(isinstance(s, str) for s in slugs):
            raise bad(f"{key} は slug の配列にしてください")
        for s in slugs:
            if s not in known[key]:
                raise bad(f"{key} に存在しない slug があります: {s}")
        out[key] = slugs
    return out


def apply_order(items: list[dict], slugs: list[str]) -> list[dict]:
    """書かれた順に先頭へ。書かれていないものは、元の順（新しい順）のまま最後に付ける。"""
    by = {x["slug"]: x for x in items}
    first = [by[s] for s in dict.fromkeys(slugs) if s in by]
    return first + [x for x in items if x["slug"] not in set(slugs)]


def home_href(a: Article) -> str:
    if a.section == "series":
        if not a.program:
            raise ValueError(f"連載の記事 {a.slug} が企画のフォルダ(content/series/<企画>/)に入っていません")
        return f"/series/{a.program}/{a.slug}/"
    return f"/{a.section}/{a.slug}/"


def _ymd(d: datetime.date) -> str:
    return d.strftime("%Y.%m.%d")


def _tag_thumb(a: Article) -> str | None:
    """記事に画像が無いとき、企画のタグ別画像（programs.json の tag_thumbs）を、記事の最初に合うタグから選ぶ。画像ファイルが無ければ使わない。"""
    if not a.program or not a.tags:
        return None
    p = next((x for x in load_programs() if x.slug == a.program), None)
    if p is None or not p.tag_thumbs:
        return None
    by = dict(p.tag_thumbs)
    for t in a.tags:
        if t in by and has_asset(by[t]):
            return by[t]
    return None


def article_card(a: Article, today: datetime.date | None = None, label: str | None = None) -> str:
    today = today or today_jst()
    days = (today - a.date).days
    badge = '<span class="acard-new">NEW</span>' if 0 <= days <= NEW_DAYS else ""
    img = a.image or a.thumb or _tag_thumb(a)
    if img:
        thumb = f'<img src="{e(img)}" alt="" width="640" height="360" loading="lazy">'
    else:
        thumb = '<span class="acard-ph" aria-hidden="true"></span>'
    date = f'<time class="acard-date" datetime="{a.date.isoformat()}">{_ymd(a.date)}</time>'
    if label:   # 企画名つき（トップの連載欄）: NEW・企画名・日付の順
        meta = f'{badge}<span class="acard-prog">{e(label)}</span>{date}'
    else:
        meta = f'{date}{badge}'
    return (f'<a class="acard" href="{e(home_href(a))}"><span class="acard-img">{thumb}</span>'
            f'<span class="acard-meta">{meta}</span>'
            f'<span class="acard-title">{e(a.title)}</span></a>')


def app_card(app_slug: str, apps: list[dict] | None = None) -> str:
    if apps is None:
        apps = json.loads((DATA / "apps.json").read_text(encoding="utf-8"))
    a = next((x for x in apps if x["slug"] == app_slug), None)
    if a is None:
        raise ValueError(f"apps.json に {app_slug!r} がありません")
    # ストアへは計測つきの /go/<slug>/ios/ を使う（アプリ詳細ページと同じ。Androidがあるときだけ併記）
    btns = f'<a class="btn" href="/go/{e(a["slug"])}/ios/">App Store</a>'
    if a.get("play_pkg"):
        btns += f'<a class="btn line" href="/go/{e(a["slug"])}/android/">Google Play</a>'
    return (f'<div class="app-card"><a class="app-card-ic" href="/apps/{e(a["slug"])}/">'
            f'<img src="{icon_src(a["slug"])}" alt="" width="64" height="64" loading="lazy"></a>'
            f'<div class="app-card-tx"><b>{e(a["name"])}</b><span>{e(a["tagline"])}</span>'
            f'<div class="app-card-btn">{btns}</div></div></div>')


def sticker_card(slug: str, stickers: list[dict] | None = None) -> str:
    if stickers is None:
        stickers = json.loads((DATA / "stickers.json").read_text(encoding="utf-8"))
    s = next((x for x in stickers if x["slug"] == slug), None)
    if s is None:
        raise ValueError(f"stickers.json に {slug!r} がありません")
    btns = f'<a class="btn" href="/stickers/{e(s["slug"])}/">くわしく見る</a>'
    if s.get("line_url"):
        btns += f'<a class="btn line" href="{e(s["line_url"])}" rel="noopener">LINEストア</a>'
    return (f'<div class="app-card sticker-card"><a class="app-card-ic" href="/stickers/{e(s["slug"])}/">'
            f'<img src="{e(sticker_thumb(s["slug"]))}" alt="" width="64" height="64" loading="lazy"></a>'
            f'<div class="app-card-tx"><b>{e(s["name"])}</b><span>LINEスタンプ　{s["count"]}個　{s["price"]}円</span>'
            f'<div class="app-card-btn">{btns}</div></div></div>')


PREV_LABEL = {"column": "昨日のコラム", "series": "前の話", "cut": "昨日の1カット"}
X_ICON = ('<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">'
          '<path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>')

# 外部読み込み・eval・インラインのイベント属性なし（ボタンのdata属性をaddEventListenerで結線）。サイトはCSP未設定
SHARE_JS = ("<script>(function(){var b=document.querySelectorAll('.share-btn');b.forEach(function(el){"
            "el.addEventListener('click',function(){var u=el.getAttribute('data-url'),t=el.getAttribute('data-title');"
            "if(navigator.share){navigator.share({title:t,url:u}).catch(function(){});return}"
            "var done=function(){el.textContent='URLをコピーしました'};"
            "if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(u).then(done,function(){window.prompt('URLをコピーしてください',u)})}"
            "else{window.prompt('URLをコピーしてください',u)}})})})();</script>")


def article_footer(a: Article, prev: Article | None = None) -> str:
    """記事末の3点セット（昨日のコラム／前の話・おたより・X・共有）。app指定があればアプリカードを足す。"""
    url = SITE + home_href(a)
    items = []
    if prev is not None:
        label = PREV_LABEL[a.section]
        items.append(f'<a class="afoot-prev" href="{e(home_href(prev))}"><small>{label}</small>{e(prev.title)}</a>')
    items.append(f'<a class="afoot-mail" href="mailto:{MAIL}">おたよりを送る</a>')
    items.append(f'<a class="afoot-x" href="{X_URL}" aria-label="X（旧Twitter）で@LUBITAWORKSを見る" rel="noopener">{X_ICON}</a>')
    items.append(f'<button type="button" class="share-btn" data-url="{e(url)}" data-title="{e(a.title)}">共有する</button>')
    card = (app_card(a.app) if a.app else "") + (sticker_card(a.sticker) if a.sticker else "")
    return f'<aside class="afoot">{card}<div class="afoot-row">{"".join(items)}</div></aside>{SHARE_JS}'


def recent_columns(articles: list[Article], exclude: Article | None = None, limit: int = 3) -> list[Article]:
    """公開済みのコラムを新しい順に limit 件（exclude は除く）。articles は load_articles の結果（未来日付は入っていない）。"""
    return [a for a in articles if a.section == "column" and a is not exclude][:limit]


def reads_list(items: list[Article]) -> str:
    """読みものの短い一覧（日付＋題名の1行ずつ）。画像は出さない（軽く、静かに）。"""
    lis = "".join(f'<li><a href="{e(home_href(a))}"><time datetime="{a.date.isoformat()}">{_ymd(a.date)}</time>'
                  f'<span>{e(a.title)}</span></a></li>' for a in items)
    return f'<ul class="reads">{lis}</ul>' if lis else ""


def more_block(heading: str, inner: str, label: str | None = None) -> str:
    """記事・詳細ページの末尾に静かに置く「ほかの読みもの」枠。inner が空なら何も出さない。"""
    if not inner:
        return ""
    return f'<aside class="rd-more" aria-label="{e(label or heading)}"><h2 class="rd-h">{e(heading)}</h2>{inner}</aside>'


MORE_LINKS = '<p class="rd-links"><a href="/series/">連載を読む</a><a href="/cut/">今日の1カットを見る</a></p>'


def article_jsonld(a: Article, image: str | None = None) -> str:
    """記事ページの構造化データ（Article）。検索結果での扱いを助ける。画像は絶対URLにする。"""
    d = {"@context": "https://schema.org", "@type": "Article", "headline": a.title, "datePublished": a.date.isoformat(),
         "mainEntityOfPage": SITE + home_href(a), "inLanguage": "ja",
         "author": {"@type": "Organization", "name": "LUBITA WORKS"},
         "publisher": {"@type": "Organization", "name": "LUBITA WORKS", "url": SITE + "/"}}
    img = a.image or image
    if img:
        d["image"] = SITE + img
    raw = json.dumps(d, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")   # </script> で抜けられないように
    return '<script type="application/ld+json">' + raw + "</script>\n"


def site_blurb() -> str:
    """記事の末尾に置く、サイトの紹介と追いかける入口（検索から来た人が、サイトの全体に気づけるように）。"""
    return ('<aside class="site-blurb" aria-label="このサイトについて"><p><b>LUBITA WORKS</b>は、コラム・連載・今日の1カットを毎日届ける、'
            '読みもののサイトです。アプリやLINEスタンプもつくっています。</p>'
            f'<p class="sb-links"><a href="/">トップへ</a><a href="{X_URL}" rel="noopener">Xで更新を見る</a><a href="/feed.xml">RSS</a></p></aside>')


def others_block(heading: str, items: list[Article], limit: int = 3) -> str:
    """連載・1カットの記事末の「ほかの読みもの」。items は新しい順の候補（自分は除いて渡す）。0件なら何も出さない。"""
    return more_block(heading, reads_list(items[:limit]), "ほかの読みもの")


def todays_cut(articles: list[Article], today: datetime.date | None = None) -> Article | None:
    """今日の1カット: 公開日が今日の cut があればそれ、無ければ直近の公開済み。1本も無ければ None。
    権利の確認状況は扱わない（編集部の内部表にだけある）。"""
    today = today or today_jst()
    cuts = [a for a in articles if a.section == "cut" and a.date <= today]
    if not cuts:
        return None
    return max(cuts, key=lambda a: (a.date, a.slug))


def app_tile(a: dict, size: int = 44) -> str:
    """アプリ1枚のタイル（アイコン・名前・一言・黒い App Store / Google Play ボタン）。トップと /works/ で共通。ストアへは計測つきの /go/<slug>/ の仕組み。"""
    s = e(a["slug"])
    btns = f'<a href="/go/{s}/ios/">App Store</a>'
    if a.get("play_pkg"):
        btns += f'<a href="/go/{s}/android/">Google Play</a>'
    return (f'<div class="top-app"><a class="top-app-ic" href="/apps/{s}/">'
            f'<img src="{icon_src(s)}" alt="" width="{size}" height="{size}" loading="lazy"></a>'
            f'<a class="top-app-nm" href="/apps/{s}/">{e(a["name"])}</a><span class="top-app-tg">{e(a["tagline"])}</span>'
            f'<div class="top-app-btn">{btns}</div></div>')
