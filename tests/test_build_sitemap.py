import datetime
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build

TODAY = datetime.date(2027, 1, 10)


def _pages(root, urls):
    out = []
    for u in urls:
        p = root / (u.lstrip("/") + "index.html") if u.endswith("/") else root / u.lstrip("/")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
        out.append(p)
    return out


def test_sitemap_has_new_pages_not_about(tmp_path):
    written = _pages(tmp_path, ["/", "/column/", "/series/", "/works/", "/about/", "/x/", "/go/a/", "/404.html"])
    build.write_seo(written, tmp_path)
    xml = (tmp_path / "sitemap.xml").read_text(encoding="utf-8")
    for u in ("/column/", "/series/", "/works/"):
        assert f"https://lubitaworks.com{u}</loc>" in xml
    assert "/about/" not in xml and "/x/" not in xml and "/go/" not in xml and "404" not in xml
    assert "Sitemap: https://lubitaworks.com/sitemap.xml" in (tmp_path / "robots.txt").read_text(encoding="utf-8")


def test_failed_generation_keeps_existing_output(tmp_path):
    (tmp_path / "column").mkdir()
    keep = tmp_path / "column" / "index.html"
    keep.write_text("OLD", encoding="utf-8")

    def boom():
        raise RuntimeError("記事が壊れている")

    with pytest.raises(RuntimeError):
        build.build_site(tmp_path, generate=boom, validate=lambda r: None)
    assert keep.read_text(encoding="utf-8") == "OLD"


def test_failed_validation_keeps_existing_output(tmp_path):
    (tmp_path / "column").mkdir()
    keep = tmp_path / "column" / "index.html"
    keep.write_text("OLD", encoding="utf-8")

    def bad(root):
        raise ValueError("x")

    with pytest.raises(ValueError):
        build.build_site(tmp_path, generate=lambda: {"/column/": "NEW"}, validate=bad)
    assert keep.read_text(encoding="utf-8") == "OLD"


def test_success_replaces_output_and_removes_stale(tmp_path):
    (tmp_path / "column" / "old").mkdir(parents=True)
    (tmp_path / "column" / "old" / "index.html").write_text("OLD", encoding="utf-8")
    build.build_site(tmp_path, generate=lambda: {"/column/": "NEW"}, validate=lambda r: None)
    assert (tmp_path / "column" / "index.html").read_text(encoding="utf-8") == "NEW"
    assert not (tmp_path / "column" / "old").exists()


def _article(root, rel, date, title, extra="", body="本文\n"):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ndate: {date}\nkind: column\n{extra}---\n{body}", encoding="utf-8")


def test_validate_future_catches_missing_image(tmp_path):
    _article(tmp_path, "column/f.md", "2027-02-01", "未来", extra="image: /assets/img/none.png\n")
    with pytest.raises(ValueError, match="column/f.md"):
        build.validate_future(tmp_path, TODAY)


def test_validate_future_catches_bad_body(tmp_path):
    _article(tmp_path, "column/f.md", "2027-02-01", "未来", body="![x](/assets/img/none.png)\n")
    with pytest.raises(ValueError, match="column/f.md"):
        build.validate_future(tmp_path, TODAY)


def test_validate_future_ok_when_valid(tmp_path):
    _article(tmp_path, "column/f.md", "2027-02-01", "未来")
    build.validate_future(tmp_path, TODAY)


def test_future_article_not_leaked_in_real_build(monkeypatch):
    """2099年のサンプル記事（未来）のタイトル等が、生成されるHTMLにもsitemapにも出ない。"""
    monkeypatch.delenv("LUBITA_TODAY", raising=False)
    pages = build.generate_pages()
    blob = "\n".join(pages.values())
    for f in (build.ROOT / "content").rglob("*.md"):
        text = f.read_text(encoding="utf-8")
        if "date: 2099" not in text:
            continue
        title = next(l for l in text.splitlines() if l.startswith("title:")).split(":", 1)[1].strip()
        assert title not in blob, f
        assert f.stem not in "".join(pages.keys())
