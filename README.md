# StudyLab

**StudyLab** is an AI-powered study workspace that turns course documents into structured learning activities. Upload a PDF, DOCX, or TXT file, then use summaries, concept maps, tutoring, quizzes, flashcards, and a tool-using AI agent to study the material.

**Live app:** https://anania-study-ai.streamlit.app/  
**Repository:** https://github.com/A-nania/ai-study-assistant

![StudyLab home page with a document loaded](docs/screenshots/home-with-document.png)

## Why StudyLab?

Students often have to move between lecture notes, textbooks, summaries, flashcard apps, and general-purpose chatbots. StudyLab brings several document-grounded study workflows into one interface. Its goal is not to replace reading or instructors, but to help students understand, retrieve, and test knowledge from their own course material.

## Features

| Feature | What it does |
|---|---|
| **Summary & Audio** | Creates a structured study guide with page references and an optional spoken recap. |
| **Concept Mind Map** | Extracts key concepts and their relationships into a visual map. |
| **Teach-Back Tutor** | Supports Socratic tutoring and evaluates student explanations using a Feynman-style rubric. |
| **Notes vs. Textbook** | Compares student notes with the uploaded source to identify missing concepts and possible misconceptions. |
| **Quiz & Flashcards** | Generates validated multiple-choice quizzes and flashcards, supports weak-topic practice, and exports flashcards as Anki-compatible CSV. |
| **Agent Mode** | Interprets a request, decides whether a tool is needed, and can search the document, inspect document metadata, or generate a quiz. Quiz submissions are graded by application code against the stored answer key. |

## Technology

- **Python** for application logic.
- **Streamlit** for the interactive web application and session-based state.
- **Google Gemini** through the Google GenAI SDK for language generation and function calling.
- **Pydantic** for validating structured AI outputs.
- **NumPy** for lightweight TF-IDF page retrieval and cosine-similarity ranking.
- **pypdf** and **python-docx** for PDF and Word text extraction.
- **gTTS** for text-to-speech audio recaps.
- **pytest** and **GitHub Actions** for automated tests and continuous integration.

## How it works

1. A student uploads a PDF, DOCX, or TXT file (maximum 25 MB).
2. StudyLab extracts text and retains page markers where the source format provides usable page boundaries.
3. The extracted document is stored in Streamlit session state and identified with a content hash.
4. A study feature prepares relevant document context and sends a task-specific prompt to Gemini.
5. Pydantic validates structured responses before the interface displays them. Page references are checked against extracted pages, and summary quotations are checked against the cited page.
6. In Agent Mode, Gemini can request one of the application's allowlisted tools. Python executes the tool and returns its result to the agent.

For a deeper technical explanation, see [Architecture](docs/ARCHITECTURE.md).

![Quiz setup page](docs/screenshots/quiz-setup.png)

![Agent Mode page, where the agent can search the document, describe it or build a quiz](docs/screenshots/agent-mode.png)

## Architecture at a glance

```mermaid
flowchart TD
    U[Student] --> UI[Streamlit UI]
    UI --> UP[Upload and extraction]
    UP --> SS[Session state and document context]
    SS --> FE[Study feature modules]
    SS --> AG[Agent Mode]
    FE --> RET[Context preparation and retrieval]
    AG --> TOOLS[Allowlisted Python tools]
    TOOLS --> RET
    RET --> GEM[Google Gemini]
    GEM --> VAL[Pydantic validation and source checks]
    VAL --> OUT[Study results in Streamlit]
    AG --> GEM
    OUT --> U
```

## Retrieval-augmented generation (RAG)

StudyLab uses a lightweight, page-level retrieval approach for document-grounded requests. It tokenizes the query and page text, calculates TF-IDF weights, ranks pages using cosine similarity, and passes selected page-marked passages to Gemini. Unusually long pages, such as a whole Word or text file, are split into smaller passages first, with about 10% overlap between neighbours so an idea is not cut in half at a split point. In Agent Mode, a search that matches nothing returns no passages, so the agent says the document does not cover the question instead of answering from unrelated pages. The selected passages are restored to their original document order.

This is **not** a vector database or embedding-based semantic search system. It is a small lexical retrieval implementation using NumPy. For long documents, StudyLab also has chunking and map/reduce-style context preparation for features that need a broader document view. See [Architecture](docs/ARCHITECTURE.md) for details and limitations.

## Run locally

### Requirements

- Python 3.11 or newer
- A Google Gemini API key

### Setup (PowerShell)

```powershell
git clone https://github.com/A-nania/ai-study-assistant.git
cd ai-study-assistant

python -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Setup (macOS / Linux)

```bash
git clone https://github.com/A-nania/ai-study-assistant.git
cd ai-study-assistant

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Configure and start

Create a local `.env` file in the project root:

```text
GEMINI_API_KEY=your_gemini_api_key_here
```

Start the app:

```powershell
streamlit run app.py
```

Then open the local URL printed by Streamlit, usually http://localhost:8501.

## Run tests

```bash
python -m pytest -q
python -m pip install "ruff>=0.6,<1.0"
ruff check .
```

`pyproject.toml` configures pytest and Ruff, so no `PYTHONPATH` setup is needed. The suite covers document extraction, retrieval, AI output validation and citation checks, Agent Mode tools and quiz grading, and smoke tests that render every Streamlit page with Streamlit's `AppTest` (these confirm that opening a page never calls Gemini). Gemini is never called during tests.

GitHub Actions runs a Ruff lint job, dependency consistency checks, compilation, and the test suite across Python 3.11 through 3.15 for pushes and pull requests to `main`.

## Evaluation

StudyLab's Agent Mode is evaluated on 30 questions about one lecture (15 normal, 10 hard and 5 out-of-scope), following the Day 4 evaluation plan:

- **Retrieval:** does search find the right pages in the top five (Recall@5)?
- **Faithfulness:** each answer is scored 1–5 with a fixed rubric; DeepEval's `FaithfulnessMetric` gives a second, automated opinion.
- **Citations:** does each `[Page X]` citation support its claim, and is it in the required format?

Each answer is captured from the running app, reviewed against the rubric, and then scored. In the recorded run, the rubric scores and citation-support judgments were AI-assisted rather than independently human-verified; [`docs/EVALUATION_PLAN.md`](docs/EVALUATION_PLAN.md#7-results) labels them accordingly. The criteria, pass limits, rubric, results and known limitations are in [`docs/EVALUATION_PLAN.md`](docs/EVALUATION_PLAN.md); the dataset, captured answers and runner are in [`evaluation/`](evaluation/README.md).

## Project structure

```text
app.py                 Entry point: page setup, sidebar and routing
config.py              Settings and API key loading
state.py               Document and session-state management
extract.py             PDF, DOCX and TXT text extraction with page numbers
ai.py                  Gemini calls, retries, retrieval, validation and study features
prompts.py             Every prompt sent to Gemini, versioned (PROMPT_VERSION)
agent.py               Agent Mode: tool declarations, tool execution and quiz grading
schemas.py             Pydantic models for every structured AI output
ui.py                  Shared styling, sidebar, upload handling and sample notes
pages/                 One module per study feature
core/errors.py         Application error types and safe user messages
tests/                 Pytest suite, including Streamlit page smoke tests
docs/                  Architecture notes, evaluation plan and screenshots
evaluation/            Day 4 test questions, captured answers and DeepEval runner
```

## Deployment

The live application is deployed on **Streamlit Community Cloud**:

https://anania-study-ai.streamlit.app/

The app entry point is `app.py`. The deployment requires `GEMINI_API_KEY` to be configured in Streamlit Community Cloud's app secrets:

```toml
GEMINI_API_KEY = "your_gemini_api_key_here"
```

When the connected GitHub branch is updated, Streamlit Community Cloud can rebuild the app from that branch. Check the deployment logs and open the live app after changes to verify the deployed version.

## Data handling and limitations

- StudyLab does not currently provide user accounts, a database, or a permanent study workspace.
- Uploaded document text, prompts, and relevant context are sent to Google Gemini when AI features are used. Do not upload confidential or sensitive documents unless you are authorized to share them with that service.
- Generated results and active document state are held in Streamlit session state. They are not guaranteed to survive a new session, server restart, or session reset.
- PDF page references are retained for extracted text. DOCX and TXT files are represented as a single logical page because reliable physical page boundaries are not available from the current extraction approach. Long single-page documents are split into passages for retrieval, but citations still refer to that one page.
- Scanned or image-only PDFs are not OCR-processed and may not produce usable text.
- Retrieval is lexical TF-IDF, not embedding-based semantic retrieval. Queries using different terminology from the source may retrieve less relevant passages.
- Page-reference checks confirm that a referenced page exists. They do not prove that every generated explanation is factually correct. Verify important information against the original course material.
- Gemini availability, latency, rate limits, and output quality depend on the external provider and network connection.

## Security notes

- Keep API keys in local `.env` files or Streamlit secrets.
- Never commit `.env`, `.streamlit/secrets.toml`, API keys, or private study documents.
- Uploaded document content is treated as untrusted reference data in AI prompts. Tool execution in Agent Mode is restricted to explicitly registered application functions; the model does not receive arbitrary Python execution access.
- Agent Mode never sends a quiz's answer key to Gemini. The application keeps the answers and grades submissions itself.
- Every prompt wraps untrusted text (documents, retrieved passages, notes, chat history) in explicit tags and restates the rules after it. A closing tag planted inside a document is neutralised so it cannot end its own data section.
- Agent Mode logs every tool call with its arguments, and each turn reports how many model and tool calls it used.

## Future improvements

Potential next steps include stronger semantic retrieval with embeddings, persistent user workspaces, OCR for scanned PDFs, more robust evaluation of generated content, richer analytics for learning progress, and broader accessibility and language support.

## License

No license is currently declared in this repository. If you intend others to reuse or distribute this project, add an explicit license file and choose terms that match your intentions.
