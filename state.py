
"""Centralized document and Streamlit session-state management."""

from __future__ import annotations

import hashlib

import streamlit as st

from extract import DocumentPage, format_pages_for_llm


DOCUMENT_KEYS = (
    "file_id",
    "doc_hash",
    "file_name",
    "pages",
    "formatted_text",
    "word_count",
)


STUDY_OUTPUT_KEYS = (
    "summary",
    "concept_map",
    "chat_history",
    "last_chat_prompt",
    "tutor_pending_prompt",
    "tutor_generation_error",
    "feynman_grade",
    "feynman_grade_signature",
    "feynman_grade_request",
    "feynman_generation_error",
    "quiz",
    "quiz_submitted",
    "quiz_answers",
    "quiz_index",
    "quiz_version",
    "weak_topics",
    "flashcards",
    "last_quiz_score",
    "notes_diff",
    "notes_diff_signature",
    "notes_diff_request",
    "notes_diff_generation_error",
    "audio_recap",
    "summary_generation_error",
    "summary_generation_request",
    "audio_generation_error",
    "audio_generation_request",
    "quiz_generation_error",
    "quiz_generation_request",
    "flashcard_generation_error",
    "flashcard_generation_request",
    "concept_map_generation_error",
    "graph_reset_count",
    "_studylab_context_cache",

    # Agent Mode state
    "agent_chat_history",
    "agent_document_hash",
    "agent_last_actions",
)


def compute_doc_hash(content: bytes | str) -> str:
    """Return a full SHA-256 hash."""
    if isinstance(content, str):
        content = content.encode("utf-8")

    return hashlib.sha256(content).hexdigest()


def initialize_session_state() -> None:
    """Initialize application-wide session defaults."""
    defaults = {
        "active_view": "Home",
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def reset_study_state() -> None:
    """Clear generated outputs and feature-specific state."""
    for key in STUDY_OUTPUT_KEYS:
        st.session_state.pop(key, None)


def clear_document_state() -> None:
    """Remove the active document and all associated study outputs."""
    for key in DOCUMENT_KEYS:
        st.session_state.pop(key, None)

    reset_study_state()


def store_document(
    file_name: str,
    file_bytes: bytes,
    pages: list[DocumentPage],
) -> None:
    """Store an extracted document using content-based identity."""
    if not file_bytes:
        raise ValueError("The uploaded document is empty.")

    if not pages:
        raise ValueError("No readable pages were found in the document.")

    formatted_text = format_pages_for_llm(pages)

    if not formatted_text.strip():
        raise ValueError("The document does not contain readable text.")

    content_hash = compute_doc_hash(file_bytes)

    st.session_state["file_id"] = content_hash
    st.session_state["doc_hash"] = compute_doc_hash(formatted_text)
    st.session_state["file_name"] = file_name
    st.session_state["pages"] = pages
    st.session_state["formatted_text"] = formatted_text
    st.session_state["word_count"] = sum(
        len(page["text"].split()) for page in pages
    )

    reset_study_state()
