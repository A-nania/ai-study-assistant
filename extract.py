
"""
extract.py
-----------
Reliable extraction of PDF, DOCX and TXT study documents.

Every extracted page retains its original page number so that
AI-generated citations can refer back to the uploaded document.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import TypedDict

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PdfReadError


MAX_FILE_SIZE_MB = 25
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentPage(TypedDict):
    page: int
    text: str


def _validate_upload(file_name: str, file_bytes: bytes) -> str:
    """Validate file name, extension and upload size."""

    if not file_name or not file_name.strip():
        raise ValueError("The uploaded file has no valid filename.")

    extension = Path(file_name).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported file type '{extension or 'unknown'}'. "
            f"Supported formats: {supported}."
        )

    if not file_bytes:
        raise ValueError("The uploaded file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise ValueError(
            f"File is too large ({size_mb:.1f} MB). "
            f"The maximum allowed size is {MAX_FILE_SIZE_MB} MB."
        )

    return extension


def _extract_pdf(file_bytes: bytes) -> list[DocumentPage]:
    """Extract text while preserving original PDF page numbers."""

    try:
        reader = PdfReader(io.BytesIO(file_bytes), strict=False)

        if reader.is_encrypted:
            try:
                decrypted = reader.decrypt("")
            except Exception as exc:
                raise ValueError(
                    "This PDF is password-protected. "
                    "Please upload an unlocked copy."
                ) from exc

            if not decrypted:
                raise ValueError(
                    "This PDF is password-protected. "
                    "Please upload an unlocked copy."
                )

        if len(reader.pages) == 0:
            raise ValueError("This PDF contains no pages.")

        pages: list[DocumentPage] = []

        for page_number, pdf_page in enumerate(reader.pages, start=1):
            try:
                extracted = pdf_page.extract_text() or ""
            except Exception as exc:
                raise ValueError(
                    f"Could not extract text from PDF page {page_number}. "
                    "The PDF may be damaged."
                ) from exc

            extracted = extracted.strip()

            # Preserve the original page number even when a page is blank.
            if extracted:
                pages.append({
                    "page": page_number,
                    "text": extracted,
                })

        return pages

    except ValueError:
        raise
    except PdfReadError as exc:
        raise ValueError(
            "This PDF could not be opened. It may be corrupted or invalid."
        ) from exc
    except Exception as exc:
        raise ValueError(
            "An unexpected error occurred while reading the PDF."
        ) from exc


def _extract_docx(file_bytes: bytes) -> list[DocumentPage]:
    """Extract DOCX paragraphs and tables in document order."""

    try:
        document = Document(io.BytesIO(file_bytes))
        content: list[str] = []

        # Paragraphs and tables are extracted in their original order.
        from docx.text.paragraph import Paragraph
        from docx.table import Table
        from docx.oxml.text.paragraph import CT_P
        from docx.oxml.table import CT_Tbl

        body = document.element.body

        for child in body.iterchildren():
            if isinstance(child, CT_P):
                paragraph = Paragraph(child, document)
                text = paragraph.text.strip()

                if text:
                    content.append(text)

            elif isinstance(child, CT_Tbl):
                table = Table(child, document)

                for row in table.rows:
                    cells = [
                        cell.text.strip().replace("\n", " ")
                        for cell in row.cells
                    ]

                    if any(cells):
                        content.append(" | ".join(cells))

        full_text = "\n\n".join(content).strip()

        if not full_text:
            raise ValueError(
                "No readable text was found in this Word document."
            )

        # DOCX does not provide reliable physical page boundaries.
        return [{"page": 1, "text": full_text}]

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "Could not read this Word document. "
            "Make sure it is a valid .docx file."
        ) from exc


def _extract_txt(file_bytes: bytes) -> list[DocumentPage]:
    """Decode plain text without silently discarding invalid characters."""

    try:
        text = file_bytes.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise ValueError(
            "This text file is not valid UTF-8. "
            "Save it as UTF-8 and upload it again."
        ) from exc

    if not text:
        raise ValueError("The text file is empty.")

    return [{"page": 1, "text": text}]


def extract_text_from_file(
    file_name: str,
    file_bytes: bytes,
) -> list[DocumentPage]:
    """
    Extract a supported study document.

    Returns:
        [{"page": 1, "text": "..."}, ...]

    Raises:
        ValueError: For unsupported, invalid or unreadable files.
    """

    extension = _validate_upload(file_name, file_bytes)

    if extension == ".pdf":
        pages = _extract_pdf(file_bytes)
    elif extension == ".docx":
        pages = _extract_docx(file_bytes)
    else:
        pages = _extract_txt(file_bytes)

    if not pages:
        raise ValueError(
            "No readable text was found. "
            "Scanned or image-only PDFs require OCR before uploading."
        )

    return pages


def format_pages_for_llm(pages: list[DocumentPage]) -> str:
    """Format extracted pages with source markers for AI citations."""

    if not pages:
        raise ValueError("Cannot format an empty document.")

    formatted: list[str] = []

    for page in pages:
        page_number = page["page"]
        text = page["text"].strip()

        if page_number < 1 or not text:
            continue

        formatted.append(f"[Page {page_number}]\n{text}")

    if not formatted:
        raise ValueError("The document contains no usable text.")

    return "\n\n".join(formatted)
