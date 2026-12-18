
"""
ai.py
-----
Centralized Gemini integration for StudyLab.

Responsibilities:
- Gemini client creation and API configuration
- Retry handling for temporary API failures
- Safe JSON parsing and Pydantic validation
- Long-document chunking and session-level context caching
- Page citation verification
- Study feature generation
- Audio recap generation
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import random
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

import numpy as np
import streamlit as st
from google import genai
from google.genai import types
from gtts import gTTS
from pydantic import BaseModel, ValidationError

import prompts
from config import get_api_key, settings
from core.errors import AIServiceError
from prompts import SOURCE_CONTENT_SYSTEM_INSTRUCTION
from schemas import (
    ConceptMap,
    DocumentSummary,
    FeynmanGrade,
    FlashcardSet,
    NotesDiffReport,
    QuizSet,
)

logger = logging.getLogger(__name__)


MODEL_ID = settings.model_id
CHUNK_CHAR_LIMIT = settings.chunk_char_limit
CONTEXT_PREPARATION_WORKERS = 2
# Upper bound on Gemini requests used to condense one long document. Very
# long documents get larger sections instead of more requests.
MAX_CONTEXT_CHUNKS = 12
# Student notes longer than this are shortened before comparison.
MAX_NOTES_CHARS = 12_000
MAX_RETRIES = settings.max_retries

T = TypeVar("T", bound=BaseModel)



# ---------------------------------------------------------
# Gemini client and reliability
# ---------------------------------------------------------

def get_client() -> genai.Client:
    """Create an authenticated Gemini client with a bounded request timeout."""
    return genai.Client(
        api_key=get_api_key(),
        http_options=types.HttpOptions(timeout=settings.request_timeout_ms),
    )


_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_RETRYABLE_CODE_RE = re.compile(r"\b(?:429|500|502|503|504)\b")


def _is_retryable_error(error: Exception) -> bool:
    """Identify temporary API failures that are safe to retry."""

    for attribute in ("status_code", "code"):
        value = getattr(error, attribute, None)
        if isinstance(value, int) and not isinstance(value, bool):
            return value in _RETRYABLE_STATUS_CODES

    message = str(error).lower()

    # Match status codes as whole numbers, so text such as "5000 tokens"
    # is not mistaken for an HTTP 500 error.
    if _RETRYABLE_CODE_RE.search(message):
        return True

    retryable_terms = (
        "unavailable",
        "resource exhausted",
        "resource_exhausted",
        "deadline_exceeded",
        "too many requests",
        "rate limit",
        "deadline exceeded",
        "timed out",
        "timeout",
        "temporarily",
        "connection reset",
        "connection error",
    )

    return any(term in message for term in retryable_terms)



def _friendly_ai_error(error: Exception) -> str:
    """Convert provider exceptions into safe, actionable user messages."""

    message = str(error).lower()
    status_code = getattr(error, "status_code", None)

    if status_code in (401, 403) or any(
        term in message for term in ("api key", "unauthorized", "permission denied")
    ):
        return (
            "Gemini authentication failed. Check that GEMINI_API_KEY is "
            "configured correctly, then try again."
        )

    if status_code == 429 or any(
        term in message for term in ("429", "resource exhausted", "rate limit", "quota")
    ):
        return (
            "Gemini's usage limit has been reached. Wait a little while "
            "before trying again."
        )

    if any(
        term in message for term in ("timeout", "timed out", "deadline exceeded")
    ):
        return (
            "The Gemini request timed out. Please try again. If the problem "
            "continues, try a smaller document or a shorter request."
        )

    if any(
        term in message for term in ("connection", "network", "dns", "socket")
    ):
        return (
            "StudyLab couldn't connect to Gemini. Check your internet "
            "connection and try again."
        )

    if status_code in (500, 502, 503, 504) or any(
        code in message for code in ("500", "502", "503", "504", "unavailable")
    ):
        return "Gemini is temporarily unavailable. Please wait briefly and try again."

    return "Gemini couldn't complete this request. Please try again."


def _final_retry_message(error: Exception | None) -> str:
    """Message after the last retry: keep a usage-limit error recognisable."""
    if error is not None and _friendly_ai_error(error).startswith("Gemini's usage limit"):
        return _friendly_ai_error(error)
    return _temporary_failure_message()


def _temporary_failure_message() -> str:
    """Return a provider-independent message after retries are exhausted."""
    return (
        "Gemini is still unavailable after several attempts. "
        "Your previous successful results have not been changed. "
        "Please wait briefly and retry."
    )

def _retry_delay(attempt: int) -> float:
    """Exponential backoff with a small random delay."""

    base_delay = min(2 ** attempt, 8)
    jitter = random.uniform(0.2, 0.7)

    return base_delay + jitter


def _show_retry_feedback(
    attempt: int,
    delay: float,
    operation: str,
) -> None:
    """Show a visible retry notice when running inside Streamlit."""

    message = (
        f"Gemini is temporarily busy while {operation}. "
        f"Retrying in {delay:.1f} seconds "
        f"(attempt {attempt + 2} of {MAX_RETRIES})..."
    )

    try:
        st.warning(message, icon="⚠️")
    except Exception:
        # Generation functions are also used by tests and command-line checks.
        pass


def _generate_text(
    client: genai.Client,
    prompt: str,
    *,
    json_mode: bool = False,
    show_retry_feedback: bool = True,
) -> str:
    """
    Generate text with bounded retries.

    JSON mode requests JSON output without passing a Pydantic
    response_schema to Gemini.
    """

    config_options = {
        "system_instruction": SOURCE_CONTENT_SYSTEM_INSTRUCTION,
        "temperature": 0.2 if json_mode else 0.4,
    }
    if json_mode:
        config_options["response_mime_type"] = "application/json"
    config = types.GenerateContentConfig(**config_options)

    last_error = None

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=prompt,
                config=config,
            )

            text = response.text

            if not text or not text.strip():
                raise ValueError("Gemini returned an empty response.")

            return text.strip()

        except Exception as error:
            last_error = error

            if not _is_retryable_error(error):
                raise AIServiceError(_friendly_ai_error(error)) from error

            if attempt == MAX_RETRIES - 1:
                break

            delay = _retry_delay(attempt)

            if show_retry_feedback:
                _show_retry_feedback(
                    attempt,
                    delay,
                    "generating your study content",
                )

            time.sleep(delay)

    raise AIServiceError(_final_retry_message(last_error)) from last_error


def _parse_json_response(raw_text: str) -> dict:
    """Parse a JSON object, tolerating fences and harmless surrounding text."""

    cleaned = (raw_text or "").strip().lstrip("\ufeff")
    decoder = json.JSONDecoder()

    candidates = [cleaned]
    fenced = re.search(
        r"```(?:json)?\s*(.*?)\s*```",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fenced:
        candidates.insert(0, fenced.group(1).strip())

    for candidate in candidates:
        try:
            result = json.loads(candidate)
        except json.JSONDecodeError:
            result = None

        if isinstance(result, dict):
            return result

        for index, character in enumerate(candidate):
            if character != "{":
                continue
            try:
                result, _ = decoder.raw_decode(candidate[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict):
                return result

    raise ValueError(
        "Gemini returned invalid JSON. Please try generating again."
    )


def _generate_structured(
    client: genai.Client,
    prompt: str,
    schema: type[T],
) -> T:
    """Generate structured output, retrying once for malformed model output."""

    last_error: Exception | None = None

    for attempt in range(2):
        retry_instruction = ""
        if attempt:
            detail = str(last_error or "The previous response was invalid.")[:1200]
            retry_instruction = (
                "\n\nYour previous response could not be parsed or validated. "
                "Return one complete JSON object only. Do not use Markdown fences, "
                "comments, or introductory text. Correct these validation issues: "
                f"{detail}\n"
            )

        try:
            raw_text = _generate_text(
                client,
                prompt + retry_instruction,
                json_mode=True,
            )
            data = _parse_json_response(raw_text)
            return schema.model_validate(data)
        except (ValueError, ValidationError) as error:
            last_error = error

    raise AIServiceError(
        "Gemini returned an invalid study-content format twice. "
        "Your previous successful results have not been changed. Please retry."
    ) from last_error


# ---------------------------------------------------------
# Document chunking and context preparation
# ---------------------------------------------------------

def chunk_pages(
    pages: list[dict],
    max_chars: int = CHUNK_CHAR_LIMIT,
) -> list[str]:
    """
    Split documents into page-marked chunks.

    Individual oversized pages are split without dropping text.
    """

    if max_chars < 100:
        raise ValueError("Chunk size must be at least 100 characters.")

    chunks: list[str] = []
    current_parts: list[str] = []
    current_length = 0

    for page in pages:
        page_number = page["page"]
        page_text = str(page["text"]).strip()

        if not page_text:
            continue

        marker = f"[Page {page_number}]\n"
        available = max_chars - len(marker)

        if available <= 0:
            raise ValueError("Chunk size is too small for page markers.")

        segments = [
            page_text[index:index + available]
            for index in range(0, len(page_text), available)
        ]

        for segment_index, segment in enumerate(segments, start=1):
            if len(segments) > 1:
                block = (
                    f"[Page {page_number}, Part {segment_index}]\n"
                    f"{segment}"
                )
            else:
                block = f"{marker}{segment}"

            if current_parts and current_length + len(block) + 2 > max_chars:
                chunks.append("\n\n".join(current_parts))
                current_parts = []
                current_length = 0

            current_parts.append(block)
            current_length += len(block) + 2

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks


def _get_context_cache() -> dict:
    """
    Get a cache belonging to the current Streamlit session.

    This prevents one user's document context from being shared
    with another user's session.
    """

    if "_studylab_context_cache" not in st.session_state:
        st.session_state["_studylab_context_cache"] = {}

    return st.session_state["_studylab_context_cache"]


def _prepare_long_context(
    client: genai.Client,
    formatted_text: str,
    pages: list[dict] | None = None,
) -> str:
    """
    Prepare long documents for Gemini.

    Short documents pass through unchanged.

    Long documents are processed in sections. Their condensed
    context is cached for reuse by other study features.
    """

    if len(formatted_text) <= CHUNK_CHAR_LIMIT:
        return formatted_text

    cache_key = hashlib.sha256(
        f"{MODEL_ID}:{CHUNK_CHAR_LIMIT}:{formatted_text}".encode()
    ).hexdigest()

    try:
        cache = _get_context_cache()

        if cache_key in cache:
            return cache[cache_key]
    except Exception:
        cache = None

    # Grow the section size for very long documents so the number of Gemini
    # requests stays bounded (about MAX_CONTEXT_CHUNKS) instead of growing
    # with document length.
    chunk_limit = max(
        CHUNK_CHAR_LIMIT,
        -(-len(formatted_text) // MAX_CONTEXT_CHUNKS),
    )

    if pages:
        chunks = chunk_pages(pages, max_chars=chunk_limit)
    else:
        chunks = [
            formatted_text[index:index + chunk_limit]
            for index in range(0, len(formatted_text), chunk_limit)
        ]

    def summarize_chunk(item: tuple[int, str]) -> str:
        index, chunk = item
        prompt = prompts.section_notes_prompt(chunk, index, len(chunks))
        return _generate_text(
            client,
            prompt,
            show_retry_feedback=False,
        )

    # Two concurrent requests reduce the serial wait for long documents while
    # keeping provider pressure modest. executor.map preserves source order.
    worker_count = min(CONTEXT_PREPARATION_WORKERS, len(chunks))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        notes = list(executor.map(
            summarize_chunk,
            enumerate(chunks, start=1),
        ))

    prepared_context = "\n\n".join(notes)

    if cache is not None:
        # Keep the cache small to avoid unnecessary session memory use.
        if len(cache) >= 3:
            oldest_key = next(iter(cache))
            cache.pop(oldest_key, None)

        cache[cache_key] = prepared_context

    return prepared_context


def verify_quote_in_page(
    quote: str,
    page_num: int,
    pages: list[dict],
) -> bool:
    """Check whether an AI-provided quotation exists on its cited page."""

    if not quote or len(quote.strip()) < 8:
        return False

    page_text = next(
        (page["text"] for page in pages if page["page"] == page_num),
        "",
    )

    if not page_text:
        return False

    def normalize(value: str) -> str:
        return re.sub(r"\s+", " ", value.strip().lower())

    return normalize(quote) in normalize(page_text)



# ---------------------------------------------------------
# Lightweight page-level retrieval for long documents
# ---------------------------------------------------------

_RETRIEVAL_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_+-]{1,}", re.IGNORECASE)
_RETRIEVAL_STOPWORDS = {
    # Common function words carry little topical meaning. Filtering them
    # prevents generic overlap (for example, "is", "the", or "of") from
    # making an unrelated page look relevant to an out-of-scope question.
    "a", "about", "after", "again", "also", "among", "an", "and", "are",
    "as", "at", "because", "been", "before", "being", "between", "both",
    "but", "by", "can", "could", "did", "do", "does", "during", "each",
    "explain", "few", "for", "from", "had", "has", "have", "he", "her",
    "here", "him", "his", "how", "i", "if", "in", "into", "is", "it",
    "its", "may", "me", "more", "most", "my", "no", "nor", "not", "of",
    "on", "once", "only", "or", "other", "our", "out", "over", "own",
    "same", "she", "so", "some", "such", "than", "that", "the", "their",
    "them", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "up", "us", "using", "very", "was", "we", "were",
    "what", "when", "where", "which", "while", "why", "will", "with",
    "would", "you", "your",
}


def _retrieval_tokens(text: str) -> list[str]:
    """Tokenize text consistently for the small in-memory TF-IDF index."""
    return [
        token.lower()
        for token in _RETRIEVAL_TOKEN_RE.findall(text or "")
        if token.lower() not in _RETRIEVAL_STOPWORDS
    ]


# Ordinary PDF pages fit in one passage; only unusually long pages, such as
# a whole DOCX or TXT file stored as page 1, are split.
RETRIEVAL_PASSAGE_CHARS = 4_000


# Neighbouring passages share about 10% of their text, so an idea that falls
# on a split point still appears whole in at least one passage.
RETRIEVAL_OVERLAP_CHARS = 400


def _split_into_passages(
    text: str,
    max_chars: int,
    overlap_chars: int = 0,
) -> list[str]:
    """
    Split text into passages of at most max_chars, preferring word breaks.

    Each passage after the first starts overlap_chars before the previous one
    ended (at a word boundary), so neighbouring passages share some text.
    """
    text = text.strip()
    passages: list[str] = []
    start = 0

    while len(text) - start > max_chars:
        end = text.rfind(" ", start, start + max_chars + 1)
        if end <= start:
            end = start + max_chars
        passages.append(text[start:end].strip())

        next_start = end - overlap_chars
        if overlap_chars and next_start > start:
            word_break = text.find(" ", next_start, end)
            if word_break != -1:
                next_start = word_break + 1
        if next_start <= start:
            next_start = end
        start = next_start

    tail = text[start:].strip()
    if tail:
        passages.append(tail)

    return passages


def _retrieval_passages(
    pages: list[dict],
    passage_chars: int = RETRIEVAL_PASSAGE_CHARS,
) -> list[dict]:
    """
    Turn pages into rankable passages in document order.

    Short pages stay whole. Oversized pages, such as a whole DOCX or TXT file
    stored as page 1, are split into parts so that text far into the page can
    still be retrieved. Every part keeps its real page number and the plain
    [Page X] marker, so citations keep the exact format the app expects.
    """
    passages: list[dict] = []

    for page in pages:
        text = str(page.get("text", "")).strip()
        if not text:
            continue

        page_number = int(page["page"])
        marker = f"[Page {page_number}]\n"

        parts = _split_into_passages(text, passage_chars, RETRIEVAL_OVERLAP_CHARS)
        for part in parts:
            passages.append({"page": page_number, "marker": marker, "text": part})

    return passages


def retrieve_relevant_pages(
    pages: list[dict],
    query: str,
    max_chars: int = CHUNK_CHAR_LIMIT,
    *,
    include_page_numbers: bool = False,
    sample_when_no_match: bool = True,
) -> str | tuple[str, list[int]]:
    """
    Select the most relevant page passages using NumPy TF-IDF cosine
    similarity. Passages are ranked across the entire document, then restored
    to original order. Every selected passage keeps its page marker.

    When no passage shares a word with the query, broad features get pages
    sampled across the whole document; with sample_when_no_match=False the
    result is empty instead, so a question the document does not cover can be
    answered honestly.
    """
    if max_chars < 200:
        raise ValueError("Retrieval context budget must be at least 200 characters.")

    usable = _retrieval_passages(pages)
    if not usable:
        return ("", []) if include_page_numbers else ""

    query_tokens = _retrieval_tokens(query)
    page_tokens = [_retrieval_tokens(page["text"]) for page in usable]
    if not query_tokens:
        scores = np.zeros(len(usable), dtype=np.float32)
    else:
        # The index only needs query terms, keeping memory proportional to
        # page_count × query_terms rather than page_count × full_vocabulary.
        vocabulary = sorted(set(query_tokens))
        token_index = {token: index for index, token in enumerate(vocabulary)}
        matrix = np.zeros((len(usable), len(vocabulary)), dtype=np.float32)
        document_frequency = np.zeros(len(vocabulary), dtype=np.float32)

        for row, tokens in enumerate(page_tokens):
            counts = {}
            for token in tokens:
                column = token_index.get(token)
                if column is not None:
                    counts[column] = counts.get(column, 0) + 1
            for column, count in counts.items():
                matrix[row, column] = 1.0 + np.log(float(count))
                document_frequency[column] += 1.0

        inverse_document_frequency = np.log(
            (len(usable) + 1.0) / (document_frequency + 1.0)
        ) + 1.0
        matrix *= inverse_document_frequency

        query_vector = np.zeros(len(vocabulary), dtype=np.float32)
        query_counts = {}
        for token in query_tokens:
            column = token_index[token]
            query_counts[column] = query_counts.get(column, 0) + 1
        for column, count in query_counts.items():
            query_vector[column] = (1.0 + np.log(float(count))) * inverse_document_frequency[column]

        page_norms = np.linalg.norm(matrix, axis=1)
        query_norm = float(np.linalg.norm(query_vector))
        denominator = page_norms * query_norm
        scores = np.divide(
            matrix @ query_vector,
            denominator,
            out=np.zeros(len(usable), dtype=np.float32),
            where=denominator > 0,
        )

    if not np.any(scores > 0) and not sample_when_no_match:
        # Nothing in the document shares a meaningful word with the query.
        # Returning nothing lets the caller say the document does not cover
        # it, instead of handing the model unrelated pages.
        return ("", []) if include_page_numbers else ""

    if not np.any(scores > 0):
        # No lexical overlap: spread the context budget across the whole book
        # instead of silently biasing toward its opening pages.
        sample_count = min(len(usable), max(1, max_chars // 1_200))
        ranked_indices = np.linspace(
            0, len(usable) - 1, num=sample_count, dtype=int
        ).tolist()
    else:
        # Do not fill unused context with unrelated zero-score pages.
        # A strong match near the end of a document should stay focused.
        ranked_indices = np.flatnonzero(scores > 0).tolist()
        ranked_indices.sort(key=lambda index: (-float(scores[index]), index))

    selected: list[tuple[int, str]] = []
    used_chars = 0
    for index in ranked_indices:
        page = usable[index]
        marker = page["marker"]
        available = max_chars - used_chars - len(marker) - 2
        if available <= 0:
            break

        page_text = page["text"]
        if len(page_text) > available:
            if available < 120:
                continue
            page_text = page_text[:available].rsplit(" ", 1)[0]

        block = marker + page_text
        selected.append((index, block))
        used_chars += len(block) + 2

    # A long page can contribute several passages; report each page once.
    ranked_page_numbers = list(dict.fromkeys(
        usable[index]["page"] for index, _ in selected
    ))
    selected.sort(key=lambda item: item[0])
    passages = "\n\n".join(block for _, block in selected)
    if include_page_numbers:
        return passages, ranked_page_numbers
    return passages


def _resolve_document_pages(pages: list[dict] | None = None) -> list[dict] | None:
    """Use explicitly supplied pages or the active document in this session."""
    if pages is not None:
        return pages
    try:
        active_pages = st.session_state.get("pages")
        return active_pages if isinstance(active_pages, list) else None
    except Exception:
        return None


def drop_unknown_page_references(result: BaseModel, pages: list[dict] | None) -> int:
    """Remove items and page numbers that cite pages missing from the document.

    Use only where list items are independent (summary entries, note gaps,
    grading evidence), so one wrong page number does not discard the whole
    result. Slides often print their own numbers, which can differ from the
    document's page order. Raises if a non-empty list would be left empty.
    Returns how many references were removed.
    """
    if not pages:
        return 0

    valid_pages = {int(page["page"]) for page in pages if page.get("page") is not None}
    removed = 0
    for name, value in result:
        if not isinstance(value, list) or not value:
            continue
        if name == "source_pages":
            kept = [
                number for number in value
                if isinstance(number, int) and not isinstance(number, bool)
                and number in valid_pages
            ]
        else:
            kept = [
                item for item in value
                if not (
                    isinstance(item, BaseModel)
                    and isinstance(getattr(item, "source_page", None), int)
                    and item.source_page not in valid_pages
                )
            ]
        if len(kept) == len(value):
            continue
        if not kept:
            raise AIServiceError(
                "The generated result cited pages that do not exist in your document. Please try again."
            )
        removed += len(value) - len(kept)
        setattr(result, name, kept)

    if removed:
        logger.warning(
            "Removed %s generated item(s) citing pages absent from the document.",
            removed,
        )
    return removed


def validate_source_references(result: BaseModel, pages: list[dict] | None) -> None:
    """Reject citations to pages absent from the uploaded document.

    Summary quotations receive a stricter exact-text check against their cited
    page. Other feature citations are checked against the original page map.
    """
    if not pages:
        return

    page_map = {
        int(page["page"]): str(page.get("text", ""))
        for page in pages
        if page.get("page") is not None
    }

    def inspect(value):
        if isinstance(value, dict):
            page_number = value.get("source_page")
            if page_number is not None:
                try:
                    page_number = int(page_number)
                except (TypeError, ValueError) as error:
                    raise AIServiceError(
                        "The generated result contained an invalid source page. Please try again."
                    ) from error
                if page_number not in page_map:
                    raise AIServiceError(
                        "The generated result cited a page that does not exist in your document. Please try again."
                    )
                quote = value.get("quote")
                if quote and not verify_quote_in_page(quote, page_number, pages):
                    raise AIServiceError(
                        "A generated quotation could not be verified against its cited page. Please regenerate this result."
                    )
            source_pages = value.get("source_pages")
            if isinstance(source_pages, list):
                for number in source_pages:
                    if not isinstance(number, int) or number not in page_map:
                        raise AIServiceError(
                            "The generated result cited a page that does not exist in your document. Please try again."
                        )
            for child in value.values():
                inspect(child)
        elif isinstance(value, list):
            for child in value:
                inspect(child)

    inspect(result.model_dump())


def _prepare_feature_context(
    client: genai.Client,
    formatted_text: str,
    query: str,
    pages: list[dict] | None = None,
    max_chars: int = CHUNK_CHAR_LIMIT,
) -> str:
    """
    Prepare context for a targeted feature. Long documents use page retrieval;
    callers without page records retain the lossless chunk/map-reduce fallback.
    """
    if len(formatted_text) <= max_chars:
        return formatted_text

    document_pages = _resolve_document_pages(pages)
    if document_pages:
        return retrieve_relevant_pages(document_pages, query, max_chars=max_chars)

    return _prepare_long_context(client, formatted_text)


# ---------------------------------------------------------
# Summary
# ---------------------------------------------------------

def generate_summary(
    formatted_text: str,
    pages: list[dict] | None = None,
) -> DocumentSummary:
    """Generate a structured, page-cited study guide."""

    client = get_client()

    source = _prepare_long_context(
        client,
        formatted_text,
        pages,
    )

    document_pages = pages or _resolve_document_pages()
    page_numbers = [
        int(page["page"]) for page in document_pages or [] if page.get("page") is not None
    ]
    prompt = prompts.summary_prompt(source, page_numbers)

    result = _generate_structured(client, prompt, DocumentSummary)

    # Quotes are supplementary evidence, not required summary content. Gemini
    # can occasionally alter punctuation or OCR spacing while copying a quote.
    # Never display an unverified quote: omit it and retain the validated page
    # reference and source-grounded explanation instead of failing the summary.
    if document_pages:
        for item in [*result.key_terms, *result.sections]:
            if item.quote and not verify_quote_in_page(
                item.quote,
                item.source_page,
                document_pages,
            ):
                item.quote = ""

    result._removed_page_references = drop_unknown_page_references(result, document_pages)
    validate_source_references(result, document_pages)
    return result


# ---------------------------------------------------------
# Concept mind map
# ---------------------------------------------------------

def generate_concept_map(
    formatted_text: str,
    pages: list[dict] | None = None,
) -> ConceptMap:
    """Generate concepts and relationships from relevant pages across the document."""

    client = get_client()
    source = _prepare_feature_context(
        client,
        formatted_text,
        "core concepts definitions theories methods processes examples relationships",
        pages,
    )

    prompt = prompts.concept_map_prompt(source)

    result = _generate_structured(client, prompt, ConceptMap)

    node_ids = {node.id for node in result.nodes}

    if len(node_ids) != len(result.nodes):
        raise ValueError("Mind map contains duplicate node IDs.")

    for edge in result.edges:
        if edge.source not in node_ids or edge.target not in node_ids:
            raise ValueError("Mind map contains an invalid relationship.")

    return result


# ---------------------------------------------------------
# Socratic tutor
# ---------------------------------------------------------

def _build_tutor_prompt(
    formatted_text: str,
    chat_history: list[dict],
    user_message: str,
) -> str:
    """Build a detailed Socratic tutor prompt."""

    history_text = "\n".join(
        f"{message['role'].upper()}: {message['content']}"
        for message in chat_history[-8:]
    )

    return prompts.tutor_prompt(formatted_text, history_text, user_message)


def teach_back_chat_stream(
    formatted_text: str,
    chat_history: list[dict],
    user_message: str,
    pages: list[dict] | None = None,
):
    """Stream a detailed Socratic tutor response from Gemini."""

    client = get_client()

    history_query = " ".join(
        str(message.get("content", "")) for message in chat_history[-6:]
    )
    source = _prepare_feature_context(
        client,
        formatted_text,
        f"{user_message} {history_query}",
        pages,
    )

    prompt = _build_tutor_prompt(
        source,
        chat_history,
        user_message,
    )

    for attempt in range(MAX_RETRIES):
        received_content = False

        try:
            stream = client.models.generate_content_stream(
                model=MODEL_ID,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.5,
                    system_instruction=SOURCE_CONTENT_SYSTEM_INSTRUCTION,
                ),
            )

            for chunk in stream:
                if chunk.text:
                    received_content = True
                    yield chunk.text

            return

        except Exception as error:
            # Never retry after displaying partial content.
            # Doing so could duplicate the tutor's answer.
            if received_content:
                raise AIServiceError(
                    "The tutor connection was interrupted after a partial response. "
                    "Send your message again to continue."
                ) from error

            if not _is_retryable_error(error):
                raise AIServiceError(_friendly_ai_error(error)) from error

            if attempt == MAX_RETRIES - 1:
                raise AIServiceError(_final_retry_message(error)) from error

            delay = _retry_delay(attempt)

            _show_retry_feedback(
                attempt,
                delay,
                "connecting to the tutor",
            )

            time.sleep(delay)


# ---------------------------------------------------------
# Feynman teach-back evaluation
# ---------------------------------------------------------

def grade_feynman_explanation(
    formatted_text: str,
    topic: str,
    user_explanation: str,
    pages: list[dict] | None = None,
) -> FeynmanGrade:
    """Evaluate a student's own-words explanation against the source."""

    client = get_client()
    source = _prepare_feature_context(
        client,
        formatted_text,
        f"{topic} {user_explanation}",
        pages,
    )

    prompt = prompts.feynman_grade_prompt(source, topic, user_explanation)

    result = _generate_structured(client, prompt, FeynmanGrade)
    drop_unknown_page_references(result, pages or _resolve_document_pages())
    validate_source_references(result, pages or _resolve_document_pages())

    if not 1 <= result.score <= 10:
        raise ValueError("Feynman score must be between 1 and 10.")

    return result


# ---------------------------------------------------------
# Quiz
# ---------------------------------------------------------

def _validate_quiz(
    quiz: QuizSet,
    expected_questions: int | None = None,
) -> None:
    """Validate quiz structure and answer indexes."""

    if not quiz.questions:
        raise ValueError("Quiz returned zero questions.")

    if expected_questions is not None:
        if len(quiz.questions) != expected_questions:
            raise ValueError(
                f"Expected {expected_questions} questions, "
                f"but received {len(quiz.questions)}."
            )

    for question in quiz.questions:
        if len(question.options) != 4:
            raise ValueError(
                f"Question '{question.question[:30]}...' "
                "must have exactly four options."
            )

        if not 0 <= question.correct_index <= 3:
            raise ValueError(
                f"Invalid correct_index: {question.correct_index}."
            )


def generate_quiz(
    formatted_text: str,
    num_questions: int = 5,
    difficulty: str = "Medium",
    focus_topics: list[str] | None = None,
    pages: list[dict] | None = None,
) -> QuizSet:
    """Generate and validate a multiple-choice quiz."""

    if not 1 <= num_questions <= 20:
        raise ValueError("Question count must be between 1 and 20.")

    client = get_client()
    focus_note = (
        f"Prioritize these weak topics: {', '.join(focus_topics)}."
        if focus_topics
        else "Cover the most important concepts across the source."
    )
    source = _prepare_feature_context(
        client,
        formatted_text,
        f"quiz questions {difficulty} concepts definitions examples {' '.join(focus_topics or [])}",
        pages,
    )

    prompt = prompts.quiz_prompt(source, num_questions, difficulty, focus_note)

    quiz = _generate_structured(client, prompt, QuizSet)
    _validate_quiz(quiz, expected_questions=num_questions)
    validate_source_references(quiz, pages or _resolve_document_pages())

    return quiz


# ---------------------------------------------------------
# Flashcards
# ---------------------------------------------------------

def _build_flashcard_prompt(
    source: str,
    weak_topics: list[str],
) -> str:
    """Build a focused flashcard generation prompt."""
    return prompts.flashcard_prompt(source, weak_topics)


def generate_flashcards(
    formatted_text: str,
    weak_topics: list[str],
    pages: list[dict] | None = None,
) -> FlashcardSet:
    """Generate six targeted study flashcards with a fallback."""

    client = get_client()
    source = _prepare_feature_context(
        client,
        formatted_text,
        f"flashcard definitions concepts recall {' '.join(weak_topics or [])}",
        pages,
    )

    prompt = _build_flashcard_prompt(source, weak_topics)

    try:
        result = _generate_structured(
            client,
            prompt,
            FlashcardSet,
        )

        if len(result.cards) != 6:
            raise ValueError(
                f"Expected six flashcards, received {len(result.cards)}."
            )
        validate_source_references(result, pages or _resolve_document_pages())

        return result

    except Exception as first_error:
        # A provider outage has already been retried inside _generate_text;
        # retrying it again here would only add more waiting. Fall back only
        # when the output itself was unusable (wrong format or card count).
        should_fallback = isinstance(first_error, ValueError) or (
            isinstance(first_error, AIServiceError)
            and isinstance(first_error.__cause__, ValueError)
        )

        if not should_fallback:
            raise

        # Re-retrieve from the complete document for a smaller fallback
        # budget; do not slice the first 10,000 characters of the source.
        document_pages = _resolve_document_pages(pages)
        if document_pages:
            compact_source = retrieve_relevant_pages(
                document_pages,
                f"flashcard definitions concepts recall {' '.join(weak_topics or [])}",
                max_chars=10_000,
            )
        else:
            compact_source = source

        fallback_prompt = _build_flashcard_prompt(compact_source, weak_topics)

        try:
            result = _generate_structured(
                client,
                fallback_prompt,
                FlashcardSet,
            )

            if len(result.cards) != 6:
                raise ValueError(
                    f"Expected six flashcards, received {len(result.cards)}."
                )
            validate_source_references(result, pages or _resolve_document_pages())

            return result

        except Exception as fallback_error:
            raise AIServiceError(
                "Flashcard generation failed after two attempts. "
                "Your previous flashcards are still available. Please try again shortly."
            ) from fallback_error


# ---------------------------------------------------------
# Notes versus textbook
# ---------------------------------------------------------

def compare_notes_to_textbook(
    textbook_text: str,
    student_notes: str,
    pages: list[dict] | None = None,
) -> NotesDiffReport:
    """Compare student notes against official study material."""

    client = get_client()
    source = _prepare_feature_context(
        client,
        textbook_text,
        student_notes,
        pages,
    )

    prompt = prompts.notes_diff_prompt(source, student_notes[:MAX_NOTES_CHARS])

    result = _generate_structured(client, prompt, NotesDiffReport)
    drop_unknown_page_references(result, pages or _resolve_document_pages())
    validate_source_references(result, pages or _resolve_document_pages())

    if not 0 <= result.coverage_percent <= 100:
        raise ValueError("Coverage percentage must be between 0 and 100.")

    return result


# ---------------------------------------------------------
# Audio recap
# ---------------------------------------------------------

def _build_audio_script_from_summary(summary: DocumentSummary) -> str:
    """Create a concise spoken script from an already-validated study summary."""

    sentences = [
        f"Let's review {summary.title}.",
        summary.tldr.strip(),
    ]

    for term in summary.key_terms[:5]:
        sentences.append(f"{term.term}: {term.definition}")

    for section in summary.sections[:5]:
        takeaways = " ".join(section.takeaways[:2])
        if takeaways:
            sentences.append(f"{section.section_title}. {takeaways}")

    words = " ".join(part for part in sentences if part).split()
    if len(words) > 155:
        words = words[:155]

    script = " ".join(words).strip()
    if script and script[-1] not in ".!?":
        script += "."
    return script


def generate_audio_recap(
    formatted_text: str,
    summary: DocumentSummary | None = None,
) -> tuple[str, bytes]:
    """Generate a spoken recap and log each stage's elapsed time.

    When a validated summary is already available, reuse it to avoid another
    Gemini request and avoid repeating long-document context preparation.
    Timing is logged to the terminal so slow provider stages can be identified.
    """

    total_started = time.perf_counter()
    script_started = time.perf_counter()
    script_source = "validated_summary" if summary is not None else "gemini"

    try:
        if summary is not None:
            script = _build_audio_script_from_summary(summary)
        else:
            client = get_client()
            source = _prepare_long_context(client, formatted_text)

            prompt = prompts.audio_recap_prompt(source)

            script = _generate_text(client, prompt)
    except Exception:
        logger.exception(
            "Audio recap failed during script generation after %.2f seconds.",
            time.perf_counter() - script_started,
        )
        raise

    script_seconds = time.perf_counter() - script_started
    tts_started = time.perf_counter()

    try:
        audio = gTTS(
            text=script,
            lang="en",
            slow=False,
        )

        buffer = io.BytesIO()
        audio.write_to_fp(buffer)
        audio_bytes = buffer.getvalue()
    except Exception:
        logger.exception(
            "Audio recap failed during text-to-speech after %.2f seconds.",
            time.perf_counter() - tts_started,
        )
        raise

    tts_seconds = time.perf_counter() - tts_started
    total_seconds = time.perf_counter() - total_started

    logger.info(
        "Audio recap timing | script_generation=%.2fs | text_to_speech=%.2fs "
        "| total=%.2fs | script_words=%d | source=%s | audio_bytes=%d",
        script_seconds,
        tts_seconds,
        total_seconds,
        len(script.split()),
        script_source,
        len(audio_bytes),
    )

    return script, audio_bytes
