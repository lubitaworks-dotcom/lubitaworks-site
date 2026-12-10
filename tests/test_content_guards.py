import datetime
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build
import content
import lib
from content import load_articles, parse_frontmatter

TODAY = datetime.date(2027, 1, 10)
D = datetime.date


def w(root, rel, date="2027-01-05", kind="column", extra="", title="t", body="本文\n"):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n{extra}---\n{body}", encoding="utf-8")


CUT_OK = "film: 作品\nyear: 1950\ndirector: 監督\n"


# I1: 未来日にも効く検査
def test_validate_future_cut_requires_fields(tmp_path):
    w(tmp_path, "cut/a.md", "2027-03-01", "cut", "")
    with pytest.raises(ValueError, match="film"):
        build.validate_future(tmp_path, TODAY, apps=set())


def test_validate_future_cut_bad_year(tmp_path):
    w(tmp_path, "cut/a.md", "2027-03-01", "cut", "film: a\nyear: 19x\ndirector: b\n")
    with pytest.raises(ValueError, match="year"):
        build.validate_future(tmp_path, TODAY, apps=set())


def test_validate_future_unknown_app(tmp_path):
    w(tmp_path, "column/a.md", "2027-03-01", extra="app: nothing-app\n")
    with pytest.raises(ValueError, match="apps.json"):
        build.validate_future(tmp_path, TODAY, apps={"zettai-lock"})


def test_validate_future_known_app_ok(tmp_path):
    w(tmp_path, "column/a.md", "2027-03-01", extra="app: zettai-lock\n")
    build.validate_future(tmp_path, TODAY, apps={"zettai-lock"})


def test_validate_future_script_with_app(tmp_path):
    w(tmp_path, "series/p/a.md", "2027-03-01", "script", "app: zettai-lock\n")
    with pytest.raises(ValueError, match="script"):
        build.validate_future(tmp_path, TODAY, apps={"zettai-lock"})


@pytest.mark.parametrize("date", ["2027-01-05", "2027-03-01"])
@pytest.mark.parametrize("sec,kind,extra", [("column", "column", ""), ("cut", "cut", CUT_OK)])
def test_rights_key_denied_everywhere(tmp_path, date, sec, kind, extra):
    w(tmp_path, f"{sec}/a.md", date, kind, extra + "rights: ok\n")
    with pytest.raises(ValueError, match="権利"):
        load_articles(tmp_path, TODAY)


def test_samples_do_not_error():
    build.validate_future(build.ROOT)


# I2: /assets/ 限定
def test_image_outside_assets_rejected(tmp_path):
    (tmp_path / "secret.png").write_bytes(b"x")
    w(tmp_path, "column/a.md", extra="image: /secret.png\n")
    with pytest.raises(ValueError, match="/assets/"):
        load_articles(tmp_path, TODAY)


def test_body_image_outside_assets_rejected(tmp_path):
    (tmp_path / "secret.png").write_bytes(b"x")
    w(tmp_path, "column/a.md", body="![a](/secret.png)\n")
    a = load_articles(tmp_path, TODAY)[0]
    from render import render_body
    with pytest.raises(ValueError, match="/assets/"):
        render_body(a, tmp_path)


def test_og_image_escaped():
    html = lib.page(title="t", desc="d", path="/x/", body="", og_image='/assets/a"><script>.png')
    assert '"><script>' not in html


# I3: section / slug / 階層
@pytest.mark.parametrize("rel", ["note/a.md", "a.md", "column/sub/a.md", "cut/sub/a.md", "series/a.md", "series/p/q/a.md"])
def test_bad_location_rejected(tmp_path, rel):
    w(tmp_path, rel)
    with pytest.raises(ValueError):
        load_articles(tmp_path, TODAY)


@pytest.mark.parametrize("name", ["Bad.md", "a_b.md", "あ.md", "a b.md"])
def test_bad_slug_rejected(tmp_path, name):
    w(tmp_path, f"column/{name}")
    with pytest.raises(ValueError, match="slug"):
        load_articles(tmp_path, TODAY)


def test_good_locations_ok(tmp_path):
    w(tmp_path, "column/a-1.md")
    w(tmp_path, "series/p/b.md")
    assert len(load_articles(tmp_path, TODAY)) == 2


def test_duplicate_urls_detected():
    a = content.Article("column", None, "a", "t", D(2027, 1, 1), "column", "")
    with pytest.raises(ValueError, match="2つ"):
        content.check_duplicates([a, a])


# I4: 引用符
def test_frontmatter_quotes_stripped():
    meta, _ = parse_frontmatter("---\ntitle: \"こんにちは\"\nsummary: 'ひとこと'\ntags: \"a\", b\nx: \"\n---\n")
    assert meta["title"] == "こんにちは" and meta["summary"] == "ひとこと"
    assert meta["tags"] == '"a", b' and meta["x"] == '"'


# Minor
def test_robots_disallows_internal_dirs(tmp_path):
    build.write_seo([], tmp_path)
    r = (tmp_path / "robots.txt").read_text(encoding="utf-8")
    assert "Allow: /\n" in r and "Sitemap: " in r
    for d in ("content", "tools", "tests", "docs"):
        assert f"Disallow: /{d}/\n" in r


def test_support_links_to_company():
    s = (build.ROOT / "support/index.html").read_text(encoding="utf-8")
    assert 'href="/company/#work"' in s and "/about/#work" not in s
