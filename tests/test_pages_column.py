import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import pages_column


def write(root: Path, slug: str, date: str, title="題", image=None, body="本文です。\n\n二つ目。"):
    d = root / "content" / "column"
    d.mkdir(parents=True, exist_ok=True)
    fm = f"---\ntitle: {title}\ndate: {date}\nkind: column\n"
    if image:
        fm += f"image: {image}\n"
    (d / f"{slug}.md").write_text(fm + "---\n" + body + "\n", encoding="utf-8")


def img(root: Path, rel="/assets/img/column/a.png"):
    p = root / rel.lstrip("/")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG")
    return rel


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def test_future_column_has_no_page(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10")
    write(tmp_path, "2027-02-01-f", "2027-02-01", title="未来の題")
    out = pages_column.build(tmp_path)
    assert "/column/2027-01-10-a/" in out
    assert "/column/2027-02-01-f/" not in out
    assert "未来の題" not in out["/column/"]


def test_list_groups_by_month(tmp_path):
    write(tmp_path, "2026-12-31-a", "2026-12-31")
    write(tmp_path, "2027-01-01-b", "2027-01-01")
    write(tmp_path, "2027-01-12-c", "2027-01-12")
    h = pages_column.build(tmp_path)["/column/"]
    assert h.index("2027年1月") < h.index("2026年12月")
    assert h.count("<h2") == 2
    assert h.index("2027-01-12-c") < h.index("2027-01-01-b") < h.index("2026-12-31-a")


def test_detail_has_image_column_and_signature(tmp_path):
    rel = img(tmp_path)
    write(tmp_path, "2027-01-12-a", "2027-01-12", title="画像あり", image=rel)
    write(tmp_path, "2027-01-13-b", "2027-01-13", title="画像なし")
    out = pages_column.build(tmp_path)
    a, b = out["/column/2027-01-12-a/"], out["/column/2027-01-13-b/"]
    assert 'class="col-image"' in a and rel in a
    assert 'href="/rubirubita/"' in a and "2027年1月12日" in a
    assert 'datetime="2027-01-12"' in a
    assert "col-image" not in b
    assert 'class="col-wrap no-image"' in b and 'href="/rubirubita/"' in b


def test_empty_list(tmp_path):
    out = pages_column.build(tmp_path)
    assert "準備中" in out["/column/"]


def test_prev_next_never_future(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10", title="一番目")
    write(tmp_path, "2027-01-11-b", "2027-01-11", title="二番目")
    write(tmp_path, "2027-01-12-c", "2027-01-12", title="三番目")
    write(tmp_path, "2027-03-01-z", "2027-03-01", title="未来")
    out = pages_column.build(tmp_path)
    b = out["/column/2027-01-11-b/"]
    assert 'href="/column/2027-01-10-a/"' in b and 'href="/column/2027-01-12-c/"' in b
    c = out["/column/2027-01-12-c/"]
    assert "2027-03-01-z" not in c and "未来" not in c
    assert "colnav-next" not in c
    a = out["/column/2027-01-10-a/"]
    assert "colnav-prev" not in a


def test_title_escaped(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10", title="<script>alert(1)</script>")
    out = pages_column.build(tmp_path)
    for h in (out["/column/"], out["/column/2027-01-10-a/"]):
        assert "<script>alert" not in h and "&lt;script&gt;alert(1)" in h


def test_meta_title_and_desc(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10", title="題名", body="**太字**の本文。" + "あ" * 200)
    h = pages_column.build(tmp_path)["/column/2027-01-10-a/"]
    assert "<title>題名｜コラム | LUBITA WORKS</title>" in h
    assert "**" not in h.split('name="description" content="')[1].split('"')[0]


def test_broken_image_raises(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10", image="/assets/img/column/none.png")
    with pytest.raises(ValueError):
        pages_column.build(tmp_path)
