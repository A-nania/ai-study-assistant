"""
extract.py
----------
Handles reading uploaded study files (PDF, DOCX, TXT) and formatting
their text with [Page X] markers for grounded AI citations.
"""

import io
from pypdf import PdfReader
from docx import Document

MAX_FILE_SIZE_MB = 25


def extract_text_from_file(file_name: str, file_bytes: bytes) -> list[dict]:
    """
    Extracts text from PDF, DOCX, or TXT bytes.

    Args:
        file_name: Original uploaded filename (used to detect extension).
        file_bytes: Raw bytes of the uploaded file.

    Returns:
        A list of dicts: [{"page": 1, "text": "..."}, ...]

    Raises:
        ValueError: If the file is too large, unsupported, or has no readable text.
    """
    size_mb = len(file_bytes) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise ValueError(
            f"File is too large ({size_mb:.1f} MB). Please upload a file smaller than {MAX_FILE_SIZE_MB} MB."
        )

    if "." not in file_name:
        raise ValueError("File has no extension. Please upload a PDF, DOCX, or TXT file.")
    ext = file_name.lower().rsplit(".", 1)[-1]

    pages = []

    if ext == "pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        for i, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append({"page": i, "text": text})

    elif ext == "docx":
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        full_text = "\n\n".join(paragraphs)
        if full_text:
            pages.append({"page": 1, "text": full_text})

    elif ext == "txt":
        text = file_bytes.decode("utf-8", errors="ignore").strip()
        if text:
            pages.append({"page": 1, "text": text})

    else:
        raise ValueError(f"Unsupported file type '.{ext}'. Please upload a PDF, DOCX, or TXT file.")

    if not pages:
        raise ValueError(
            "No readable text was found. If this is a scanned/image-only PDF, OCR is required before uploading."
        )

    return pages


def format_pages_for_llm(pages: list[dict]) -> str:
    """Formats extracted pages with [Page X] markers so the AI can cite exact pages."""
    return "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages)