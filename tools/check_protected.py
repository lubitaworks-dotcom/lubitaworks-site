"""守るもの（既存URL・設定ファイル）が壊れていないか確認する。使い方: python tools/check_protected.py
- app-ads.txt、CNAME、.nojekyll は「最後のコミットから1バイトも変わっていない」こと
- /privacy/{アプリ名}/ ×8 は存在し、本文が tools/data/privacy/{アプリ名}.html（原稿）と一致していること（URLと本文を守る）
- robots.txt と新ページ（/company/ /works/ /rubirubita/ /column/ /series/）は存在すること
- 404.html は存在すること
- 環境変数 LUBITA_PRELAUNCH=1 のときだけ、content/ と assets/img/{column,cut,series}/ が git で追跡されていないこと（本番前チェック）（見た目の作り直しは可）
- tools/data/legacy_urls.txt の全URLに対応するファイルが存在すること
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ["gensyu-log", "plants-biyori", "oyatsu-log", "medaka-biyori", "hakko-biyori", "zettai-lock", "nidone-lock", "shiohigari-max"]
IMMUTABLE = ["app-ads.txt", "CNAME", ".nojekyll"]
PRIVACY = [f"privacy/{a}/index.html" for a in APPS]
NEW_PAGES = [f"{d}/index.html" for d in ("company", "works", "rubirubita", "column", "series")]
MUST_EXIST = IMMUTABLE + PRIVACY + ["404.html", "robots.txt"] + NEW_PAGES

ng = []
for rel in MUST_EXIST:
    if not (ROOT / rel).is_file():
        ng.append(f"なくなっている: {rel}")
diff = subprocess.run(["git", "diff", "--name-only", "HEAD", "--", *IMMUTABLE], cwd=ROOT, capture_output=True, text=True).stdout.split()
ng += [f"変更されている: {p}" for p in diff]
for a in APPS:
    page_file = ROOT / f"privacy/{a}/index.html"
    src = (ROOT / f"tools/data/privacy/{a}.html").read_text(encoding="utf-8").rstrip(chr(10))
    if page_file.is_file() and src not in page_file.read_text(encoding="utf-8"):
        ng.append(f"privacy の本文が原稿と一致しない: {a}")
legacy = [l.strip() for l in (ROOT / "tools/data/legacy_urls.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
for url in legacy:
    rel = url.lstrip("/") + "index.html" if url.endswith("/") else url.lstrip("/")
    if not (ROOT / rel).is_file():
        ng.append(f"旧URLに対応するファイルがない: {url}")
cname = (ROOT / "CNAME").read_bytes()
if cname != b"lubitaworks.com":
    ng.append(f"CNAME が想定と違う: {cname!r}")

# 本番前チェック（LUBITA_PRELAUNCH=1 のとき）: 原稿・記事画像が公開リポジトリに追跡されていないこと。
# サンプルを確認用に置いている間は通常の実行では検査しない。
if os.environ.get("LUBITA_PRELAUNCH") == "1":
    sys.path.insert(0, str(ROOT / "tools"))
    from content import tracked_manuscripts
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    ng += [f"原稿・記事画像が公開リポジトリに入っている（lubita-content にだけ置く）: {p}" for p in tracked_manuscripts(tracked)]
    from render import published_images, unreferenced
    for p in unreferenced([t for t in tracked if t], published_images(ROOT)):
        print(f"警告: 公開側で追跡されている記事画像を、公開済みの記事が参照していません: {p}", file=sys.stderr)

if ng:
    print("NG\n" + "\n".join(ng))
    sys.exit(1)
print(f"OK: 保護対象 {len(MUST_EXIST)} 件・旧URL {len(legacy)} 件は無事")
