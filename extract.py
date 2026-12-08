"""Backward-compatible document extraction exports."""

from document.extractor import MAX_UPLOAD_SIZE_MB, extract_text_from_file, format_pages_for_llm

__all__ = ["MAX_UPLOAD_SIZE_MB", "extract_text_from_file", "format_pages_for_llm"]
