import datetime
import os
import re
from pathlib import Path

import pytest

from content import Article
from render import render_body

SAMPLE = Path(os.environ.get("LUBITA_SAMPLE_MD", "sample-machikado-ep1.md"))   # 無ければスキップ


def art(body, kind="column"):
    return Article(section="column", program=None, slug="x", title="t",
                   date=datetime.date(2027, 1, 1), kind=kind, body=body)


def squash(h):
    return re.sub(r">\s+<", "><", h.strip())


@pytest.fixture
def root(tmp_path):
    img = tmp_path / "assets" / "img"
    img.mkdir(parents=True)
    for n in ("a.png", "b.png", "c.png"):
        (img / n).write_bytes(b"x")
    return tmp_path


def test_escape():
    out = render_body(art("<script>alert(1)</script>"))
    assert "<script>" not in out and "&lt;script&gt;" in out


def test_paragraphs_and_heading():
    assert squash(render_body(art("A\n\nB\n\n## C"))) == "<p>A</p><p>B</p><h2>C</h2>"


def test_soft_break_bold_link():
    out = render_body(art("a\nb **強** [x](https://e.com/?a=1&b=2) [y](/about/)"))
    assert "<p>a<br>b <strong>強</strong>" in out
    assert 'href="https://e.com/?a=1&amp;b=2" rel="noopener"' in out
    assert '<a href="/about/">y</a>' in out


@pytest.mark.parametrize("url", ["javascript:alert(1)", "//evil.com", "data:text/html,x"])
def test_bad_link_raises(url):
    with pytest.raises(ValueError):
        render_body(art(f"[x]({url})"))


def test_image_ok_and_missing(root):
    out = render_body(art("![絵](/assets/img/a.png)"), root)
    assert '<img src="/assets/img/a.png" alt="絵" loading="lazy">' in out
    assert str(root) not in out


def test_missing_image_raises(root):
    with pytest.raises(ValueError, match="nope.png"):
        render_body(art("![絵](/assets/img/nope.png)"), root)


def test_image_escape_raises(root):
    with pytest.raises(ValueError, match="etc"):
        render_body(art("![絵](/../../etc/passwd)"), root)


def test_script_lines():
    body = "■ 喫茶店・三時\n（ベルが鳴る）\n永井「見ている暇があったら、豆を挽きなさい。」\n独り言です"
    out = render_body(art(body, "script"))
    assert '<p class="sc-slug">■ 喫茶店・三時</p>' in out
    assert '<p class="sc-dir">（ベルが鳴る）</p>' in out
    assert ('<p class="sc-line"><span class="sc-who">永井</span>'
            '<span class="sc-say">「見ている暇があったら、豆を挽きなさい。」</span></p>') in out
    assert "<p>独り言です</p>" in out


@pytest.mark.skipif(not SAMPLE.exists(), reason="sample not available")
def test_script_sample():
    text = SAMPLE.read_text(encoding="utf-8")
    out = render_body(art(text, "script"))
    n = len([l for l in text.splitlines() if re.match(r"^[^\s_*#]+：", l)])
    assert n > 10
    assert out.count('class="sc-line"') == n
    assert out.count('class="sc-slug"') == 3


def test_report_blocks(root):
    body = (":::photo-wide /assets/img/a.png | 全景\n\n"
            ":::photo-tall /assets/img/b.png | 縦\n\n"
            ":::gallery\n/assets/img/a.png | 一\n/assets/img/b.png | 二\n/assets/img/c.png | 三\n\n"
            ":::video https://youtu.be/dQw4w9WgXcQ\n\n"
            ":::video /assets/v/x.mp4\n\n"
            ":::place\n場所: 駅前\n時間: 10時\n休み: 水\n撮影: 12/1\n\n"
            "本文です")
    out = render_body(art(body, "report"), root)
    assert out.count("<figure") == 5
    assert out.count("data-zoom") == 3
    assert 'https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ' in out
    assert '<iframe' in out and 'loading="lazy"' in out
    assert '<video controls preload="none"' in out
    assert '<dl class="place">' in out and "<dt>休み</dt><dd>水</dd>" in out
    assert "<p>本文です</p>" in out


def test_video_bad():
    with pytest.raises(ValueError):
        render_body(art(":::video https://www.youtube.com/watch?v=", "report"))
    with pytest.raises(ValueError):
        render_body(art(":::video javascript:x.mp4", "report"))


def test_unknown_block_raises():
    with pytest.raises(ValueError, match="1"):
        render_body(art(":::unknown", "report"))


def test_screens_block_uses_small_gallery_class(root):
    h = render_body(art(":::screens\n/assets/img/a.png\n/assets/img/b.png\n", "report"), root)
    assert 'class="gallery screens"' in h and h.count("gallery-item") >= 2
    h2 = render_body(art(":::gallery\n/assets/img/a.png\n", "report"), root)
    assert 'class="gallery"' in h2 and "screens" not in h2


def test_gallery_empty_raises():
    with pytest.raises(ValueError, match="3"):
        render_body(art("a\n\n:::gallery\n\nb", "report"))


def test_unknown_kind_raises():
    with pytest.raises(ValueError):
        render_body(art("a", "nonsense"))


# --- Fix round 1 ---
@pytest.mark.parametrize("url", ["/\\evil.com", "/\t/evil.com", "JavaScript:alert(1)",
                                 " https://a.com", "https://a.com/ x"])
def test_link_bypass_raises(url):
    with pytest.raises(ValueError):
        render_body(art(f"[x]({url})"))


def test_video_bypass_raises():
    with pytest.raises(ValueError):
        render_body(art(":::video /\\evil.com/x.mp4", "report"))
    with pytest.raises(ValueError):
        render_body(art(":::video /\t/evil.com/x.mp4", "report"))


def test_script_narration_not_dialogue():
    out = render_body(art("彼女は笑った。「ありがとう」\n注意：集合", "script"))
    assert "sc-line" not in out
    assert "<p>彼女は笑った。「ありがとう」</p>" in out
    assert "<p>注意：集合</p>" in out


def test_script_name_annotation():
    out = render_body(art("永井（小声）「ええ」", "script"))
    assert '<span class="sc-who">永井（小声）</span><span class="sc-say">「ええ」</span>' in out


def test_script_colon_form_needs_repeat_speaker():
    out = render_body(art("千鶴：はい。\n柏木：ええ。\n千鶴：そう。", "script"))
    assert out.count('class="sc-line"') == 2  # 柏木は1回だけなので地の文


def test_script_block_raises():
    with pytest.raises(ValueError, match="2"):
        render_body(art("a\n:::photo-wide x | y", "script"))


def test_extra_blank_lines_become_gaps():
    # 空行1行=標準の段落間隔、2行以上は増えた1行ごとに余白を足す。先頭・末尾の空行は無視
    h = render_body(art("\n\nあ\n\nい\n\n\nう\n\n\n\nえ\n\n"))
    assert squash(h) == (
        "<p>あ</p><p>い</p>"
        '<div class="gap" aria-hidden="true"></div><p>う</p>'
        '<div class="gap" aria-hidden="true"></div><div class="gap" aria-hidden="true"></div><p>え</p>')


def test_gap_before_heading():
    h = render_body(art("あ\n\n\n## 見出し\nい"))
    assert squash(h) == '<p>あ</p><div class="gap" aria-hidden="true"></div><h2>見出し</h2><p>い</p>'


def test_parenthesized_paragraph_is_note():
    h = render_body(art("本文です。\n\n（ここは注記です。）\n\n（本文の途中の括弧）を含む文です。"))
    assert squash(h) == '<p>本文です。</p><p class="note">（ここは注記です。）</p><p>（本文の途中の括弧）を含む文です。</p>'


def test_lists_quote_code_and_h3():
    h = squash(render_body(art("前置き\n- 一つ目\n- **二つ目**\n\n1. 手順A\n2. 手順B\n\n> 引用の一行目\n> 二行目\n\n### 小見出し\n\n`npm i` を実行<script>")))
    assert "<p>前置き</p>" in h
    assert "<ul><li>一つ目</li><li><strong>二つ目</strong></li></ul>" in h
    assert "<ol><li>手順A</li><li>手順B</li></ol>" in h
    assert "<blockquote><p>引用の一行目<br>二行目</p></blockquote>" in h
    assert "<h3>小見出し</h3>" in h
    assert "<code>npm i</code>" in h and "<script>" not in h


def test_list_directly_after_paragraph_line_splits():
    h = squash(render_body(art("画面にこう出ます。\n- クローズドテスト\n- 12人")))
    assert h.startswith("<p>画面にこう出ます。</p><ul>") and h.count("<li>") == 2


def test_screens3_block_is_three_columns_class(root):
    h = render_body(art(":::screens3\n/assets/img/a.png\n/assets/img/b.png\n/assets/img/c.png\n", "report"), root)
    assert 'class="gallery screens screens3"' in h and h.count("gallery-item") >= 3


def test_page_with_zoom_images_gets_zoom_script(root):
    from tools.lib import page
    h = page(title="t", desc="d", path="/x/", body='<img src="/a.png" alt="" data-zoom>')
    assert "dialog" in h and "data-zoom" in h
    assert "dialog.zoom" not in page(title="t", desc="d", path="/x/", body="<p>なし</p>")


def test_photo_block_is_single_figure_without_zoom(root):
    h = render_body(art(":::photo /assets/img/a.png | 縦\n", "report"), root)
    assert h.count("<figure") == 1 and 'class="photo"' in h and "data-zoom" not in h


def test_pair_block_two_columns_without_zoom(root):
    h = render_body(art(":::pair\n/assets/img/a.png\n/assets/img/b.png\n", "report"), root)
    assert 'class="gallery pair"' in h and h.count("gallery-item") >= 2 and "data-zoom" not in h


def test_pair_empty_raises():
    with pytest.raises(ValueError):
        render_body(art("a\n\n:::pair\n\nb", "report"))


def test_gallery_keeps_zoom(root):
    h = render_body(art(":::gallery\n/assets/img/a.png\n/assets/img/b.png\n", "report"), root)
    assert h.count("data-zoom") == 2 and "pair" not in h
