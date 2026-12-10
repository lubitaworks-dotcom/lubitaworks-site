import datetime
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build
import content
import pages_column

TODAY = datetime.date(2027, 1, 10)


@pytest.fixture
def sites(tmp_path, monkeypatch):
    """pub=公開リポジトリ（本リポジトリの代わり）、cdir=非公開の原稿リポジトリ。"""
    pub, cdir = tmp_path / "pub", tmp_path / "cont"
    pub.mkdir()
    cdir.mkdir()
    monkeypatch.setattr(content, "REPO_ROOT", pub)
    monkeypatch.setenv("LUBITA_CONTENT", str(cdir))
    monkeypatch.setenv("LUBITA_TODAY", TODAY.isoformat())
    return pub, cdir


def art(cdir, slug, date, img=True, body="本文\n"):
    p = cdir / "content" / "column" / f"{slug}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    image = f"image: /assets/img/column/{slug}.png\n" if img else ""
    p.write_text(f"---\ntitle: T{slug}\ndate: {date}\nkind: column\n{image}---\n{body}", encoding="utf-8")
    if img:
        im = cdir / "assets" / "img" / "column" / f"{slug}.png"
        im.parent.mkdir(parents=True, exist_ok=True)
        im.write_bytes(b"\x89PNG-" + slug.encode())


def run(pub):
    return build.build_site(pub, generate=lambda: pages_column.build(pub), validate=lambda r: build.validate_future(r, TODAY))


def test_content_root_switches_by_env(sites, tmp_path):
    pub, cdir = sites
    assert content.content_root(pub) == cdir
    other = tmp_path / "other"
    other.mkdir()
    assert content.content_root(other) == other   # 本リポジトリ以外のルートは環境変数の影響を受けない


def test_articles_loaded_from_content_root(sites):
    pub, cdir = sites
    art(cdir, "pubd", "2027-01-05")
    assert [a.slug for a in content.load_articles(pub, TODAY)] == ["pubd"]


def test_published_image_copied_future_not(sites):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05")
    art(cdir, "later", "2027-02-01")
    run(pub)
    assert (pub / "assets/img/column/now.png").read_bytes() == b"\x89PNG-now"
    assert not (pub / "assets/img/column/later.png").exists()
    blob = "\n".join(f.read_text(encoding="utf-8") for f in pub.rglob("*.html"))
    assert "Tnow" in blob and "Tlater" not in blob and "later" not in blob


def test_body_image_copied(sites):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05", img=False, body="![x](/assets/img/column/extra.png)\n")
    ex = cdir / "assets/img/column/extra.png"
    ex.parent.mkdir(parents=True, exist_ok=True)
    ex.write_bytes(b"EX")
    run(pub)
    assert (pub / "assets/img/column/extra.png").read_bytes() == b"EX"


def test_future_missing_image_fails_validation(sites):
    pub, cdir = sites
    art(cdir, "later", "2027-02-01")
    (cdir / "assets/img/column/later.png").unlink()
    with pytest.raises(ValueError, match="later"):
        build.validate_future(pub, TODAY)


def test_empty_content_root_does_not_fail(sites):
    pub, cdir = sites
    run(pub)
    assert (pub / "column" / "index.html").exists()


def test_missing_content_root_does_not_fail(sites, monkeypatch, tmp_path):
    pub, _ = sites
    monkeypatch.setenv("LUBITA_CONTENT", str(tmp_path / "nonexistent"))
    run(pub)


def test_missing_published_image_keeps_existing(sites):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05")
    old = pub / "column" / "index.html"
    old.parent.mkdir(parents=True)
    old.write_text("OLD", encoding="utf-8")
    (cdir / "assets/img/column/now.png").unlink()   # 公開済みなのに画像が無い→失敗
    with pytest.raises(ValueError):
        run(pub)
    assert old.read_text(encoding="utf-8") == "OLD"


def test_collect_chars_uses_content_root(sites):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05", img=False, body="瀧\n")
    art(cdir, "later", "2027-02-01", img=False, body="鬱\n")
    chars = build.collect_chars(pub)
    assert "瀧" in chars and "鬱" not in chars


def test_prelaunch_check_flags_tracked_content(monkeypatch):
    assert content.tracked_manuscripts(["content/column/a.md", "assets/img/column/sample.png", "assets/img/column/pub.png",
                                   "assets/img/og.png", "tools/x.py"]) == ["content/column/a.md", "assets/img/column/sample.png"]
