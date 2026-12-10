import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import pages_privacy

DATA = Path(__file__).resolve().parent.parent / "tools" / "data" / "privacy"
# 旧 /privacy/nidone-lock/（2026-12-01付、田代さん確認済み）の本文のSHA-256。1文字でも変えたら落ちる
NIDONE_SHA = "ce659385d007a6b4cffdce94f85768f8e80350268ced3a23348e30d4d56b29c1"


def test_nidone_body_unchanged():
    body = (DATA / "nidone-lock.html").read_text(encoding="utf-8").rstrip("\n")
    assert hashlib.sha256(body.encode("utf-8")).hexdigest() == NIDONE_SHA


def test_nidone_page_generated_with_new_shell():
    out = pages_privacy.build()
    h = out["/privacy/nidone-lock/"]
    body = (DATA / "nidone-lock.html").read_text(encoding="utf-8").rstrip("\n")
    assert body in h
    assert "/zukan/" not in h.split("<article")[0]   # 旧ヘッダーの図鑑リンクは新しい枠には無い
    assert '<a href="/apps/nidone-lock/">' not in h   # アプリ詳細ページが無いのでリンクにしない
    assert len(out) == 7


def test_all_seven_privacy_pages_have_source():
    import json
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    assert len(meta) == 7 and all((DATA / f"{s}.html").is_file() for s in meta)
