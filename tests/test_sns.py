"""SNSのリンク（ヘッダーのアイコン・記事末のボタン・フッター）。"""
from lib import SNS, page
import datetime

from content import Article
from site_parts import article_footer


def test_ja_page_has_header_icons_and_footer_links():
    h = page(title="t", desc="d", path="/x/", body="")
    head = h.split('<div class="sns-head">')[1].split("</div>")[0]
    foot = h.split('<div class="fl fl-follow">')[1].split("</div>")[0]
    for name, url, _ in SNS:
        assert url in head and f"{name}の@lubitaworksを見る" in head
        assert url in foot and f">{name}</a>" in foot


def test_other_languages_have_no_sns():
    assert "sns-head" not in page(title="t", desc="d", path="/en/x/", body="", lang="en")


def test_article_footer_buttons_in_order():
    a = Article(section="column", program=None, slug="s", title="題", date=datetime.date(2027, 1, 5), kind="column", body="本文")
    h = article_footer(a)
    pos = [h.index("afoot-mail")] + [h.index(url) for _, url, _ in SNS] + [h.index("share-btn")]
    assert pos == sorted(pos)
