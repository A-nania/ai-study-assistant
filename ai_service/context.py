"""Long-document context preparation for grounded Gemini tasks."""

from __future__ import annotations

from typing import Any

import streamlit as st

from ai_service.client import get_client
from core.config import GEMINI_MODEL_ID
from core.exceptions import AIServiceError
from document.chunker import DEFAULT_CHUNK_CHAR_LIMIT, chunk_pages, parse_formatted_pages

MAX_CONTEXT_CHARS = 18000


def _response_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if not text or not str(text).strip():
        raise AIServiceError("Gemini returned an empty response while preparing document context.")
    return str(text).strip()


@st.cache_data(ttl=3600, max_entries=32, show_spinner=False)
def prepare_document_context(
    formatted_text: str,
    pages: list[dict[str, Any]] | None = None,
    purpose: str = "answer questions accurately",
    max_context_chars: int = MAX_CONTEXT_CHARS,
) -> str:
    """Return a compact, page-grounded representation of the entire document.

    Short documents pass through unchanged. Long documents are mapped chunk by
    chunk, then condensed in bounded batches. Every map prompt preserves page
    labels so downstream generators can still cite original source pages.
    """
    if not formatted_text or not formatted_text.strip():
        raise ValueError("The study document contains no readable text.")
    if max_context_chars < 1000:
        raise ValueError("max_context_chars must be at least 1000.")

    page_records = pages if pages is not None else parse_formatted_pages(formatted_text)
    if not page_records:
        page_records = [{"page": 1, "text": formatted_text}]
    chunks = chunk_pages(page_records, max_chars=DEFAULT_CHUNK_CHAR_LIMIT)
    if len(chunks) <= 1 and len(formatted_text) <= max_context_chars:
        return formatted_text

    client = get_client()
    evidence_notes: list[str] = []
    for index, chunk in enumerate(chunks, start=1):
        prompt = f"""You are preparing source notes for a study assistant.
Purpose: {purpose}
This is source chunk {index} of {len(chunks)}.
Extract important definitions, facts, steps, formulas, examples, distinctions,
and relationships. Preserve exact [Page N] markers for every claim and retain
short verbatim excerpts from the original text when useful. Do not add outside
knowledge, infer missing facts, or invent page numbers. Be concise but retain
enough detail to answer a student accurately.

SOURCE CHUNK:
{chunk}

Return plain text evidence notes grouped by their original page markers."""
        try:
            response = client.models.generate_content(model=GEMINI_MODEL_ID, contents=prompt)
            evidence_notes.append(_response_text(response))
        except Exception as exc:
            if isinstance(exc, AIServiceError):
                raise
            raise AIServiceError(f"Could not process document section {index}: {exc}") from exc

    level = evidence_notes
    pass_number = 1
    while sum(len(item) for item in level) > max_context_chars:
        next_level: list[str] = []
        batch: list[str] = []
        batch_size = 0
        for note in level:
            if batch and batch_size + len(note) > DEFAULT_CHUNK_CHAR_LIMIT:
                next_level.append(_condense_batch(client, batch, purpose, pass_number))
                batch, batch_size = [], 0
            batch.append(note)
            batch_size += len(note)
        if batch:
            next_level.append(_condense_batch(client, batch, purpose, pass_number))
        if len(next_level) >= len(level):
            break
        level = next_level
        pass_number += 1

    result = "\n\n".join(level)
    if len(result) > max_context_chars:
        result = _condense_batch(client, [result], purpose, pass_number)
    if len(result) > max_context_chars:
        raise AIServiceError(
            "The document is too large to condense safely for this task. "
            "Try a smaller selection or split the document into parts."
        )
    return result


def _condense_batch(client, notes: list[str], purpose: str, pass_number: int) -> str:
    combined = "\n\n".join(notes)
    prompt = f"""Condense these source-grounded study notes for the purpose: {purpose}.
Condensation pass: {pass_number}.
Keep important facts, definitions, formulas, examples, and distinctions. Preserve
all original [Page N] references next to claims they support, along with short
verbatim quotations. Do not invent facts or page numbers. Remove repetition only;
do not discard unique concepts.

NOTES:
{combined}

Return concise plain text grouped by source page."""
    try:
        response = client.models.generate_content(model=GEMINI_MODEL_ID, contents=prompt)
        return _response_text(response)
    except Exception as exc:
        if isinstance(exc, AIServiceError):
            raise
        raise AIServiceError(f"Could not condense document context: {exc}") from exc
