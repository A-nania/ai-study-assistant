# 📚 AI Study Assistant

An interactive AI-powered study companion built with **Streamlit**, **Google Gemini**, and **Pydantic** that turns any PDF, Word, or text document into an active learning workflow.

## Features
- **Page-Cited Summaries:** Generates a TL;DR, key terms, and section takeaways pinned to exact `[Page X]` numbers.
- **Interactive Concept Mind Map:** Extracts core concepts and relationships into a draggable knowledge graph.
- **Socratic Tutor Chat:** Teaches one concept at a time strictly from your uploaded document.
- **Feynman "Grade My Explanation":** Evaluates your own-words explanation out of 10, flags missing nuances, and cites pages to review.
- **Adaptive Quiz & Anki Export:** Tracks missed topics, tailors follow-up quizzes to weak spots, and exports targeted flashcards as `.csv`.

## Run Locally
    git clone <your-repo-url>
    cd ai-study-assistant
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

Create a `.env` file with `GEMINI_API_KEY=your_key`, then run:

    streamlit run app.py