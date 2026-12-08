# StudyForge AI

An AI-powered active-recall study assistant built with **Streamlit**, **Google Gemini**, and **Pydantic**.

## Study experiences
- **Summary & Audio:** page-cited study guides and a short spoken recap.
- **Concept Mind Map:** key concepts and their relationships as an interactive graph.
- **Teach-Back Tutor:** streaming Socratic tutoring and Feynman-style explanation feedback.
- **Notes vs. Textbook:** compare personal notes with official material to find gaps and misconceptions.
- **Quiz & Flashcards:** structured MCQ quizzes, adaptive weak-topic review, and Anki CSV export.

## Architecture
- core/: configuration, application exceptions, and session-state helpers.
- document/: PDF/DOCX/TXT extraction, page-aware chunking, and citation checks.
- ai_service/: Gemini client, long-document context preparation, generation pipelines, and validators.
- pages/: Streamlit study experiences.
- schemas.py: strict Pydantic response models.
- ai.py and extract.py: compatibility exports for existing page imports.

## Requirements
Python 3.11+ is recommended. The project intentionally keeps pypdf and numpy; it does not use pymupdf, fitz, or chromadb. The Gemini model is configured as gemini-3.5-flash-lite.

## Local setup

    git clone https://github.com/A-nania/ai-study-assistant.git
    cd ai-study-assistant
    python -m venv .venv
    .venv\\Scripts\\Activate.ps1
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    Copy-Item .env.example .env

Add your own key to .env:

    GEMINI_API_KEY=your_gemini_api_key_here

Run the app with streamlit run app.py.

For Streamlit Community Cloud, add GEMINI_API_KEY under App settings → Secrets.

## Tests
Install pytest, then run python -m pytest -q.

## Document handling
PDF page numbers retain their original positions. DOCX and TXT sources are treated as one logical page because those formats do not provide reliable printed-page boundaries. Scanned PDFs need OCR before upload. Long documents are chunked without dropping oversized pages or trailing content; AI tasks use page-preserving evidence notes before generation.
