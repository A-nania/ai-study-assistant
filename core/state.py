"""Session-state helpers and document lifecycle management."""

from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st

from document.extractor import format_pages_for_llm

AI_STATE_KEYS = (
    "summary", "concept_map", "chat_history", "last_chat_prompt",
    "feynman_grade", "quiz", "quiz_submitted", "quiz_answers",
    "quiz_index", "weak_topics", "flashcards", "last_quiz_score",
    "notes_diff", "audio_recap", "graph_reset_count",
)
DOCUMENT_STATE_KEYS = (
    "file_id", "doc_hash", "file_name", "pages", "formatted_text",
    "word_count", "document_bytes_hash",
)


def hash_bytes(data: bytes) -> str:
    """Return a full SHA-256 digest for file identity and cache invalidation."""
    return hashlib.sha256(data).hexdigest()


def hash_text(text: str) -> str:
    """Return a full SHA-256 digest for extracted document content."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def reset_ai_state() -> None:
    """Clear every generated artifact tied to the active document."""
    for key in AI_STATE_KEYS:
        st.session_state.pop(key, None)


def clear_document() -> None:
    """Remove the active document and all document-specific AI outputs."""
    for key in DOCUMENT_STATE_KEYS:
        st.session_state.pop(key, None)
    reset_ai_state()


def store_loaded_document(
    file_id: str,
    file_name: str,
    pages: list[dict[str, Any]],
    source_bytes_hash: str | None = None,
) -> None:
    """Persist a validated document in the current Streamlit session."""
    if not pages:
        raise ValueError("Cannot load a document without readable pages.")

    formatted_text = format_pages_for_llm(pages)
    content_hash = hash_text(formatted_text)
    st.session_state["file_id"] = file_id
    st.session_state["file_name"] = file_name
    st.session_state["pages"] = pages
    st.session_state["formatted_text"] = formatted_text
    st.session_state["doc_hash"] = content_hash
    st.session_state["document_bytes_hash"] = source_bytes_hash or content_hash
    st.session_state["word_count"] = sum(
        len(page["text"].split()) for page in pages
    )
    reset_ai_state()


def initialize_session_state() -> None:
    """Set safe defaults without overwriting existing user session data."""
    st.session_state.setdefault("active_view", "Home")


def get_active_document() -> dict[str, Any] | None:
    """Return the active document payload, or None when no document is loaded."""
    pages = st.session_state.get("pages")
    if not pages:
        return None
    return {
        "file_name": st.session_state.get("file_name", "Study material"),
        "pages": pages,
        "formatted_text": st.session_state.get("formatted_text", ""),
        "doc_hash": st.session_state.get("doc_hash", ""),
        "word_count": st.session_state.get("word_count", 0),
    }
