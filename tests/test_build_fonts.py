import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import build


def test_collect_chars_includes_content(tmp_path):
    p = tmp_path / "content" / "column" / "x.md"
    p.parent.mkdir(parents=True)
    p.write_text("---\ntitle: t\ndate: 2020-01-01\n---\n瀧\n", encoding="utf-8")
    assert "瀧" in build.collect_chars(tmp_path)


def test_collect_chars_default_root_still_works():
    assert "あ" in build.collect_chars()


def test_pickup_variant_720_is_created_and_smaller(tmp_path):
    from PIL import Image

    import build
    src, dst = tmp_path / "a.webp", tmp_path / "out" / "a-720.webp"
    Image.new("RGB", (1280, 720), (200, 120, 40)).save(src, "WEBP")
    build.pickup_variant(src, dst)
    im = Image.open(dst)
    assert im.size == (720, 405) and dst.stat().st_size > 0
