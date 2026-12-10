import datetime
from pathlib import Path

import pytest

import content
from content import load_articles, neighbors, parse_frontmatter, today_jst

D = datetime.date


def write(root: Path, rel: str, date: str, title: str = "t", kind: str = "column", extra: str = ""):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n{extra}---\n本文\n", encoding="utf-8")
    return p


def test_parse_frontmatter_basic():
    meta, body = parse_frontmatter("---\ntitle: あ\ndate: 2027-01-12\ntags: a, b\n---\n本文")
    assert meta["title"] == "あ"
    assert meta["tags"] == "a, b"
    assert body.strip() == "本文"


def test_parse_frontmatter_missing_raises():
    with pytest.raises(ValueError):
        parse_frontmatter("本文だけ")


def test_future_article_hidden(tmp_path):
    write(tmp_path, "column/a.md", "2027-01-11")
    write(tmp_path, "column/b.md", "2027-01-10")
    got = load_articles(tmp_path, D(2027, 1, 10))
    assert [a.slug for a in got] == ["b"]


def test_sorted_newest_first(tmp_path):
    write(tmp_path, "column/a.md", "2027-01-01")
    write(tmp_path, "column/c.md", "2027-01-05")
    write(tmp_path, "column/b.md", "2027-01-05")
    got = load_articles(tmp_path, D(2027, 2, 1))
    assert [a.slug for a in got] == ["b", "c", "a"]


def test_missing_image_raises(tmp_path):
    p = write(tmp_path, "column/a.md", "2027-01-01", extra="image: /assets/img/nai.png\n")
    with pytest.raises(ValueError) as e:
        load_articles(tmp_path, D(2027, 2, 1))
    assert str(p) in str(e.value)


def test_section_and_program_from_path(tmp_path):
    write(tmp_path, "series/machikado/01.md", "2027-01-01", kind="script", extra="episode: 1\ntags: x, , y\nfoo: bar\n")
    write(tmp_path, "column/c.md", "2027-01-01")
    got = {a.slug: a for a in load_articles(tmp_path, D(2027, 2, 1))}
    a = got["01"]
    assert (a.section, a.program) == ("series", "machikado")
    assert a.episode == 1 and a.tags == ("x", "y") and a.meta == {"foo": "bar"}
    assert got["c"].program is None


def test_neighbors(tmp_path):
    for i in (1, 2, 3):
        write(tmp_path, f"series/m/0{i}.md", f"2027-01-0{i}", kind="script")
    arts = load_articles(tmp_path, D(2027, 2, 1))
    by = {a.slug: a for a in arts}
    assert neighbors(arts, by["02"]) == (by["01"], by["03"])
    assert neighbors(arts, by["01"])[0] is None


def test_lubita_today_env(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-02-01")
    assert today_jst() == D(2027, 2, 1)


def test_missing_required_and_bad_date(tmp_path):
    p = tmp_path / "content/column/x.md"
    p.parent.mkdir(parents=True)
    p.write_text("---\ntitle: a\n---\nb", encoding="utf-8")
    with pytest.raises(ValueError) as e:
        load_articles(tmp_path, D(2027, 2, 1))
    assert str(p) in str(e.value)
    write(tmp_path, "column/x.md", "2027-13-99")
    with pytest.raises(ValueError):
        load_articles(tmp_path, D(2027, 2, 1))


def test_image_outside_root_raises(tmp_path):
    root = tmp_path / "site"
    root.mkdir()
    (tmp_path / "outside.png").write_bytes(b"x")
    p = write(root, "column/a.md", "2027-01-01", extra="image: /../outside.png\n")
    with pytest.raises(ValueError) as e:
        load_articles(root, D(2027, 2, 1))
    assert str(p) in str(e.value)


def test_image_drive_path_raises(tmp_path):
    p = write(tmp_path, "column/a.md", "2027-01-01", extra="image: C:/Windows/win.ini\n")
    with pytest.raises(ValueError) as e:
        load_articles(tmp_path, D(2027, 2, 1))
    assert str(p) in str(e.value)


def test_image_normal_ok(tmp_path):
    img = tmp_path / "assets/img/x.png"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"x")
    write(tmp_path, "column/a.md", "2027-01-01", extra="image: /assets/img/x.png\n")
    assert load_articles(tmp_path, D(2027, 2, 1))[0].image == "/assets/img/x.png"
