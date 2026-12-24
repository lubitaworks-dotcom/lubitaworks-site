import datetime
import json

import pytest

import site_parts
from content import Article
from lib import X_URL
from site_parts import (app_card, article_card, article_footer, home_href,
                        load_pickup, load_programs)

D = datetime.date
TODAY = D(2027, 1, 20)


def art(**kw):
    base = dict(section="column", program=None, slug="s1", title="題", date=D(2027, 1, 19),
                kind="column", body="本文")
    base.update(kw)
    return Article(**base)


def test_new_badge_within_3_days():
    assert "NEW" in article_card(art(date=TODAY - datetime.timedelta(days=3)), today=TODAY)
    assert "NEW" not in article_card(art(date=TODAY - datetime.timedelta(days=4)), today=TODAY)
    assert "NEW" not in article_card(art(date=TODAY + datetime.timedelta(days=1)), today=TODAY)


def test_article_footer_has_mailto_and_x_but_no_ad():
    h = article_footer(art())
    assert "mailto:info@lubitaworks.com" in h
    assert "https://x.com/LUBITAWORKS" in h and X_URL in h
    assert "<script src" not in h and "adsbygoogle" not in h


def test_app_card_only_when_app_set():
    assert "app-card" not in article_footer(art(app=None))
    h = article_footer(art(app="oyatsu-log"))
    assert "app-card" in h and "/go/oyatsu-log/ios/" in h
    assert "app-card" not in article_card(art(app="oyatsu-log"), today=TODAY)
    with pytest.raises(ValueError):
        app_card("nope")


def test_programs_have_banner_files():
    progs = load_programs()
    for p in progs:
        assert (site_parts.ROOT / p.banner.lstrip("/")).is_file()


def test_programs_four_sorted_by_order():
    progs = load_programs()
    assert [p.slug for p in progs] == ["hitori-satsueijo", "machikado-no-mise", "tsumazuki-memo", "machikado-report"]
    assert [p.order for p in progs] == sorted(p.order for p in progs)
    assert progs[1].name == "Cafe de 桃色"
    assert progs[1].subtitle == "全5話完結のショートストーリー"


def test_home_href():
    assert home_href(art()) == "/column/s1/"
    assert home_href(art(section="series", program="machikado-report")) == "/series/machikado-report/s1/"
    assert home_href(art(section="cut")) == "/cut/s1/"


def test_footer_prev_entry():
    p = art(slug="prev1", title="前の題")
    assert "/column/prev1/" not in article_footer(art())
    assert "/column/prev1/" in article_footer(art(), prev=p)
    assert "navigator.share" in article_footer(art())
    assert "https://lubitaworks.com/column/s1/" in article_footer(art())


def test_escape_title():
    h = article_card(art(title="<script>alert(1)</script>"), today=TODAY)
    assert "<script>" not in h and "&lt;script&gt;" in h


def test_load_pickup_default_valid():
    # 本番の pickup.json が検証を通る（from が先のスライドは、まだ出さない）
    import datetime
    early = load_pickup(today=datetime.date(2026, 12, 1))["slides"]
    assert all("from" not in s or s["from"] <= "2026-12-01" for s in early)
    assert len(early) >= 3


def _pick(tmp_path, **over):
    d = {"autoplay": True, "interval_seconds": 6, "slides": []}
    d.update(over)
    p = tmp_path / "pickup.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_load_pickup_caption_validation(tmp_path):
    (tmp_path / "assets/img/pickup").mkdir(parents=True)
    (tmp_path / "assets/img/pickup/a.png").write_bytes(b"x")
    ok = {"image": "/assets/img/pickup/a.png", "href": "/column/x/", "alt": "a"}
    good = {**ok, "title": "題", "subtitle": "副題"}
    assert load_pickup(_pick(tmp_path, slides=[good]), root=tmp_path)["slides"] == [good]
    for bad in ({"title": ""}, {"title": 1}, {"subtitle": "x" * 61}, {"title": "x" * 41}, {"subtitle": "副題"}):
        with pytest.raises(ValueError, match="pickup.json"):
            load_pickup(_pick(tmp_path, slides=[{**ok, **bad}]), root=tmp_path)


def test_load_pickup_from_date_hides_until_start(tmp_path):
    import datetime
    (tmp_path / "assets/img/pickup").mkdir(parents=True)
    (tmp_path / "assets/img/pickup/a.png").write_bytes(b"x")
    now = {"image": "/assets/img/pickup/a.png", "href": "/column/x/", "alt": "a"}
    later = {"image": "/assets/img/series/none.webp", "href": "/series/x/", "alt": "b", "from": "2027-01-05"}   # 画像がまだ無くてもよい（出す日まで）
    p = _pick(tmp_path, slides=[now, later])
    assert load_pickup(p, root=tmp_path, today=datetime.date(2027, 1, 4))["slides"] == [now]
    with pytest.raises(ValueError, match="image が見つかりません"):
        load_pickup(p, root=tmp_path, today=datetime.date(2027, 1, 5))
    with pytest.raises(ValueError, match="from"):
        load_pickup(_pick(tmp_path, slides=[{**now, "from": "来月"}]), root=tmp_path)


def test_load_pickup_validation(tmp_path):
    with pytest.raises(ValueError, match="pickup.json"):
        load_pickup(_pick(tmp_path, interval_seconds=1), root=tmp_path)
    bad = {"image": "/assets/img/pickup/none.png", "href": "/column/x/", "alt": "a"}
    with pytest.raises(ValueError, match="pickup.json"):
        load_pickup(_pick(tmp_path, slides=[bad]), root=tmp_path)
    (tmp_path / "assets/img/pickup").mkdir(parents=True)
    (tmp_path / "assets/img/pickup/a.png").write_bytes(b"x")
    ok = {"image": "/assets/img/pickup/a.png", "href": "/column/x/", "alt": "a"}
    assert load_pickup(_pick(tmp_path, slides=[ok]), root=tmp_path)["slides"] == [ok]
    with pytest.raises(ValueError, match="pickup.json"):
        load_pickup(_pick(tmp_path, slides=[{**ok, "href": "javascript:x"}]), root=tmp_path)


@pytest.mark.parametrize("section,program,label", [
    ("column", None, "昨日のコラム"), ("series", "machikado-report", "前の話"), ("cut", None, "昨日の1カット")])
def test_footer_prev_label_per_section(section, program, label):
    a = art(section=section, program=program)
    p = art(section=section, program=program, slug="p0")
    h = article_footer(a, prev=p)
    assert f"<small>{label}</small>" in h
    assert "app-card" not in h
    assert "<small>" not in article_footer(a)


def test_sticker_card_and_footer():
    h = article_footer(art(sticker="doya-chu-anime", app="gensyu-log"))
    assert 'class="app-card sticker-card"' in h and "/stickers/doya-chu-anime/" in h
    assert h.index('class="app-card"') < h.index("sticker-card")   # アプリが先、スタンプが後
    assert "sticker-card" not in article_footer(art())
    with pytest.raises(ValueError):
        site_parts.sticker_card("nope")


def test_card_uses_own_image_or_thumb_else_text_card(monkeypatch):
    import site_parts as sp
    prog = sp.Program("p", "企画P", "l", "/b.png", 1, ("t",), "", ())
    monkeypatch.setattr(sp, "load_programs", lambda path=None: [prog])
    own = article_card(art(section="series", program="p", kind="note", image="/own.webp"), today=TODAY)
    assert 'src="/own.webp"' in own and "acard-text" not in own
    th = article_card(art(section="series", program="p", kind="note", thumb="/x.webp"), today=TODAY)
    assert 'src="/x.webp"' in th and "acard-text" not in th
    # 専用の画像が無い記事（企画の共通画像は使わない）は、絵なしの文字カード。企画名の帯・日付・題名
    txt = article_card(art(section="series", program="p", kind="note", tags=("アプリ開発",), title="文字題"), today=TODAY)
    assert 'class="acard acard-text"' in txt and "<img" not in txt and "acard-ph" not in txt
    assert '<span class="acard-band">企画P</span>' in txt and "文字題" in txt
    lab = article_card(art(section="series", program="p", kind="note"), today=TODAY, label="ラベル名")
    assert '<span class="acard-band">ラベル名</span>' in lab
    plain = article_card(art(section="column"), today=TODAY)     # 企画のない記事（コラム）は帯を出さない
    assert "acard-text" in plain and "acard-band" not in plain
