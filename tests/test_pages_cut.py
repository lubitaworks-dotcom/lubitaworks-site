import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import content
import pages_cut
from site_parts import todays_cut

TODAY = datetime.date(2027, 1, 20)
BAD_WORDS = ("権利", "確認済み", "保護期間", "rights", "cleared", "copyright")


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-20")


def img(root: Path, rel="/assets/img/cut/a.png"):
    p = root / rel.lstrip("/")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"\x89PNG")
    return rel


def write(root: Path, slug: str, date: str, title="題", film="作品名X", year="1950", director="監督Y",
          image=True, body="場面の解説です。\n", **extra):
    d = root / "content" / "cut"
    d.mkdir(parents=True, exist_ok=True)
    fm = {"title": title, "date": date, "kind": "cut", "summary": "一言です", "film": film, "year": year,
          "director": director}
    if image:
        fm["image"] = img(root)
    fm.update(extra)
    fm = {k: v for k, v in fm.items() if v is not None}
    head = "".join(f"{k}: {v}\n" for k, v in fm.items())
    (d / f"{slug}.md").write_text("---\n" + head + "---\n" + body, encoding="utf-8")


def arts(root):
    return content.load_articles(root, TODAY)


def test_todays_cut_prefers_today(tmp_path):
    write(tmp_path, "a", "2027-01-18")
    write(tmp_path, "b", "2027-01-20")
    write(tmp_path, "c", "2027-01-19")
    assert todays_cut(arts(tmp_path), TODAY).slug == "b"
    (tmp_path / "content/cut/b.md").unlink()
    assert todays_cut(arts(tmp_path), TODAY).slug == "c"


def test_todays_cut_none_when_empty(tmp_path):
    assert todays_cut([], TODAY) is None


def test_todays_cut_ignores_non_cut_and_future(tmp_path):
    write(tmp_path, "a", "2027-01-18")
    d = tmp_path / "content/column"
    d.mkdir(parents=True)
    (d / "col.md").write_text("---\ntitle: c\ndate: 2027-01-20\nkind: column\n---\nx\n", encoding="utf-8")
    got = arts(tmp_path)
    assert todays_cut(got, TODAY).slug == "a"
    write(tmp_path, "f", "2027-02-01")
    all_ = content.load_articles(tmp_path, datetime.date(2027, 3, 1))   # 未来も含む一覧を渡されても無視
    assert todays_cut(all_, TODAY).slug == "a"
    assert todays_cut([x for x in all_ if x.section == "column"], TODAY) is None


def test_cut_pages_exclude_future(tmp_path):
    write(tmp_path, "2027-01-10-a", "2027-01-10")
    write(tmp_path, "2027-02-01-f", "2027-02-01", title="未来の題", film="未来の作品")
    out = pages_cut.build(tmp_path)
    assert "/cut/2027-01-10-a/" in out
    assert "/cut/2027-02-01-f/" not in out
    assert "未来の題" not in out["/cut/"] and "未来の作品" not in out["/cut/"]
    assert "未来の題" not in "".join(out.values())


def test_list_newest_first_with_film(tmp_path):
    write(tmp_path, "a", "2027-01-10", title="古い題")
    write(tmp_path, "b", "2027-01-12", title="新しい題")
    lst = pages_cut.build(tmp_path)["/cut/"]
    assert lst.index("新しい題") < lst.index("古い題")
    assert "作品名X（1950）" in lst
    assert 'width="640" height="360"' in lst


def test_empty_state_generated(tmp_path):
    out = pages_cut.build(tmp_path)
    assert set(out) == {"/cut/"}
    assert "準備中" in out["/cut/"]


def test_detail_content_and_nav(tmp_path):
    write(tmp_path, "a", "2027-01-10", title="一本目")
    write(tmp_path, "b", "2027-01-12", title="二本目")
    write(tmp_path, "z", "2027-03-01", title="未来本")
    out = pages_cut.build(tmp_path)
    b = out["/cut/b/"]
    assert "今日の1カット" in b and "作品名X（1950）" in b and "監督：監督Y" in b
    assert "昨日の1カット" in b and "/cut/a/" in b and "/cut/" in b
    assert 'class="cut-image"' in b and 'width="1280" height="720"' in b
    assert 'loading="lazy"' not in b.split('class="cut-image"')[1].split("</div>")[0]
    assert "/cut/z/" not in b and "未来本" not in b
    assert "/cut/b/" in out["/cut/a/"]   # 次へ


@pytest.mark.parametrize("missing", ["film", "year", "director"])
def test_required_fields(tmp_path, missing):
    write(tmp_path, "a", "2027-01-10", **{missing: None})
    with pytest.raises(ValueError, match=r"a\.md.*" + missing):
        pages_cut.build(tmp_path)


def test_year_must_be_digits(tmp_path):
    write(tmp_path, "a", "2027-01-10", year="昭和25")
    with pytest.raises(ValueError, match="year"):
        pages_cut.build(tmp_path)


@pytest.mark.parametrize("key", ["rights", "copyright", "cleared", "license", "権利", "still_ok", "権利確認"])
def test_rights_key_denied(tmp_path, key):
    write(tmp_path, "a", "2027-01-10", **{key: "ok"})
    with pytest.raises(ValueError, match=key):
        pages_cut.build(tmp_path)


def test_no_rights_words_in_output(tmp_path):
    write(tmp_path, "a", "2027-01-10")
    write(tmp_path, "b", "2027-01-12")
    html = "".join(pages_cut.build(tmp_path).values()).lower()
    for w in BAD_WORDS:
        assert w.lower() not in html


def test_escaping(tmp_path):
    x = "<script>alert(1)</script>"
    write(tmp_path, "a", "2027-01-10", title=x, film=x, director=x)
    out = pages_cut.build(tmp_path)
    for html in out.values():
        assert "<script>alert(1)" not in html
    assert "&lt;script&gt;" in out["/cut/a/"]
