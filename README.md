# StudyLab

StudyLab is an AI-powered study workspace built with **Streamlit**, **Google Gemini**, and **Pydantic**. It turns uploaded course material into structured study tools designed to support active recall and deeper understanding.

## Features

- **Summary & Audio:** Structured study guides with source-page references, exact-quote verification, and an audio recap.
- **Concept Mind Map:** Visualizes concepts and their relationships.
- **Teach-Back Tutor:** Socratic tutoring chat and a Feynman-style explanation grader.
- **Notes vs. Textbook:** Compares personal notes against source material to identify gaps and misconceptions.
- **Quiz & Flashcards:** Validated multiple-choice quizzes, weak-topic practice, and Anki CSV export.

## Project Structure

```text
ai-study-assistant/
├── .github/workflows/ci.yml
├── .streamlit/config.toml
├── app.py
├── ai.py
├── config.py
├── extract.py
├── schemas.py
├── state.py
├── ui.py
├── core/
├── pages/
├── tests/
├── requirements.txt
└── .env.example
```

## Local installation

Requires Python 3.11 or newer.

```powershell
git clone https://github.com/A-nania/ai-study-assistant.git
cd ai-study-assistant
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```text
GEMINI_API_KEY=your_gemini_api_key_here
```

Start the app:

```powershell
streamlit run app.py
```

## Tests

Run the automated suite:

```powershell
python -m pytest -v
python -m compileall -q .
python -m pip check
```

GitHub Actions runs the same checks on Python 3.11, 3.12, 3.13, 3.14, and 3.15 for pushes and pull requests targeting `main` or `stage-5-production-readiness`.

## Deploy to Streamlit Community Cloud

1. Push the repository to GitHub.
2. In Streamlit Community Cloud, create a new app and select this repository.
3. Set the entry point to `app.py`.
4. In the app's **Settings → Secrets**, add:

   ```toml
   GEMINI_API_KEY = "your_gemini_api_key_here"
   ```

5. Deploy and confirm the app starts, accepts a small document, and can complete one Gemini-powered feature.

## Bootcamp demo checklist

Before presenting, complete a full rehearsal using the deployed app and a non-confidential sample PDF:

1. Open the app and confirm the Home screen loads without errors.
2. Upload a short course PDF and confirm its pages are extracted.
3. Generate a Summary & Audio result and inspect its source-page references.
4. Generate a Concept Mind Map.
5. Ask the Teach-Back Tutor a question about the uploaded material.
6. Generate a quiz, answer a question, and export the flashcards if time permits.
7. Refresh the browser and confirm the app recovers cleanly. Session data is not a permanent workspace, so do not rely on results surviving a new session.

For the live presentation, keep a small sample PDF ready, verify the internet connection and Gemini quota, and have screenshots or a short screen recording available as a backup. Never display an API key or upload private student documents.

Do not commit `.env`, `.streamlit/secrets.toml`, API keys, or uploaded study documents. The repository's `.gitignore` excludes local secrets and common generated files.

## Dependency policy

`requirements.txt` defines bounded compatibility ranges, not a fully resolved lockfile. Refresh and test dependency versions before a production release. The CI workflow checks installation consistency and runs the automated tests.

## Data handling and current limitations

- Uploaded documents are processed in the app session and their extracted text is sent to Google Gemini when an AI feature is used.
- Audio recap generation uses Google Text-to-Speech through the `gTTS` package.
- Study results and uploaded documents are held in Streamlit session state. There is no account system, database, or durable user workspace.
- Do not upload confidential, regulated, or personally sensitive documents unless you have approval to send their contents to the configured external services.
- Page-number checks validate that citations point to extracted pages. Summary quotations are also checked against the exact cited page. A valid page reference does not independently prove every generated explanation is correct.
- StudyLab is a learning aid. Verify important material against your course source and instructor guidance.

## Model configuration

The configured Gemini model is `gemini-3.5-flash-lite`. The application uses a bounded request timeout and retry handling for temporary provider failures.
