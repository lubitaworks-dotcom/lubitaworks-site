"""記事(content/以下のmd)の読み込みと予約公開。標準ライブラリのみ。"""
from __future__ import annotations

import datetime
import os
from dataclasses import dataclass, field
from pathlib import Path

JST = datetime.timezone(datetime.timedelta(hours=9))
KNOWN = {"title", "date", "kind", "image", "summary", "episode", "tags", "app"}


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
        meta[key.strip()] = value.strip()
    return meta, "\n".join(lines[end + 1:])


def today_jst() -> datetime.date:
    env = os.environ.get("LUBITA_TODAY")
    if env:
        return datetime.date.fromisoformat(env)
    return datetime.datetime.now(JST).date()


def resolve_in_root(root: Path, rel: str) -> Path:
    """サイト内パス(/assets/..)をrootの下の実ファイルに解決する。外・不在はValueError。"""
    base = Path(root).resolve()
    target = (base / rel.lstrip("/")).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"image がサイトのルート外を指しています: {rel}")
    if not target.is_file():
        raise ValueError(f"image が見つかりません: {rel}")
    return target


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
    parts = path.relative_to(content_dir).parts
    section = parts[0]
    program = parts[1] if len(parts) > 2 else None
    tags = tuple(t.strip() for t in meta.get("tags", "").split(",") if t.strip())
    return Article(
        section=section, program=program, slug=path.stem, title=meta["title"],
        date=date, kind=meta["kind"], body=body, image=image,
        summary=meta.get("summary", ""), episode=episode, tags=tags,
        app=meta.get("app") or None,
        meta={k: v for k, v in meta.items() if k not in KNOWN},
    )


def load_articles(root: Path, today: datetime.date | None = None) -> list[Article]:
    root = Path(root)
    today = today or today_jst()
    content_dir = root / "content"
    arts = [_load_one(p, root, content_dir) for p in sorted(content_dir.rglob("*.md"))]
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
    today = today or today_jst()
    content_dir = root / "content"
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
