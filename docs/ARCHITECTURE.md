# StudyLab Architecture

## 1. Purpose and scope

StudyLab is a document-grounded study application. It accepts a student's course material, extracts readable text, prepares context for an AI model, and presents several study workflows through a Streamlit interface.

This document describes the current implementation in the repository. It distinguishes implemented behavior from possible future extensions.

## 2. System overview

```mermaid
flowchart TB
    Student[Student] --> Streamlit[Streamlit application]
    Streamlit --> Upload[Upload validation]
    Upload --> Extract[PDF / DOCX / TXT extraction]
    Extract --> State[Document and study state<br/>Streamlit session_state]
    State --> Router[app.py page router]
    Router --> Summary[Summary and Audio]
    Router --> MindMap[Concept Mind Map]
    Router --> Tutor[Teach-Back Tutor]
    Router --> Notes[Notes vs. Textbook]
    Router --> Quiz[Quiz and Flashcards]
    Router --> Agent[Agent Mode]
    Summary --> Context[Context preparation / retrieval]
    MindMap --> Context
    Tutor --> Context
    Notes --> Context
    Quiz --> Context
    Agent --> Tools[Allowlisted tool registry]
    Tools --> Context
    Context --> Gemini[Google Gemini API]
    Gemini --> Parse[JSON parsing and Pydantic validation]
    Parse --> Checks[Source-page and quote checks]
    Checks --> Results[Validated results]
    Results --> Streamlit
    Agent --> Gemini
```

## 3. Main components

### 3.1 Streamlit interface and routing

- `app.py` configures the page, initializes session state, injects shared styling, renders navigation, and routes to the active page.
- `pages/` contains the feature interfaces, including Agent Mode.
- `ui.py` provides shared navigation, styling, upload handling, and sample material.
- Streamlit reruns the script after user interactions. Relevant document and study outputs are therefore stored in `st.session_state`.

### 3.2 Upload and extraction

- `extract.py` validates the filename, extension, empty-file condition, and 25 MB size limit.
- PDF extraction uses `pypdf` and stores non-empty text with original page numbers.
- DOCX extraction reads paragraphs and tables in document order. The current implementation represents the resulting content as one logical page.
- TXT extraction expects UTF-8 text and represents it as one logical page.
- Image-only or scanned PDFs are not OCR-processed.

The normalized page structure is a list of records with a page number and text. `format_pages_for_llm` converts these records into a page-marked string such as `[Page 1]`.

### 3.3 State and document identity

`state.py` centralizes document and study state management.

- A SHA-256 hash identifies the uploaded file.
- A second hash identifies the formatted extracted text used as the active document context.
- The app stores the filename, extracted pages, formatted text, and word count in Streamlit session state.
- Replacing the document clears outputs associated with the previous document.
- Context caching and generated outputs are session-scoped, not durable database records.

### 3.4 Gemini service layer

`ai.py` is the central service layer for standard study features.

It is responsible for:

- Creating the Google GenAI client using `GEMINI_API_KEY`.
- Using the configured model ID `gemini-3.5-flash-lite`.
- Applying a bounded request timeout and retry handling for temporary provider failures. Retries are decided from the HTTP status code when the SDK provides one, and status codes in error text are matched as whole numbers.
- Parsing JSON responses, including responses wrapped in Markdown fences or harmless surrounding text.
- Validating structured results with Pydantic.
- Preparing context for long documents.
- Retrieving relevant pages for targeted tasks.
- Checking source-page references and verifying optional quotations against their cited page.
- Generating summaries, concept maps, tutor feedback, quizzes, flashcards, notes comparisons, and audio recap scripts.

### 3.5 Prompt catalogue

`prompts.py` holds every prompt sent to Gemini as a small function with explicit inputs, plus a `PROMPT_VERSION` that changes whenever prompt wording changes. Each prompt follows the same structure: role and task, rules, output format, an uncertainty rule (what to say when the source does not cover something), then the untrusted material wrapped in tags such as `<source_document>`, `<student_notes>` or `<recent_conversation>`, followed by a short restatement of the rules. A closing tag planted inside untrusted text is neutralised so the text cannot end its own data section.

### 3.6 Pydantic schemas

`schemas.py` defines the data contracts for generated results. Examples include:

- `DocumentSummary`
- `ConceptMap`
- `FeynmanGrade`
- `QuizSet` and `QuizQuestion`
- `FlashcardSet`
- `NotesDiffReport`

Gemini's response is parsed and then validated locally. This helps reject malformed structures, invalid numeric ranges, duplicate concept IDs, invalid graph edges, and quiz questions with an invalid answer index or option count.

Pydantic validation checks structure and constraints. It does not independently establish that every model-generated statement is true.

## 4. Retrieval-augmented generation (RAG)

### 4.1 Current retrieval implementation

StudyLab's targeted retrieval function is `retrieve_relevant_pages` in `ai.py`. It uses a lightweight lexical TF-IDF approach:

1. Tokenize the student's query and each extracted page.
2. Remove a small list of common stopwords.
3. Build a term-frequency representation for query terms across pages.
4. Weight terms using inverse document frequency.
5. Calculate cosine similarity between each passage vector and the query vector. Pages longer than 4,000 characters (for example a whole DOCX or TXT file, stored as page 1) are first split into passages that keep their page number, so text deep inside them can still be retrieved.
6. Rank passages by similarity. Split passages overlap by about 400 characters (10%), so an idea at a split point appears whole in at least one passage. Agent Mode's search returns nothing when no passage matches, so the agent can abstain.
7. Select passages within a character budget.
8. Restore selected passages to original page order and preserve `[Page N]` markers.
9. Pass the retrieved context to Gemini with a task-specific prompt.

This is a retrieval-augmented generation workflow because retrieval selects source context before generation. However, it is **not embedding-based semantic search** and does not use a vector database. It relies on lexical overlap between the query and source text.

If there is no lexical overlap, the current retrieval function samples pages across the document rather than always selecting the opening pages.

### 4.2 Long-document context preparation

For broad tasks that need more than a small set of targeted pages, `_prepare_long_context` splits long documents into page-marked chunks. Gemini summarizes each chunk, and the resulting notes are combined into a prepared context. A session-level cache avoids repeating this work for the same model, chunk size, and document content.

The current implementation uses up to two concurrent workers for chunk preparation. The number of chunks is capped at about 12: for very long documents each chunk grows instead, so the number of Gemini requests does not grow with document length.

### 4.3 Grounding checks

- Source page numbers are checked against the extracted document pages. In summaries, notes comparisons and Teach-Back grading, an entry that cites a page the document does not have is removed and logged instead of failing the whole result (slides often print their own numbers, which can differ from the page order); the result fails only if nothing valid is left. Quizzes and flashcards must keep their exact question and card counts, so a wrong page there still fails the request.
- Summary quotations are optional and are omitted if they cannot be verified against the cited page.
- In Agent Mode, a rule-based check after each answer removes `[Page X]` citations to pages that no search returned, and citations attached to a statement that information is absent. Combined markers such as `[Page 5, 8]` are split first, so every cited page is checked. It works clause by clause, so in "it does not cover X, but it explains Y [Page 5]" the citation for Y is kept. This is a safeguard, not semantic verification: it cannot confirm that a retrieved page supports the claim.
- Other structured features are validated against their Pydantic schemas and source-reference checks where implemented.

These checks improve traceability but do not replace human review of generated content.

## 5. Agent Mode

Agent Mode is implemented in `agent.py` and presented through `pages/agent.py`.

### 5.1 Agent interaction flow

```mermaid
sequenceDiagram
    participant S as Student
    participant UI as Streamlit Agent UI
    participant A as run_agent
    participant G as Gemini
    participant T as Python tool registry
    S->>UI: Send a request
    UI->>A: Request + history + active document
    A->>G: Conversation + tool declarations
    alt Gemini requests a tool
        G-->>A: Function call and arguments
        A->>T: Execute allowlisted function
        T-->>A: Tool result or safe error
        A->>G: Return tool result
        G-->>A: Final response or another tool call
    else No tool required
        G-->>A: Final response
    end
    A-->>UI: Reply + updated history + actions
    UI-->>S: Display response
```

### 5.2 Registered tools

The current agent exposes exactly three application functions to Gemini:

| Tool | Purpose |
|---|---|
| `search_material` | Retrieve page-marked passages relevant to a query from the active document. |
| `get_document_overview` | Return the active filename, page count, and word count. |
| `generate_quiz` | Call the existing quiz-generation service with validated arguments. |

The model can request these functions, but Python executes them through an explicit registry. Unknown function names are rejected. The agent does not expose arbitrary Python execution, shell access, or unrestricted filesystem access.

### 5.3 Control limits and conversation state

- The agent allows at most five tool calls and six model steps per turn.
- Tool errors are returned as controlled results rather than allowing arbitrary tool dispatch.
- Conversation history is converted to Gemini user/model messages and is bounded to recent turns.
- Agent conversation state is separate from Teach-Back Tutor state.
- The active document hash is used to reset the agent conversation when the document changes.
- Every tool call is logged with its arguments and outcome. Each turn returns a `trace` with the number of model calls and tool calls, the tools used, and whether the step limit was reached.
- A search that matches nothing returns no passages and tells the model to try other keywords once, then say the document does not cover the question. Successful search results restate that passages are untrusted data and must be cited as `[Page X]`.

### 5.4 Quiz generation and grading

Quiz generation uses the same validated quiz service as the standalone study feature. The tool result sent back to Gemini has the answer key (`correct_index`) and explanations removed, so the model cannot reveal answers in chat. The agent UI also hides those fields from the student-facing tool output.

Quiz grading is handled locally by application code:

1. The generated quiz, including its answer key, is retained as the active quiz in session state.
2. The student's answer sequence is parsed and checked for missing, extra, or invalid answers.
3. Python compares each submitted letter with the stored `correct_index`.
4. The application creates the score, per-question feedback, explanations, and source-page references.
5. The completed result is stored in session state so a follow-up request can retrieve it without asking Gemini to grade again.

This separates deterministic grading from model-generated conversation. The current result is session-scoped and is not stored in a database.

## 6. Audio recap

The Summary & Audio feature can build a short spoken script from an already validated summary. The script is converted to audio using the `gTTS` package. This introduces an external text-to-speech/network dependency in addition to Gemini.

## 7. Configuration and deployment

- The model ID, upload size, chunk limit, retry count, and request timeout are centralized in `config.py`.
- The API key is loaded from the `GEMINI_API_KEY` environment variable or Streamlit secrets.
- The application is deployed on Streamlit Community Cloud with `app.py` as the entry point.
- GitHub Actions checks dependency consistency, compiles Python files, and runs pytest on Python 3.11, 3.12, 3.13, 3.14, and 3.15.

## 8. Error handling and reliability

- Temporary Gemini failures are retried with bounded delays. If a usage limit (HTTP 429) persists through every retry, the user is told the usage limit was reached rather than that Gemini is unavailable.
- Structured responses are parsed and validated; malformed output gets a corrective retry.
- Feature code generally preserves earlier successful results when a new generation attempt fails.
- User-facing errors are sanitized through the application error helpers.
- CI provides repeatable checks, but passing tests cannot guarantee provider availability or factual correctness of every generated answer.

## 9. Data flow and privacy considerations

Uploaded text is held in Streamlit session state and is sent to Gemini when a feature requires model processing. StudyLab currently has no user account system, persistent database, or durable document store. Users should not upload confidential or regulated information unless they have permission to share it with the configured external services.

API keys must be stored in environment variables or Streamlit secrets and must never be committed to the repository.

## 10. Current limitations

1. **Lexical retrieval:** TF-IDF can miss conceptually relevant passages when wording differs significantly.
2. **No OCR:** scanned PDFs and image-only documents are not converted into text.
3. **No persistent workspace:** document and result state is session-scoped.
4. **DOCX/TXT page mapping:** these formats are represented as one logical page, not physical printed pages.
5. **External model dependency:** Gemini latency, availability, quotas, and model behavior affect feature performance.
6. **No guarantee of factual correctness:** schema and citation checks improve structure and traceability but do not fully verify reasoning.
7. **Text-to-speech dependency:** audio generation requires network access to the gTTS service.

## 11. Potential future architecture improvements

- Add OCR for scanned PDFs.
- Add embedding-based retrieval, combined with the current lexical search as hybrid search (for example with Reciprocal Rank Fusion), and evaluate it against the TF-IDF baseline using the Day 4 test set.
- Introduce a persistent database and user accounts only if the privacy and operational requirements justify them.
- Run the Day 4 evaluation in CI so a drop below a hard limit blocks a release, and add prompt-injection and attack cases to the test set.
- Track model latency, retry rates, retrieval relevance, and generation failures.
- Add multilingual study support and accessibility improvements.
- Add explicit data retention controls if persistent storage is introduced.
