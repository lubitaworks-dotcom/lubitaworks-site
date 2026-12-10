"""旧 /about/。URLは守る（外部リンク・検索結果が残っている）ので、/company/（運営について）への転送ページとして作る。
本文は pages_company.py へ移した。/about/#work など、ページ内の位置つきのリンクは、JSで location.hash を引き継ぐ。"""
from lib import breadcrumb, page

HEAD = ('<meta http-equiv="refresh" content="0; url=/company/">\n'
        '<meta name="robots" content="noindex">\n')
# eval・外部読み込みなし。ハッシュがあるときだけ、位置つきで /company/ へ移動する
JS = '<script>(function(){var h=location.hash;if(h){location.replace("/company/"+h)}})();</script>'


def build():
    body = f"""<section class="blk" style="padding-top:8px">
  <h1 class="hh">移動しました</h1>
  <p>このページは「運営について」に移動しました。自動で移動しない場合は、<a href="/company/">こちらのリンク</a>から開いてください。</p>
  <p><a class="btn" href="/company/">運営についてへ</a></p>
</section>
{JS}"""
    # canonical は page(path="/company/") が出す（https://lubitaworks.com/company/）
    return {"/about/": page(title="運営についてへ移動しました", path="/company/", head_extra=HEAD, body=body,
                            crumb=breadcrumb(("about", None)),
                            desc="このページは「運営について」（/company/）に移動しました。")}
