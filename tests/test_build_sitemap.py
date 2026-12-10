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


def test_future_article_not_leaked_anywhere(tmp_path, monkeypatch):
    """未来日の記事のタイトル・slugが、出力のどのテキストファイル（sitemap等も）にも出ない。公開済みの記事は出る（空振り防止）。"""
    import pages_column, pages_cut, pages_series, pages_top, pages_works
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-10")
    _article(tmp_path, "column/pub-now.md", "2027-01-05", "公開済みコラム題")
    _article(tmp_path, "column/future-zzcol.md", "2027-02-01", "未来コラム秘密題")
    _article(tmp_path, "series/hitori-satsueijo/future-zzser.md", "2027-02-02", "未来連載秘密題", extra="episode: 9\n")
    _article(tmp_path, "cut/future-zzcut.md", "2027-02-03", "未来カット秘密題",
             extra="film: 作品\nyear: 1950\ndirector: 監督\n")

    def gen():
        pages = {}
        for m in (pages_column, pages_cut, pages_series, pages_top, pages_works):
            pages.update(m.build(tmp_path))
        return pages

    build.build_site(tmp_path, generate=gen, validate=lambda r: None)
    texts = {}
    for f in tmp_path.rglob("*"):
        if f.is_file() and "content" not in f.relative_to(tmp_path).parts and f.suffix != ".woff2":
            try:
                texts[f] = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
    blob = "\n".join(texts.values())
    assert "公開済みコラム題" in blob and "pub-now" in blob
    assert any(f.name == "sitemap.xml" for f in texts)
    for needle in ("未来コラム秘密題", "未来連載秘密題", "未来カット秘密題", "future-zzcol", "future-zzser", "future-zzcut"):
        assert needle not in blob, needle
    assert not (tmp_path / ".build_tmp").exists() and not (tmp_path / ".build_old").exists()


def test_collect_chars_excludes_future_articles(tmp_path, monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-10")
    _article(tmp_path, "column/a.md", "2027-01-05", "t", body="瀧\n")
    _article(tmp_path, "column/b.md", "2027-02-01", "t", body="鬱\n")
    chars = build.collect_chars(tmp_path)
    assert "瀧" in chars and "鬱" not in chars


def _snapshot(root):
    return {f.relative_to(root).as_posix(): f.read_bytes() for f in root.rglob("*") if f.is_file()}


def _prepare(root):
    for rel, txt in {"column/index.html": "OLDcol", "series/index.html": "OLDser", "index.html": "OLDtop",
                     "sitemap.xml": "OLDmap", "privacy/a/index.html": "OLDpriv"}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt, encoding="utf-8")
    return {"/column/": "N1", "/series/": "N2", "/works/": "N3", "/": "NT", "/privacy/a/": "NP"}


SWAP_REPLACES = 12   # 成功経路の os.replace 回数（下のテストで検算）


def test_swap_replace_count(tmp_path, monkeypatch):
    pages = _prepare(tmp_path)
    real, n = build.os.replace, {"i": 0}

    def counting(a, b):
        n["i"] += 1
        return real(a, b)

    monkeypatch.setattr(build.os, "replace", counting)
    build.build_site(tmp_path, generate=lambda: pages, validate=lambda r: None)
    assert n["i"] == SWAP_REPLACES


@pytest.mark.parametrize("fail_at", range(1, SWAP_REPLACES + 1))
def test_swap_failure_rolls_back_completely(tmp_path, monkeypatch, fail_at):
    pages = _prepare(tmp_path)
    before = _snapshot(tmp_path)
    real, n = build.os.replace, {"i": 0}

    def flaky(a, b):
        n["i"] += 1
        if n["i"] == fail_at:
            raise OSError("注入した失敗")
        return real(a, b)

    monkeypatch.setattr(build.os, "replace", flaky)
    with pytest.raises(OSError, match="注入した失敗"):
        build.build_site(tmp_path, generate=lambda: pages, validate=lambda r: None)
    monkeypatch.undo()
    assert _snapshot(tmp_path) == before
    assert not (tmp_path / ".build_tmp").exists() and not (tmp_path / ".build_old").exists()


def test_rollback_failure_is_reported_and_continues(tmp_path, monkeypatch):
    pages = _prepare(tmp_path)
    real, n = build.os.replace, {"i": 0}

    def flaky(a, b):
        n["i"] += 1
        if n["i"] in (6, 7):   # 6回目で本処理が失敗、7回目＝最初の巻き戻しも失敗
            raise OSError("注入した失敗")
        return real(a, b)

    monkeypatch.setattr(build.os, "replace", flaky)
    with pytest.raises(RuntimeError, match="不整合") as ei:
        build.build_site(tmp_path, generate=lambda: pages, validate=lambda r: None)
    assert isinstance(ei.value.__cause__, OSError)
    assert ".build_old" in str(ei.value)
    assert (tmp_path / ".build_old").exists()


def test_cleanup_failure_after_success_only_warns(tmp_path, monkeypatch, capsys):
    pages = _prepare(tmp_path)
    real = build._clean

    calls = {"n": 0}

    def clean2(path):
        calls["n"] += 1
        if path.name == ".build_old" and calls["n"] >= 3:   # stage, old(最初), old(末尾)
            raise RuntimeError("消せない")
        return real(path)

    monkeypatch.setattr(build, "_clean", clean2)
    build.build_site(tmp_path, generate=lambda: pages, validate=lambda r: None)
    assert (tmp_path / "column" / "index.html").read_text(encoding="utf-8") == "N1"
    assert "警告" in capsys.readouterr().err
