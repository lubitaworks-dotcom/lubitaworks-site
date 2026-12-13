"""一覧のページ分け（標準ライブラリのみ）。"""
from html import escape


def paginate(items: list, per_page: int) -> list[list]:
    return [items[i:i + per_page] for i in range(0, len(items), per_page)]


def page_path(base: str, n: int) -> str:
    return base if n <= 1 else f"{base}page/{n}/"


def page_title(title: str, n: int) -> str:
    return title if n <= 1 else f"{title}（{n}ページ目）"


def pager_html(base: str, current: int, total: int) -> str:
    if total <= 1:
        return ""

    def link(n: int, label: str) -> str:
        return f'<a href="{escape(page_path(base, n))}">{label}</a>'

    parts = []
    if current > 1:
        parts.append(link(current - 1, "前へ"))
    for n in range(1, total + 1):
        if n == current:
            parts.append(f'<span aria-current="page">{n}</span>')
        else:
            parts.append(link(n, str(n)))
    if current < total:
        parts.append(link(current + 1, "次へ"))
    return '<nav class="pager" aria-label="ページ送り">' + "".join(parts) + "</nav>\n"
