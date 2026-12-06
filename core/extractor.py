import io
from pypdf import PdfReader
from docx import Document


def extract_text_from_file(file_name: str, file_bytes: bytes) -> list[dict]:
    """
    Extracts text from PDF, DOCX, or TXT files.
    Returns a list of dicts: [{"page": 1, "text": "..."}, ...]
    """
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
        raise ValueError(f"Unsupported file type: .{ext}")

    return pages


def format_pages_for_llm(pages: list[dict]) -> str:
    """Formats extracted pages with clear [Page X] markers for AI citations."""
    return "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages)