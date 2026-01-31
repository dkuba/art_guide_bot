import re


def strip_links(text: str) -> str:
    # 1) [текст](url) -> текст
    text = re.sub(r'\[([^\]]+)\]\((?:https?|ftp)://[^\s)]+?\)', r'\1', text, flags=re.I)
    # 2) <https://...> -> удалить
    text = re.sub(r'<(?:https?|ftp)://[^>\s]+>', '', text, flags=re.I)
    # 3) голые URL -> удалить
    text = re.sub(r'(?<!\()(?<!\[)(?:https?|ftp)://\S+', '', text, flags=re.I)

    # 4) Удалить ЛЮБОЙ скобочный блок с доменом внутри, например (site.ru), (источник: example.com/abc)
    domain_pat = r'(?:[a-z0-9-]+\.)+[a-z]{2,}'  # примитивный детектор домена
    text = re.sub(rf'\s*\((?=[^)]*\b{domain_pat}\b)[^)]*\)\s*', ' ', text, flags=re.I)

    # 5) Подчистить двойные пробелы и пробелы перед пунктуацией
    text = re.sub(r'\s+([,.;:!?])', r'\1', text)
    text = re.sub(r'\s{2,}', ' ', text).strip()
    return text
