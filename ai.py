"""Backward-compatible exports for the modular StudyForge AI pipeline."""

from ai_service.client import get_client
from ai_service.generators import (
    _build_tutor_prompt, compare_notes_to_textbook, generate_audio_recap,
    generate_concept_map, generate_flashcards, generate_quiz, generate_summary,
    grade_feynman_explanation, teach_back_chat_stream,
)
from core.config import GEMINI_MODEL_ID as MODEL_ID
from document.chunker import DEFAULT_CHUNK_CHAR_LIMIT as CHUNK_CHAR_LIMIT, chunk_pages
from document.citations import verify_quote_in_page

__all__ = [
    "MODEL_ID", "CHUNK_CHAR_LIMIT", "chunk_pages", "get_client",
    "verify_quote_in_page", "generate_summary", "generate_concept_map",
    "teach_back_chat_stream", "grade_feynman_explanation", "generate_quiz",
    "generate_flashcards", "compare_notes_to_textbook", "generate_audio_recap",
]
