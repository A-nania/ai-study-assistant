"""Page-aware chunking that never drops oversized pages or document tails."""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

DEFAULT_CHUNK_CHAR_LIMIT = 18000


def _split_text(text: str, limit: int) -> list[str]:
    """Split long text near paragraph/sentence/word boundaries without loss."""
    remaining = text.strip()
    pieces: list[str] = []
    while len(remaining) > limit:
        cut = remaining.rfind("\n\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind(". ", 0, limit)
            if cut >= limit // 2:
                cut += 1
        if cut < limit // 2:
            cut = remaining.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        piece = remaining[:cut].strip()
        if piece:
            pieces.append(piece)
        remaining = remaining[cut:].strip()
    if remaining:
        pieces.append(remaining)
    return pieces


def chunk_pages(
    pages: list[dict[str, Any]], max_chars: int = DEFAULT_CHUNK_CHAR_LIMIT
) -> list[str]:
    """Create chunks under max_chars, preserving every page marker and text span.

    A single page longer than max_chars is split into multiple chunks carrying
    the same original page number. No source text is intentionally discarded.
    """
    if max_chars < 256:
        raise ValueError("max_chars must be at least 256.")

    chunks: list[str] = []
    current_blocks: list[str] = []
    current_size = 0

    for page in pages:
        page_number = int(page["page"])
        text = str(page.get("text", "")).strip()
        if not text:
            continue
        marker = f"[Page {page_number}]\n"
        available = max_chars - len(marker)
        segments = _split_text(text, available)

        for segment in segments:
            block = marker + segment
            if current_blocks and current_size + len(block) + 2 > max_chars:
                chunks.append("\n\n".join(current_blocks))
                current_blocks = []
                current_size = 0
            current_blocks.append(block)
            current_size += len(block) + 2

    if current_blocks:
        chunks.append("\n\n".join(current_blocks))
    return chunks


def parse_formatted_pages(formatted_text: str) -> list[dict[str, Any]]:
    """Recover page records from text formatted by format_pages_for_llm()."""
    matches = list(re.finditer(r"(?m)^\[Page\s+(\d+)\]\s*$", formatted_text))
    pages: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(formatted_text)
        page_text = formatted_text[start:end].strip()
        if page_text:
            pages.append({"page": int(match.group(1)), "text": page_text})
    return pages


def iter_chunks(pages: list[dict[str, Any]], max_chars: int = DEFAULT_CHUNK_CHAR_LIMIT) -> Iterable[str]:
    """Iterator form for callers that prefer streaming over a materialized list."""
    yield from chunk_pages(pages, max_chars=max_chars)
