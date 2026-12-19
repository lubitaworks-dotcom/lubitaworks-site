"""プレオープン用: 公開判断の基準日（LUBITA_PUBLISH_UNTIL）。
記事を出すかどうかは max(今日, PUBLISH_UNTIL) で決め、日めくり・NEWの表示は実際の今日のまま。
PUBLISH_UNTIL を外し忘れても、その日を過ぎれば今日が基準に戻る（自然に失効する）。"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import pytest

import build as site_build
import feed
import pages_column
import pages_cut
import pages_series
import pages_top
from content import load_articles, load_upcoming, publish_date_jst, today_jst

D = datetime.date
REAL = "2026-12-23"      # 実際の今日（プレオープンの日）
UNTIL = "2027-01-05"     # 開設日


@pytest.fixture(autouse=True)
def pre_open(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", REAL)
    monkeypatch.setenv("LUBITA_PUBLISH_UNTIL", UNTIL)


def write(root: Path, rel: str, date: str, title="題", kind="column", body="本文です。", **fm):
    p = root / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    head = f"---\ntitle: {title}\ndate: {date}\nkind: {kind}\n"
    for k, v in fm.items():
        head += f"{k}: {v}\n"
    p.write_text(head + "---\n" + body + "\n", encoding="utf-8")


def sample(root: Path):
    write(root, "column/2027-01-05-a.md", "2027-01-05", "コラム五日", "column")
    write(root, "column/2027-01-06-b.md", "2027-01-06", "コラム六日", "column")
    write(root, "cut/2027-01-05-k.md", "2027-01-05", "カット五日", "cut", film="（仮）作品", year="1950", director="（仮）監督")
    write(root, "series/hitori-satsueijo/2027-01-05-s.md", "2027-01-05", "連載五日", "report")
    write(root, "series/machikado-no-mise/2027-01-08-m.md", "2027-01-08", "桃色八日", "script", episode="3")


# ---- 基準日の決まり方 ----
def test_publish_date_is_until_when_later_than_today():
    assert today_jst() == D(2026, 12, 23)
    assert publish_date_jst() == D(2027, 1, 5)


def test_publish_date_expires_after_the_day(monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-10")      # 外し忘れても、過ぎたら今日が基準
    assert publish_date_jst() == D(2027, 1, 10)


def test_publish_date_without_setting_is_today(monkeypatch):
    monkeypatch.delenv("LUBITA_PUBLISH_UNTIL")
    assert publish_date_jst() == D(2026, 12, 23)


def test_publish_date_ignores_empty_value(monkeypatch):
    monkeypatch.setenv("LUBITA_PUBLISH_UNTIL", "")        # Actionsで未設定の変数は空文字になる
    assert publish_date_jst() == D(2026, 12, 23)


def test_publish_date_rejects_bad_value(monkeypatch):
    monkeypatch.setenv("LUBITA_PUBLISH_UNTIL", "1/5")
    with pytest.raises(ValueError):
        publish_date_jst()


# ---- 読み込み ----
def test_load_articles_uses_publish_date(tmp_path):
    sample(tmp_path)
    slugs = {a.slug for a in load_articles(tmp_path)}
    assert slugs == {"2027-01-05-a", "2027-01-05-k", "2027-01-05-s"}     # 1/5まで。1/6以降は出ない


def test_upcoming_starts_after_publish_date(tmp_path):
    sample(tmp_path)
    ups = load_upcoming(tmp_path)
    assert [u.date for u in ups] == [D(2027, 1, 8)]


# ---- ページ ----
def test_top_shows_jan5_items_with_real_date_overlay(tmp_path):
    sample(tmp_path)
    h = pages_top.build(tmp_path)["/"]
    assert "カット五日" in h and "コラム五日" in h and "連載五日" in h
    assert "コラム六日" not in h and "桃色八日" not in h
    assert 'datetime="2026-12-23"' in h and 'datetime="2027-01-05"' not in h.split("pk-date")[1][:80]


def test_lists_and_feed_follow_publish_date(tmp_path):
    sample(tmp_path)
    assert "コラム五日" in pages_column.build(tmp_path)["/column/"]
    assert "コラム六日" not in pages_column.build(tmp_path)["/column/"]
    assert "カット五日" in pages_cut.build(tmp_path)["/cut/"]
    out = pages_series.build(tmp_path)
    assert any("連載五日" in v for v in out.values())
    xml = feed.build_feed(tmp_path, publish_date_jst())
    assert "コラム五日" in xml and "コラム六日" not in xml


def test_font_chars_include_jan5_but_not_jan6(tmp_path):
    sample(tmp_path)
    names = {p.name for p in site_build._published_md(tmp_path)}
    assert "2027-01-05-a.md" in names and "2027-01-06-b.md" not in names


# ---- プレオープン中のトップの紹介文 ----
def test_top_intro_announces_start_date_during_pre_open(tmp_path):
    h = pages_top.build(tmp_path)["/"]
    assert "2027年1月5日から、毎日更新をはじめます。" in h
    assert "毎日ひとつ、読みものを更新しています。" not in h


def test_top_intro_returns_to_normal_after_open_day(tmp_path, monkeypatch):
    monkeypatch.setenv("LUBITA_TODAY", "2027-01-06")       # 指定日を過ぎたら、元の文に戻る
    h = pages_top.build(tmp_path)["/"]
    assert "毎日ひとつ、読みものを更新しています。" in h
    assert "毎日更新をはじめます" not in h


def test_top_intro_normal_without_setting(tmp_path, monkeypatch):
    monkeypatch.delenv("LUBITA_PUBLISH_UNTIL")
    h = pages_top.build(tmp_path)["/"]
    assert "毎日ひとつ、読みものを更新しています。" in h
