
"""Regression tests for document extraction."""

import io

import pytest
from docx import Document

from extract import (
    extract_text_from_file,
    format_pages_for_llm,
)


def test_extract_txt():
    result = extract_text_from_file(
        "notes.txt",
        b"Numerical Analysis\nInterpolation",
    )

    assert result == [
        {
            "page": 1,
            "text": "Numerical Analysis\nInterpolation",
        }
    ]


def test_extract_txt_with_utf8_bom():
    result = extract_text_from_file(
        "notes.txt",
        b"\xef\xbb\xbfHello StudyForge",
    )

    assert result[0]["text"] == "Hello StudyForge"


def test_invalid_utf8_is_rejected():
    with pytest.raises(ValueError, match="UTF-8"):
        extract_text_from_file("notes.txt", b"\xff\xfe\xfa")


def test_empty_file_is_rejected():
    with pytest.raises(ValueError, match="empty"):
        extract_text_from_file("notes.txt", b"")


def test_unsupported_extension_is_rejected():
    with pytest.raises(ValueError, match="Unsupported"):
        extract_text_from_file("notes.exe", b"something")


def test_file_size_limit():
    from extract import MAX_FILE_SIZE_BYTES

    oversized = b"a" * (MAX_FILE_SIZE_BYTES + 1)

    with pytest.raises(ValueError, match="too large"):
        extract_text_from_file("notes.txt", oversized)


def test_format_pages_preserves_original_page_numbers():
    pages = [
        {"page": 1, "text": "Introduction"},
        {"page": 3, "text": "Interpolation"},
    ]

    result = format_pages_for_llm(pages)

    assert "[Page 1]" in result
    assert "[Page 3]" in result
    assert "[Page 2]" not in result


def test_extract_docx_paragraphs_and_tables():
    document = Document()
    document.add_paragraph("Numerical Analysis")

    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Method"
    table.cell(0, 1).text = "Description"

    buffer = io.BytesIO()
    document.save(buffer)

    result = extract_text_from_file(
        "lecture.docx",
        buffer.getvalue(),
    )

    extracted = result[0]["text"]

    assert "Numerical Analysis" in extracted
    assert "Method | Description" in extracted
