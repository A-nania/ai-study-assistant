# StudyForge AI

An AI-powered active-recall study assistant built with **Streamlit**, **Google Gemini**, and **Pydantic**.

## Features
- **Summary & Audio:** Generates page-cited summaries with verified source quotes and a 60-second MP3 audio recap.
- **Concept Mind Map:** Extracts core concepts and relationships into an interactive knowledge graph.
- **Teach-Back Tutor:** Streaming Socratic chat plus a Feynman-style explanation grader.
- **Notes vs. Textbook:** Audits personal class notes against official material for missing concepts and misconceptions.
- **Quiz & Flashcards:** Structured, validated MCQ quizzes that adapt to weak topics and export Anki `.csv` decks.

## Project Structure
    ai-study-assistant/
    |-- .streamlit/config.toml   # Theme & minimal toolbar config
    |-- app.py                   # Entry point & page router
    |-- ui.py                    # Shared CSS, sidebar, & state helpers
    |-- extract.py               # PDF, DOCX, & TXT extraction
    |-- schemas.py               # Pydantic JSON schemas
    |-- ai.py                    # Gemini calls, map-reduce, & validation
    |-- pages/                   # Modular page views
    |-- requirements.txt
    `-- .env.example

## Install & Run Locally
    git clone https://github.com/A-nania/ai-study-assistant.git
    cd ai-study-assistant
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Copy `.env.example` to `.env` and add your key from Google AI Studio:

    GEMINI_API_KEY=your_gemini_api_key_here

Start the app:

    streamlit run app.py