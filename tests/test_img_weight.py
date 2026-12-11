"""画像の軽量化（2026-12-11）: 軽い派生ファイルの利用・遅延読み込み・寸法指定。"""
import re

import lib
import pages_stickers
import pages_works


def _imgs(h):
    return re.findall(r"<img\b[^>]*>", h)


def test_lazy_images_get_decoding_async():
    h = lib.page(title="t", desc="d", path="/x/", body='<img src="/a.png" alt="" width="1" height="1" loading="lazy">'
                 '<img src="/b.png" alt="" width="1" height="1">')
    assert '<img decoding="async" src="/a.png"' in h and '<img src="/b.png"' in h


def test_list_pages_use_light_images_and_have_dimensions():
    for h in (pages_stickers.build()["/stickers/"], pages_works.build()["/works/"]):
        for t in _imgs(h):
            if "/assets/img/" in t and "svg" not in t:
                assert "width=" in t and "height=" in t, t
        assert "-main.webp" not in "".join(t for t in _imgs(h) if "anime" in t)   # 動くスタンプは一覧では1コマ目の静止画


def test_variants_exist_for_real_assets():
    assert lib.icon_src("zettai-lock").endswith(".webp")
    assert lib.sticker_thumb("doya-chu-anime").endswith("-thumb.webp")
    assert lib.sticker_thumb("doya-chu").endswith("-main.webp")   # 静止画はそのまま
    assert "srcset=" in lib.banner_img("/assets/img/banner/hitori-satsueijo.png", "100vw")
