"""Utilities for checking AI-generated page citations and quoted evidence."""

from __future__ import annotations

import re
from typing import Any


def normalize_quote(value: str) -> str:
    """Normalize whitespace and common Unicode punctuation for quote matching."""
    value = value.casefold().replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", value).strip()


def verify_quote_in_page(
    quote: str, page_num: int, pages: list[dict[str, Any]], min_words: int = 3
) -> bool:
    """Return True only when a meaningful normalized quote occurs on its cited page."""
    if not quote or len(quote.strip()) < 8:
        return False
    page_text = next(
        (str(page.get("text", "")) for page in pages if int(page["page"]) == int(page_num)),
        "",
    )
    if not page_text:
        return False
    normalized_quote = normalize_quote(quote)
    normalized_page = normalize_quote(page_text)
    if normalized_quote in normalized_page:
        return True

    # PDF extraction may introduce line-break hyphenation. Retry after joining
    # alphabetic words split by a hyphen at a line boundary.
    dehyphenated_quote = re.sub(r"(?<=[a-z])[-\u2010]\s+(?=[a-z])", "", normalized_quote)
    dehyphenated_page = re.sub(r"(?<=[a-z])[-\u2010]\s+(?=[a-z])", "", normalized_page)
    if dehyphenated_quote in dehyphenated_page:
        return True

    # Avoid treating tiny generic phrases as reliable evidence.
    return len(normalized_quote.split()) >= min_words and False


def validate_source_pages(page_numbers: list[int], pages: list[dict[str, Any]]) -> list[int]:
    """Keep only citations that refer to actual extracted source pages."""
    valid = {int(page["page"]) for page in pages}
    return list(dict.fromkeys(int(number) for number in page_numbers if int(number) in valid))
