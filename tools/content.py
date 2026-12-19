"""記事(content/以下のmd)の読み込みと予約公開。標準ライブラリのみ。"""
from __future__ import annotations

import datetime
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONTENT_REPO = Path("C:/dev/lubita-content")
# 原稿リポジトリから公開側へコピーしてよい画像のパス（記事画像の置き場だけ。css・fonts・og.png 等の既存アセットは含まない）
COPYABLE_IMAGE_RE = re.compile(r"/assets/img/(column|cut|series)/([A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.[A-Za-z0-9]+")
# 原稿は非公開リポジトリ(lubita-content)にだけ置く。公開側に追跡されていたら本番前に止める対象。
# 記事画像は公開済みのものだけが自動でコピーされ公開側に入るので、画像は「サンプル画像」だけを対象にする
MANUSCRIPT_PREFIXES = ("content/", "assets/img/column/sample.", "assets/img/cut/sample.", "assets/img/series/sample.")

JST = datetime.timezone(datetime.timedelta(hours=9))
SECTIONS = ("column", "series", "cut")
SLUG_RE = re.compile(r"[a-z0-9-]+")
# 権利に関するキーは、全section・全日付で frontmatter に書けない（編集部の内部表にだけ書く）
DENY_KEYS = ("rights", "right", "copyright", "cleared", "clear", "license", "licence", "still_ok", "権利", "著作", "確認済")
KNOWN = {"title", "date", "kind", "image", "summary", "episode", "tags", "app", "sticker", "thumb"}


@dataclass(frozen=True)
class Article:
    section: str
    program: str | None
    slug: str
    title: str
    date: datetime.date
    kind: str
    body: str
    image: str | None = None
    summary: str = ""
    episode: int | None = None
    tags: tuple[str, ...] = ()
    app: str | None = None
    sticker: str | None = None   # 記事末に出すLINEスタンプのカード（stickers.json の slug）
    thumb: str | None = None     # 新着カード用のサムネイル（記事ページには出さない。無ければ企画のタグ別画像）
    meta: dict[str, str] = field(default_factory=dict)


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("frontmatter(---)がありません")
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            break
    else:
        raise ValueError("frontmatterが閉じられていません")
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise ValueError(f"frontmatterの行が読めません: {line!r}")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":   # YAML風の引用符つきの書き方を許す
            value = value[1:-1]
        meta[key.strip()] = value
    return meta, "\n".join(lines[end + 1:])


def today_jst() -> datetime.date:
    env = os.environ.get("LUBITA_TODAY")
    if env:
        return datetime.date.fromisoformat(env)
    return datetime.datetime.now(JST).date()


def publish_date_jst() -> datetime.date:
    """記事を出すかどうかを決める基準日。通常は今日（today_jst）。
    環境変数 LUBITA_PUBLISH_UNTIL（YYYY-MM-DD）があれば max(今日, その日)＝プレオープン用に、その日付までの記事を先に出す。
    指定日を過ぎれば今日が基準に戻るので、外し忘れても自然に失効する。日めくり・NEWなど「実際の今日」の表示は today_jst のまま。"""
    today = today_jst()
    env = (os.environ.get("LUBITA_PUBLISH_UNTIL") or "").strip()
    if not env:
        return today
    try:
        until = datetime.date.fromisoformat(env)
    except ValueError as e:
        raise ValueError(f"環境変数 LUBITA_PUBLISH_UNTIL は YYYY-MM-DD で書いてください: {env!r}") from e
    return max(today, until)


def content_root(root: Path) -> Path:
    """原稿(content/・記事画像)を読む場所。本リポジトリ(REPO_ROOT)のときだけ、環境変数 LUBITA_CONTENT、
    無ければ C:/dev/lubita-content（あれば）、さらに無ければ本リポジトリ直下。それ以外のroot（テスト用の一時フォルダ等）はそのまま。"""
    root = Path(root)
    if root.resolve() != REPO_ROOT.resolve():
        return root
    env = os.environ.get("LUBITA_CONTENT")
    if env:
        if not Path(env).is_dir():
            raise ValueError(f"環境変数 LUBITA_CONTENT が指すフォルダがありません: {env}")
        return Path(env)
    return DEFAULT_CONTENT_REPO if DEFAULT_CONTENT_REPO.is_dir() else root


def tracked_manuscripts(paths) -> list[str]:
    """git で追跡されているパスのうち、原稿・記事画像（公開リポジトリに置いてはいけないもの）。"""
    return [p for p in paths if p.startswith(MANUSCRIPT_PREFIXES)]


def resolve_in_root(root: Path, rel: str) -> Path:
    """サイト内パス(/assets/..)をrootの下の実ファイルに解決する。外・不在はValueError。"""
    if not rel.startswith("/assets/"):
        raise ValueError(f"画像は /assets/ の下だけ指定できます: {rel}")
    croot = content_root(root)
    for r in dict.fromkeys([croot, Path(root)]):   # 原稿側 → 公開側の順に探す
        base = r.resolve()
        target = (base / rel.lstrip("/")).resolve()
        if not target.is_relative_to(base):
            raise ValueError(f"image がサイトのルート外を指しています: {rel}")
        if target.is_file():
            return target
    raise ValueError(f"image が見つかりません: {rel}")


def _load_one(path: Path, root: Path, content_dir: Path) -> Article:
    try:
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from None
    for key in ("title", "date", "kind"):
        if not meta.get(key):
            raise ValueError(f"{path}: 必須項目 {key} がありません")
    try:
        date = datetime.date.fromisoformat(meta["date"])
    except ValueError:
        raise ValueError(f"{path}: date が YYYY-MM-DD ではありません: {meta['date']!r}") from None
    episode = None
    if meta.get("episode"):
        try:
            episode = int(meta["episode"])
        except ValueError:
            raise ValueError(f"{path}: episode が整数ではありません: {meta['episode']!r}") from None
    image = meta.get("image") or None
    if image:
        try:
            resolve_in_root(root, image)
        except ValueError as e:
            raise ValueError(f"{path}: {e}") from None
    thumb = meta.get("thumb") or None
    if thumb:
        try:
            resolve_in_root(root, thumb)
        except ValueError as e:
            raise ValueError(f"{path}: thumb: {e}") from None
    parts = path.relative_to(content_dir).parts
    section = parts[0]
    if len(parts) < 2 or section not in SECTIONS:
        raise ValueError(f"{path}: content/ の直下は {'・'.join(SECTIONS)} のフォルダだけです（{'/'.join(parts)}）")
    if section == "series":
        if len(parts) != 3:
            raise ValueError(f"{path}: 連載の記事は content/series/<企画>/<記事>.md の形に置いてください")
    elif len(parts) != 2:
        raise ValueError(f"{path}: {section} の記事は content/{section}/ の直下に置いてください（サブフォルダ不可）")
    if not SLUG_RE.fullmatch(path.stem):
        raise ValueError(f"{path}: ファイル名(slug)は半角の小文字英数字とハイフンだけにしてください: {path.stem!r}")
    program = parts[1] if section == "series" else None
    for k in meta:
        if any(d in k.lower() for d in DENY_KEYS):
            raise ValueError(f"{path}: 権利に関する項目 {k!r} は frontmatter に書けません（編集部の内部表にだけ書く）")
    tags = tuple(t.strip() for t in meta.get("tags", "").split(",") if t.strip())
    return Article(
        section=section, program=program, slug=path.stem, title=meta["title"],
        date=date, kind=meta["kind"], body=body, image=image,
        summary=meta.get("summary", ""), episode=episode, tags=tags,
        app=meta.get("app") or None, sticker=meta.get("sticker") or None, thumb=meta.get("thumb") or None,
        meta={k: v for k, v in meta.items() if k not in KNOWN},
    )


def check_duplicates(arts: list[Article]) -> None:
    seen: dict[tuple, Article] = {}
    for a in arts:
        key = (a.section, a.program, a.slug)
        if key in seen:
            raise ValueError(f"同じURLの記事が2つあります: {'/'.join(str(k) for k in key if k)}")
        seen[key] = a


def check_article(a: Article, known_apps: set[str] | None = None, known_stickers: set[str] | None = None) -> None:
    """記事1本の内容検査（日付に関係なく全記事に効く）。1カットの必須項目、app の存在、脚本への app 指定。"""
    where = f"content/{a.section}/{(a.program + '/') if a.program else ''}{a.slug}.md"
    if a.section == "cut":
        for key, label in (("film", "作品名"), ("year", "公開年"), ("director", "監督")):
            if not a.meta.get(key, "").strip():
                raise ValueError(f"{where}: 今日の1カットには {key}（{label}）が必要です")
        if not re.fullmatch(r"\d{4}", a.meta["year"].strip()):
            raise ValueError(f"{where}: year は西暦4桁の数字にしてください: {a.meta['year']!r}")
    if a.kind == "script" and a.app:
        raise ValueError(f"{where}: 脚本(script)には app を指定できません")
    if a.app and known_apps is not None and a.app not in known_apps:
        raise ValueError(f"{where}: app {a.app!r} が apps.json にありません")
    if a.sticker and known_stickers is not None and a.sticker not in known_stickers:
        raise ValueError(f"{where}: sticker {a.sticker!r} が stickers.json にありません")
    if a.kind == "script" and a.sticker:
        raise ValueError(f"{where}: 脚本(script)には sticker を指定できません")


def load_articles(root: Path, today: datetime.date | None = None) -> list[Article]:
    root = Path(root)
    today = today or publish_date_jst()
    content_dir = content_root(root) / "content"
    arts = [_load_one(p, root, content_dir) for p in sorted(content_dir.rglob("*.md"))]
    check_duplicates(arts)
    arts = [a for a in arts if a.date <= today]
    arts.sort(key=lambda a: a.slug)
    arts.sort(key=lambda a: a.date, reverse=True)
    return arts


@dataclass(frozen=True)
class Upcoming:
    """予約公開（未来日付）の連載の話。公開予定の表示専用。タイトル・本文・slug・画像は持たない。"""
    program: str | None
    season: str | None
    episode: int | None
    date: datetime.date


def load_upcoming(root: Path, today: datetime.date | None = None) -> list[Upcoming]:
    """連載(content/series/)の未来日付の話を、公開予定日の情報だけにして返す（検証は load_articles と同じ）。"""
    root = Path(root)
    today = today or publish_date_jst()
    content_dir = content_root(root) / "content"
    out = []
    for p in sorted(content_dir.rglob("*.md")):
        a = _load_one(p, root, content_dir)
        if a.section == "series" and a.date > today:
            out.append(Upcoming(a.program, a.meta.get("season") or None, a.episode, a.date))
    out.sort(key=lambda u: (u.date, u.episode or 0))
    return out


def neighbors(articles: list[Article], a: Article) -> tuple[Article | None, Article | None]:
    def group(x: Article) -> tuple[str, str | None]:
        return (x.section, x.program)
    same = sorted((x for x in articles if group(x) == group(a)), key=lambda x: (x.date, x.slug))
    i = same.index(a)
    return (same[i - 1] if i > 0 else None, same[i + 1] if i + 1 < len(same) else None)
