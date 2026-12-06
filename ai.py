"""
ai.py
-----
All Gemini AI calls, map-reduce chunking, quote verification, quiz validation,
and MP3 audio recap generation.
"""

import io
import os
import re
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from gtts import gTTS
from pydantic import ValidationError
from schemas import (
    DocumentSummary,
    ConceptMap,
    FeynmanGrade,
    QuizSet,
    FlashcardSet,
    NotesDiffReport,
)

load_dotenv()

MODEL_ID = "gemini-3.5-flash-lite"
CHUNK_CHAR_LIMIT = 24000


def get_api_key() -> str:
    """
    Loads GEMINI_API_KEY from environment variables (.env) or st.secrets (Streamlit Cloud).
    Never hardcodes any secret key.
    """
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        try:
            api_key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            api_key = None

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add it to .env (local) or Streamlit Secrets (cloud)."
        )
    return api_key


def get_client() -> genai.Client:
    """Returns an authenticated Gemini client."""
    return genai.Client(api_key=get_api_key())


def chunk_pages(pages: list[dict], max_chars: int = CHUNK_CHAR_LIMIT) -> list[str]:
    """Splits long documents into page-marked chunks under max_chars."""
    chunks = []
    current_chunk = []
    current_len = 0

    for p in pages:
        block = f"[Page {p['page']}]\n{p['text']}"
        if current_chunk and current_len + len(block) > max_chars:
            chunks.append("\n\n".join(current_chunk))
            current_chunk = [block]
            current_len = len(block)
        else:
            current_chunk.append(block)
            current_len += len(block)

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))
    return chunks


def verify_quote_in_page(quote: str, page_num: int, pages: list[dict]) -> bool:
    """Checks that an AI-provided quote actually exists on the cited page."""
    if not quote or len(quote.strip()) < 8:
        return False
    page_text = next((p["text"] for p in pages if p["page"] == page_num), "")
    if not page_text:
        return False
    norm_quote = re.sub(r"\s+", " ", quote.strip().lower())
    norm_page = re.sub(r"\s+", " ", page_text.lower())
    return norm_quote in norm_page


def generate_summary(
    formatted_text: str, pages: list[dict] | None = None
) -> DocumentSummary:
    """Generates a page-cited DocumentSummary using map-reduce for long files."""
    client = get_client()
    source_for_reduce = formatted_text

    if pages and len(formatted_text) > CHUNK_CHAR_LIMIT:
        chunks = chunk_pages(pages, max_chars=CHUNK_CHAR_LIMIT)
        chunk_notes = []
        for idx, chunk in enumerate(chunks, start=1):
            map_prompt = f"""
Summarize section {idx} of {len(chunks)} from a larger document.
Keep all key terms, definitions, formulas, and short verbatim quotes, and preserve exact [Page X] markers.

Section:
{chunk}
"""
            map_resp = client.models.generate_content(model=MODEL_ID, contents=map_prompt)
            chunk_notes.append(map_resp.text.strip())
        source_for_reduce = "\n\n".join(chunk_notes)

    prompt = f"""
You are an expert academic study assistant.
Analyze the following document and produce a structured, accurate study guide.
Rules:
- Ground every claim strictly in the provided text.
- Attach the exact integer source_page from the [Page X] markers.
- For every key term and section, include a short verbatim quote (5-15 words) copied directly from that page.
- Keep definitions and takeaways clear, concise, and student-friendly.

Document:
{source_for_reduce}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=DocumentSummary,
        ),
    )
    return DocumentSummary.model_validate_json(response.text)


def generate_concept_map(formatted_text: str) -> ConceptMap:
    """Extracts 10-15 concepts and their relationships for visualization."""
    client = get_client()
    prompt = f"""
Extract the 10 to 15 most important concepts from this document and how they connect.
Rules:
- Every edge's source and target MUST exactly match a node id from your nodes list.
- Keep labels short (1-4 words) so the graph stays readable.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ConceptMap,
        ),
    )
    return ConceptMap.model_validate_json(response.text)


def _build_tutor_prompt(
    formatted_text: str, chat_history: list[dict], user_message: str
) -> str:
    """Builds the grounded Socratic tutor prompt from recent conversation history."""
    history_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in chat_history[-8:]
    )
    return f"""
You are a Socratic AI tutor teaching strictly from the uploaded document below.
Rules:
1. Only use facts from the document. If something is not covered, say: "That isn't covered in your uploaded document."
2. Always cite page numbers like [Page 3] when explaining a concept.
3. Teach one clear idea at a time (keep responses concise, 3-5 sentences) and end with ONE short check-in question to make sure the student understands before moving on.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}

Recent Conversation:
{history_text}

STUDENT: {user_message}
TUTOR:
"""


def teach_back_chat_stream(
    formatted_text: str, chat_history: list[dict], user_message: str
):
    """Yields text chunks as Gemini streams the Socratic tutor's response."""
    client = get_client()
    prompt = _build_tutor_prompt(formatted_text, chat_history, user_message)
    for chunk in client.models.generate_content_stream(model=MODEL_ID, contents=prompt):
        if chunk.text:
            yield chunk.text


def grade_feynman_explanation(
    formatted_text: str, topic: str, user_explanation: str
) -> FeynmanGrade:
    """Evaluates a student's own-words explanation against the document."""
    client = get_client()
    prompt = f"""
You are evaluating a student's Feynman-style explanation of a topic from the document below.
Topic: {topic}
Student's explanation: {user_explanation}

Compare the student's explanation strictly against the document.
- Give an honest score from 1 to 10.
- List what they got right.
- List any missing nuances or inaccuracies.
- Include the exact integer source_pages from [Page X] markers.
- End with one helpful follow_up_question.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=FeynmanGrade,
        ),
    )
    return FeynmanGrade.model_validate_json(response.text)


def _validate_quiz(quiz: QuizSet) -> None:
    """Validates that every question has 4 options and a valid correct_index."""
    if not quiz.questions:
        raise ValueError("Quiz returned 0 questions.")
    for q in quiz.questions:
        if len(q.options) != 4:
            raise ValueError(f"Question '{q.question[:30]}...' did not have 4 options.")
        if not (0 <= q.correct_index <= 3):
            raise ValueError(f"Invalid correct_index {q.correct_index}; must be 0-3.")


def generate_quiz(
    formatted_text: str,
    num_questions: int = 5,
    difficulty: str = "Medium",
    focus_topics: list[str] | None = None,
) -> QuizSet:
    """Generates a structured QuizSet, validates it, and retries once on failure."""
    client = get_client()
    focus_note = (
        f"Prioritize questions on these weak topics: {', '.join(focus_topics)}."
        if focus_topics
        else "Cover the most important concepts across the document."
    )
    base_prompt = f"""
Create a {difficulty}-difficulty multiple-choice quiz with exactly {num_questions} questions from the document below.
Rules:
- {focus_note}
- Every question MUST have exactly 4 options and a valid correct_index (0, 1, 2, or 3).
- Ground every question and explanation strictly in the document and include the exact integer source_page.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}
"""
    last_error = None
    for attempt in range(2):
        prompt = base_prompt
        if attempt == 1 and last_error:
            prompt += f"\nPrevious attempt failed validation ({last_error}). Strictly follow the JSON schema with 4 options and correct_index 0-3."

        response = client.models.generate_content(
            model=MODEL_ID,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=QuizSet,
            ),
        )
        try:
            quiz = QuizSet.model_validate_json(response.text)
            _validate_quiz(quiz)
            return quiz
        except (ValidationError, ValueError) as err:
            last_error = err

    raise ValueError(f"Could not generate a valid quiz after retrying: {last_error}")


def generate_flashcards(formatted_text: str, weak_topics: list[str]) -> FlashcardSet:
    """Generates 6 targeted flashcards focusing on the student's weak topics."""
    client = get_client()
    topic_note = (
        f"Focus especially on these weak topics: {', '.join(weak_topics)}."
        if weak_topics
        else "Cover the core concepts and definitions in the document."
    )
    prompt = f"""
Create 6 high-yield study flashcards from the document below.
Rules:
- {topic_note}
- Keep each front and back concise and include the exact integer source_page.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=FlashcardSet,
        ),
    )
    return FlashcardSet.model_validate_json(response.text)


def compare_notes_to_textbook(
    textbook_text: str, student_notes: str
) -> NotesDiffReport:
    """Audits student notes against official material for gaps and misconceptions."""
    client = get_client()
    prompt = f"""
Compare the student's personal notes against the official textbook/lecture material below.
Rules:
- Estimate coverage_percent (0-100) honestly.
- List concepts that are well_covered in the student's notes.
- List important missing_concepts from the textbook that the student skipped, citing exact source_page.
- List any factual misconceptions or inaccuracies in the student's notes, with the textbook correction and exact source_page.

Official Material:
{textbook_text[:CHUNK_CHAR_LIMIT]}

Student's Personal Notes:
{student_notes[:12000]}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=NotesDiffReport,
        ),
    )
    return NotesDiffReport.model_validate_json(response.text)


def generate_audio_recap(formatted_text: str) -> tuple[str, bytes]:
    """Writes a 60-second spoken script and synthesizes an MP3 using gTTS."""
    client = get_client()
    prompt = f"""
Write a natural, engaging 60-second spoken audio recap (about 140 words) of this study material.
Rules:
- Write plain spoken sentences only (no markdown, no bullet points, no asterisks, no [Page X] brackets).
- Start with a friendly hook and summarize the core ideas clearly for someone listening on headphones.

Document:
{formatted_text[:CHUNK_CHAR_LIMIT]}
"""
    response = client.models.generate_content(model=MODEL_ID, contents=prompt)
    script = response.text.strip()
    tts = gTTS(text=script, lang="en", slow=False)
    buf = io.BytesIO()
    tts.write_to_fp(buf)
    return script, buf.getvalue()