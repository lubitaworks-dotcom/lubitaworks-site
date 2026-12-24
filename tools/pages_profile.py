"""るびるびたのページ /rubirubita/（紹介・お助け役のルビタ・このサイトの読み方・おたより・X）。
「るびるびた」はペンネーム（書き手）、「ルビタ」はお助けキャラ（自動コンテンツの名義）。混ぜない。"""
from __future__ import annotations

from html import escape as e
from pathlib import Path

from lib import MAIL, SNS, breadcrumb, page
from site_parts import load_programs


def build(programs_path: Path | None = None) -> dict[str, str]:
    progs = "".join(
        f'<li><a href="/series/{e(p.slug)}/"><b>{e(p.name)}</b><span>{e(p.lead)}</span></a></li>'
        for p in load_programs(programs_path))
    sns = "".join(f'<a class="prof-x" href="{url}" rel="noopener">{icon}<span>{name}</span></a>' for name, url, icon in SNS)
    body = f"""<article class="prof">
  <div class="tag">ABOUT</div>
  <h1 class="hh">るびるびたって？</h1>
  <div class="prof-top">
    <img class="prof-img" src="/assets/img/rubirubita.jpg" alt="ランプの灯りの下、開いたノートの上に置かれた万年筆とルビー色の宝石" width="240" height="240">
    <div>
      <p class="prof-lead">このサイトの管理人。アプリやLINEスタンプをつくりながら、コラムや連載を、すこしずつ綴っています。</p>
      <p>名前は、映画手法の“ルビッチタッチ”から。ちょっとしたひと工夫で、ふっと笑顔になれるような読みものを、ひとつずつ届けたいと思っています。</p>
    </div>
  </div>

  <h2 class="prof-h">お助け役のルビタ</h2>
  <div class="prof-rubita">
    <img class="rubi-pix" src="/assets/img/rubita3d/normal-256.webp" alt="ロボのキャラクター「ルビタ」" width="100" height="100">
    <p>ルビタは、このサイトのお助けキャラ。サイトの案内や、自動で出るお知らせなどを手伝っています。また「今日の1カット」では、自ら演技もしています。</p>
  </div>

  <h2 class="prof-h">このサイトの読み方</h2>
  <ul class="prof-read">
    <li><a href="/column/"><b>コラム</b><span>るびるびたが、思いついたときに書く小さな読みもの。</span></a></li>
    <li><a href="/cut/"><b>今日の1カット</b><span>映画のワンシーンを、ひとことと一枚の絵で。</span></a></li>
    {progs}
  </ul>

  <h2 class="prof-h">おたより</h2>
  <div class="prof-box">
    <p>おたよりは、メールで受け付けています。</p>
    <a class="btn" href="mailto:{MAIL}">おたよりを送る</a>
  </div>

  <h2 class="prof-h">SNS</h2>
  <p class="prof-sns">{sns}</p>
</article>"""
    return {"/rubirubita/": page(title="るびるびたって？", path="/rubirubita/", body=body,
                                 crumb=breadcrumb(("るびるびた", None)),
                                 desc="このサイトで毎日の読みものを書いている、るびるびたの紹介ページ。お助け役のルビタ、このサイトの読み方、おたよりの送り先。")}
