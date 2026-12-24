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


# ---- レビュー対応 ----
def sart(cdir, sec, rel, slug, date, img_rel, extra="", body="本文\n"):
    p = cdir / "content" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: T{slug}\ndate: {date}\nkind: {'cut' if sec == 'cut' else 'report'}\nimage: {img_rel}\n{extra}---\n{body}", encoding="utf-8")
    im = cdir / img_rel.lstrip("/")
    im.parent.mkdir(parents=True, exist_ok=True)
    im.write_bytes(b"IMG-" + slug.encode())


def test_series_and_cut_images_staged(sites):
    pub, cdir = sites
    sart(cdir, "series", "series/p/ep1.md", "ep1", "2027-01-05", "/assets/img/series/p/ep1.png")
    sart(cdir, "cut", "cut/c1.md", "c1", "2027-01-05", "/assets/img/cut/c1.png", "film: f\nyear: 1950\ndirector: d\n")
    sart(cdir, "series", "series/p/ep2.md", "ep2", "2027-03-05", "/assets/img/series/p/ep2.png")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    assert (stage / "assets/img/series/p/ep1.png").read_bytes() == b"IMG-ep1"
    assert (stage / "assets/img/cut/c1.png").exists()
    assert not (stage / "assets/img/series/p/ep2.png").exists()


def test_cut_webp_gets_jpeg_copy(sites):
    from PIL import Image
    pub, cdir = sites
    for slug, date in (("c2", "2027-01-05"), ("c3", "2027-03-05")):
        sart(cdir, "cut", f"cut/{slug}.md", slug, date, f"/assets/img/cut/{slug}.webp", "film: f\nyear: 1950\ndirector: d\n")
        Image.new("RGB", (8, 8), "red").save(cdir / f"assets/img/cut/{slug}.webp", "WEBP")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    assert (stage / "assets/img/cut/c2.jpg").read_bytes()[:3] == b"\xff\xd8\xff"
    assert not (stage / "assets/img/cut/c3.jpg").exists()


def test_only_rendered_image_urls_are_copied(sites):
    """本文に書かれただけの /assets/ パス（画像記法でないもの）はコピー対象にしない。"""
    pub, cdir = sites
    (cdir / "assets/img/column").mkdir(parents=True)
    (cdir / "assets/img/column/secret.png").write_bytes(b"S")
    art(cdir, "now", "2027-01-05", img=False, body="コードの話 /assets/img/column/secret.png とだけ書く\n")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    assert not (stage / "assets/img/column/secret.png").exists()


@pytest.mark.parametrize("rel", ["/assets/css/site.css", "/assets/fonts/NotoSansJP.woff2", "/assets/img/og.png",
                                 "/assets/img/badges/x.png", "/assets/img/column/../og.png", "/assets/img/column/a."])
def test_non_allowlisted_or_odd_paths_refused(sites, rel):
    pub, cdir = sites
    f = cdir / rel.lstrip("/")
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"EVIL")
    except OSError:
        pass
    art(cdir, "now", "2027-01-05", img=False, body=f"![x]({rel})\n")
    stage = pub / ".stg"
    stage.mkdir()
    with pytest.raises(ValueError):
        build.stage_assets(pub, stage, TODAY)
    assert not any(stage.rglob("*.css")) and not (stage / "assets/img/og.png").exists()


def test_public_asset_may_be_referenced_not_copied(sites):
    pub, cdir = sites
    (pub / "assets/img").mkdir(parents=True)
    (pub / "assets/img/og.png").write_bytes(b"PUB")
    art(cdir, "now", "2027-01-05", img=False, body="![x](/assets/img/og.png)\n")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    assert not (stage / "assets/img/og.png").exists()


def test_env_dir_missing_raises(sites, monkeypatch, tmp_path):
    pub, _ = sites
    monkeypatch.setenv("LUBITA_CONTENT", str(tmp_path / "nonexistent"))
    with pytest.raises(ValueError, match="LUBITA_CONTENT"):
        content.content_root(pub)


def test_require_content_fails_when_no_published(sites, monkeypatch):
    pub, cdir = sites
    art(cdir, "later", "2027-02-01")
    monkeypatch.setenv("LUBITA_REQUIRE_CONTENT", "1")
    with pytest.raises(ValueError, match="公開済みの記事が0件"):
        run(pub)
    monkeypatch.delenv("LUBITA_REQUIRE_CONTENT")
    run(pub)   # 通常実行（開設前の空状態）は通る


def test_require_content_ok_with_published(sites, monkeypatch):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05")
    monkeypatch.setenv("LUBITA_REQUIRE_CONTENT", "1")
    run(pub)


def test_sitemap_has_no_future_article(sites):
    pub, cdir = sites
    art(cdir, "now", "2027-01-05")
    art(cdir, "later", "2027-02-01")

    def gen():
        pages = dict(pages_column.build(pub))
        return pages

    build.build_site(pub, generate=gen, validate=lambda r: None)
    xml = (pub / "sitemap.xml").read_text(encoding="utf-8")
    assert "/column/now/" in xml and "later" not in xml


def test_unreferenced_public_images_warning():
    import render
    assert render.unreferenced(["assets/img/column/a.png", "assets/img/column/b.png", "assets/img/og.png"],
                               {"/assets/img/column/a.png"}) == ["assets/img/column/b.png"]


def test_pickup_slide_image_staged_from_content_repo(sites):
    """ピックアップのスライド画像が原稿リポジトリ側にあるとき、出す日（from）になったら公開側へコピーする。"""
    import json
    pub, cdir = sites
    (cdir / "assets/img/series").mkdir(parents=True, exist_ok=True)
    from PIL import Image
    for n in ("pk-now", "pk-later"):
        Image.new("RGB", (1280, 720), (10, 120, 110) if n == "pk-now" else (200, 40, 40)).save(cdir / f"assets/img/series/{n}.webp", "WEBP")
    (pub / "tools/data").mkdir(parents=True, exist_ok=True)
    (pub / "tools/data/pickup.json").write_text(json.dumps({"autoplay": True, "interval_seconds": 6, "slides": [
        {"image": "/assets/img/series/pk-now.webp", "href": "/series/a/", "alt": "a", "from": "2027-01-05"},
        {"image": "/assets/img/series/pk-later.webp", "href": "/series/b/", "alt": "b", "from": "2027-03-05"}]}), encoding="utf-8")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    assert (stage / "assets/img/series/pk-now.webp").read_bytes() == (cdir / "assets/img/series/pk-now.webp").read_bytes()
    assert (stage / "assets/img/series/pk-now-720.webp").is_file()          # srcset の720px版もできる
    assert not (stage / "assets/img/series/pk-later.webp").exists()
    assert not (stage / "assets/img/series/pk-later-720.webp").exists()


def _series_with_thumb(cdir, thumb_rel, make_file=True):
    p = cdir / "content" / "series" / "tsumazuki-memo" / "m1.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"---\ntitle: メモ1\ndate: 2027-01-05\nkind: note\ntags: アプリ開発\nthumb: {thumb_rel}\n---\n本文\n", encoding="utf-8")
    if make_file:
        im = cdir / thumb_rel.lstrip("/")
        im.parent.mkdir(parents=True, exist_ok=True)
        im.write_bytes(b"RIFFthumb")


def test_thumb_image_is_staged_from_content_repo(sites):
    """thumb（新着カードの絵）も公開用へコピーされる。コピーされないと本番で404になる。"""
    pub, cdir = sites
    _series_with_thumb(cdir, "/assets/img/series/note-x.webp")
    build.stage_assets(pub, pub / ".stage", TODAY)
    assert (pub / ".stage/assets/img/series/note-x.webp").read_bytes() == b"RIFFthumb"


def test_missing_thumb_file_is_an_error(sites):
    pub, cdir = sites
    _series_with_thumb(cdir, "/assets/img/series/note-missing.webp", make_file=False)
    with pytest.raises(ValueError):
        content.load_articles(pub, TODAY)


def test_cut_webp_gets_tall_instagram_image(sites):
    from PIL import Image
    pub, cdir = sites
    sart(cdir, "cut", "cut/c2.md", "c2", "2027-01-05", "/assets/img/cut/c2.webp", "film: f\nyear: 1950\ndirector: d\n")
    Image.new("RGB", (1280, 714), "red").save(cdir / "assets/img/cut/c2.webp", "WEBP")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    with Image.open(stage / "assets/img/ig/c2.jpg") as im:
        assert (im.format, im.size) == ("JPEG", (1080, 1350))
        r, g, b = im.getpixel((540, 675))
        assert r > 200 and g < 60                      # 中央に元の絵
        assert max(abs(a - b) for a, b in zip(im.getpixel((10, 10)), (245, 246, 241))) < 8   # 余白はサイトの地色


def test_series_images_for_sns_with_and_without_art(sites):
    from PIL import Image
    pub, cdir = sites
    sart(cdir, "series", "series/p/ep1.md", "ep1", "2027-01-05", "/assets/img/series/p/ep1.webp")
    Image.new("RGB", (1280, 714), "red").save(cdir / "assets/img/series/p/ep1.webp", "WEBP")
    p = cdir / "content/series/p/ep2.md"
    p.write_text("---\ntitle: 画像のない回\ndate: 2027-01-05\nkind: report\n---\n本文\n", encoding="utf-8")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    for sid in ("p-ep1", "p-ep2"):
        with Image.open(stage / f"assets/img/ig/{sid}.jpg") as im:
            assert im.size == (1080, 1350)
        with Image.open(stage / f"assets/img/share/{sid}.jpg") as im:
            assert im.format == "JPEG"


def test_series_sns_image_uses_genre_thumb(sites):
    from PIL import Image
    pub, cdir = sites
    im = cdir / "assets/img/series/memo.webp"
    im.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (1280, 714), "red").save(im, "WEBP")
    p = cdir / "content/series/p/ep1.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("---\ntitle: メモ\ndate: 2027-01-05\nkind: report\nthumb: /assets/img/series/memo.webp\n---\n本文\n", encoding="utf-8")
    stage = pub / ".stg"
    stage.mkdir()
    build.stage_assets(pub, stage, TODAY)
    with Image.open(stage / "assets/img/ig/p-ep1.jpg") as tall:
        r, g, b = tall.getpixel((540, 675))
        assert r > 200 and g < 60
    with Image.open(stage / "assets/img/share/p-ep1.jpg") as share:
        assert share.size == (1280, 714)


def test_episode_label():
    from pages_series import episode_label

    def art(episode, **meta):
        return content.Article("series", "p", "s", "t", TODAY, "report", "", episode=episode, meta=meta)

    assert episode_label(art(2, season="1")) == "第1弾 第2話"
    assert episode_label(art(5)) == "第5回"
    assert episode_label(art(None)) == ""


def test_instagram_variant_fits_tall_image_whole_above_brand(tmp_path):
    from PIL import Image
    import build
    art = Image.new("RGB", (600, 1300), "#000000")
    art.paste(Image.new("RGB", (600, 100), "#0000ff"), (0, 1200))  # 絵の下端の目印
    art.save(tmp_path / "tall.png")
    build.instagram_variant(tmp_path / "tall.png", tmp_path / "out.jpg")
    with Image.open(tmp_path / "out.jpg") as im:
        px = im.convert("RGB")
        assert px.size == (1080, 1350)
        blue = [y for y in range(1350) if px.getpixel((540, y))[2] > 200 and px.getpixel((540, y))[0] < 60]
        assert blue and max(blue) <= 1350 - 110   # 下端まで見えて、ブランド名の上で終わる
        assert min(px.getpixel((20, 675))) > 220   # 左右は地の色
