"""Safe extraction of text from PDF, DOCX, and TXT study materials."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from docx import Document
from pypdf import PdfReader

from core.config import MAX_DOCUMENT_PAGES, MAX_UPLOAD_SIZE_BYTES, MAX_UPLOAD_SIZE_MB
from core.exceptions import DocumentProcessingError

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def _validate_upload(file_name: str, file_bytes: bytes) -> str:
    if not isinstance(file_bytes, bytes) or not file_bytes:
        raise DocumentProcessingError("The uploaded file is empty.")
    if len(file_bytes) > MAX_UPLOAD_SIZE_BYTES:
        size_mb = len(file_bytes) / (1024 * 1024)
        raise DocumentProcessingError(
            f"File is {size_mb:.1f} MB. The upload limit is {MAX_UPLOAD_SIZE_MB} MB."
        )
    extension = Path(file_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentProcessingError(
            f"Unsupported file type '{extension or '(no extension)'}'. Supported types: {supported}."
        )
    return extension


def _extract_pdf(file_bytes: bytes) -> list[dict[str, Any]]:
    try:
        reader = PdfReader(io.BytesIO(file_bytes), strict=False)
        if reader.is_encrypted:
            try:
                unlocked = reader.decrypt("")
            except Exception:
                unlocked = 0
            if not unlocked:
                raise DocumentProcessingError(
                    "This PDF is password-protected. Remove the password and upload it again."
                )
        if len(reader.pages) > MAX_DOCUMENT_PAGES:
            raise DocumentProcessingError(
                f"This PDF has {len(reader.pages)} pages. The current limit is {MAX_DOCUMENT_PAGES} pages."
            )

        pages: list[dict[str, Any]] = []
        for page_number, page in enumerate(reader.pages, start=1):
            try:
                text = (page.extract_text() or "").strip()
            except Exception as exc:
                raise DocumentProcessingError(
                    f"Could not extract text from PDF page {page_number}: {exc}"
                ) from exc
            # Preserve original PDF page numbers even when a page is blank.
            if text:
                pages.append({"page": page_number, "text": text})
        return pages
    except DocumentProcessingError:
        raise
    except Exception as exc:
        raise DocumentProcessingError(
            "The PDF could not be opened. It may be damaged or use unsupported encryption."
        ) from exc


def _extract_docx(file_bytes: bytes) -> list[dict[str, Any]]:
    try:
        doc = Document(io.BytesIO(file_bytes))
        blocks = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        # Include table content, which is common in lecture notes and textbooks.
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    blocks.append(" | ".join(cells))
        text = "\n\n".join(blocks).strip()
        return [{"page": 1, "text": text}] if text else []
    except Exception as exc:
        raise DocumentProcessingError(
            "The DOCX file could not be read. Make sure it is a valid Word document."
        ) from exc


def _extract_txt(file_bytes: bytes) -> list[dict[str, Any]]:
    try:
        text = file_bytes.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise DocumentProcessingError(
            "This TXT file is not valid UTF-8. Save it as UTF-8 and upload it again."
        ) from exc
    return [{"page": 1, "text": text}] if text else []


def extract_text_from_file(file_name: str, file_bytes: bytes) -> list[dict[str, Any]]:
    """Extract page-marked text; scanned PDFs require OCR before upload."""
    extension = _validate_upload(file_name, file_bytes)
    if extension == ".pdf":
        pages = _extract_pdf(file_bytes)
    elif extension == ".docx":
        pages = _extract_docx(file_bytes)
    else:
        pages = _extract_txt(file_bytes)

    if not pages:
        raise DocumentProcessingError(
            "No readable text was found. Scanned/image-only PDFs need OCR before they can be studied."
        )
    return pages


def format_pages_for_llm(pages: list[dict[str, Any]]) -> str:
    """Format extracted pages with stable [Page N] citation markers."""
    return "\n\n".join(
        f"[Page {int(page['page'])}]\n{str(page['text']).strip()}"
        for page in pages
        if str(page.get("text", "")).strip()
    )
