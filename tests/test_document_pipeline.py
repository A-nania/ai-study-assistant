"""Regression tests for extraction, page-aware chunking, and citations."""

from document.chunker import chunk_pages, parse_formatted_pages
from document.citations import verify_quote_in_page
from document.extractor import extract_text_from_file, format_pages_for_llm


def test_chunking_preserves_long_single_page_without_truncation():
    source = " ".join(f"word{i}" for i in range(1200))
    chunks = chunk_pages([{"page": 7, "text": source}], max_chars=900)
    assert len(chunks) > 1
    recovered = " ".join(line for chunk in chunks for line in chunk.splitlines() if not line.startswith("[Page "))
    assert recovered == source
    assert all(len(chunk) <= 900 for chunk in chunks)


def test_chunking_preserves_page_numbers_and_tail():
    pages = [{"page": 1, "text": "A" * 600}, {"page": 4, "text": "B" * 600}]
    chunks = chunk_pages(pages, max_chars=700)
    assert any("[Page 1]" in chunk for chunk in chunks)
    assert any("[Page 4]" in chunk for chunk in chunks)
    assert sum(chunk.count("A") for chunk in chunks) == 600
    assert sum(chunk.count("B") for chunk in chunks) == 600


def test_formatted_pages_round_trip():
    pages = [{"page": 2, "text": "First page"}, {"page": 5, "text": "Second page"}]
    assert parse_formatted_pages(format_pages_for_llm(pages)) == pages


def test_quote_verification_uses_the_cited_page():
    pages = [{"page": 1, "text": "The exact phrase is source grounded."}, {"page": 2, "text": "Other content."}]
    assert verify_quote_in_page("exact phrase is source grounded", 1, pages)
    assert not verify_quote_in_page("exact phrase is source grounded", 2, pages)


def test_txt_extraction_preserves_text():
    assert extract_text_from_file("notes.txt", bytes([97, 108, 112, 104, 97, 10, 98, 101, 116, 97])) == [{"page": 1, "text": "alpha" + chr(10) + "beta"}]
