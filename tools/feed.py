"""フィード /feed.xml（Atom）。公開済みのコラム・連載・今日の1カットを新しい順に30件。
題名・リンク・日付・要約だけを載せる（本文は載せない。続きはサイトで読んでもらう）。未来日付は出さない。"""
from __future__ import annotations

import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from content import load_articles, today_jst
from lib import SITE
from pages_series import episode_label
from site_parts import home_href

ROOT = Path(__file__).resolve().parent.parent
LIMIT = 30


def _clean(s: str) -> str:
    """XML 1.0 で許されない制御文字（タブ・改行以外の0x00〜0x1F）を除く。"""
    return "".join(ch for ch in s if ch in "\t\n\r" or ord(ch) >= 0x20)


def _ts(d: datetime.date) -> str:
    return f"{d.isoformat()}T00:00:00+09:00"


def build_feed(root: Path, today: datetime.date) -> str:
    arts = [a for a in load_articles(root, today) if a.section in ("column", "series", "cut")][:LIMIT]
    updated = _ts(arts[0].date) if arts else _ts(today)
    entries = []
    for a in arts:
        url = SITE + home_href(a)
        summ = f"<summary>{escape(_clean(a.summary))}</summary>" if a.summary else ""
        label = episode_label(a) if a.section == "series" else ""
        cat = f'<category term="{escape(label)}"/>' if label else ""
        entries.append(f"<entry><title>{escape(_clean(a.title))}</title><link href=\"{escape(url)}\"/><id>{escape(url)}</id>"
                       f"<updated>{_ts(a.date)}</updated>{cat}{summ}</entry>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom">'
            f'<title>LUBITA WORKS</title><subtitle>毎日ひとつ、うれしい発見。</subtitle>'
            f'<link href="{SITE}/feed.xml" rel="self"/><link href="{SITE}/"/><id>{SITE}/</id><updated>{updated}</updated>'
            f'<author><name>LUBITA WORKS</name></author>{"".join(entries)}</feed>\n')
