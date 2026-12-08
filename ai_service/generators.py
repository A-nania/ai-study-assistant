"""Grounded generation functions for all StudyForge learning experiences."""

from __future__ import annotations

import io

from google.genai import types
import json
from gtts import gTTS
from pydantic import ValidationError

from ai_service.client import get_client
from ai_service.context import prepare_document_context
from ai_service.retry import call_with_retry
from ai_service.validators import (
    parse_structured_response, validate_concept_map, validate_feynman_grade,
    validate_flashcards, validate_notes_diff, validate_quiz, validate_summary,
)
from core.config import GEMINI_MODEL_ID
from core.exceptions import AIServiceError, AIValidationError
from document.citations import verify_quote_in_page
from document.chunker import parse_formatted_pages
from schemas import ConceptMap, DocumentSummary, FeynmanGrade, FlashcardSet, NotesDiffReport, QuizSet


def _generate_structured(prompt: str, schema, label: str):
    try:
        schema_description = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        structured_prompt = (
            f"{prompt}\\n\\nReturn only valid JSON matching this schema. "
            f"Do not include markdown fences or extra fields:\\n{schema_description}"
        )
        response = call_with_retry(
            lambda: get_client().models.generate_content(
                model=GEMINI_MODEL_ID,
                contents=structured_prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            ),
            label=f"{label.capitalize()} generation failed",
        )
    except AIServiceError:
        raise
    return parse_structured_response(response, schema, label)


def generate_summary(formatted_text: str, pages: list[dict] | None = None) -> DocumentSummary:
    source_pages = pages if pages is not None else parse_formatted_pages(formatted_text)
    context = prepare_document_context(formatted_text, source_pages,
        "create a complete study guide with page-grounded definitions and section takeaways")
    prompt = f"""Create a structured academic study guide from the source notes below.
Ground every claim strictly in the material. Use exact integer source_page values
from [Page N] markers. Quotes must be short verbatim excerpts copied from that exact
page. Do not invent content to fill gaps. Keep the guide useful and concise.

SOURCE NOTES:
{context}"""
    result = validate_summary(_generate_structured(prompt, DocumentSummary, "study summary"), source_pages)
    if source_pages:
        unverified_terms = [item.term for item in result.key_terms
                            if not verify_quote_in_page(item.quote, item.source_page, source_pages)]
        unverified_sections = [item.section_title for item in result.sections
                               if not verify_quote_in_page(item.quote, item.source_page, source_pages)]
        if unverified_terms or unverified_sections:
            raise AIValidationError(
                "Some summary quotations could not be verified against their cited pages. "
                "Regenerate the summary to avoid unsupported quotations."
            )
    return result


def generate_concept_map(formatted_text: str) -> ConceptMap:
    context = prepare_document_context(formatted_text,
        purpose="identify central concepts and explicit relationships for a concept map")
    prompt = f"""Extract 8 to 15 important concepts and their relationships.
Every edge source and target must exactly match a node id. Use unique short
snake_case IDs, labels of at most four words, and group values core, method, or
application. Relationships must be supported by the source, not invented.

SOURCE NOTES:
{context}"""
    return validate_concept_map(_generate_structured(prompt, ConceptMap, "concept map"))


def _build_tutor_prompt(formatted_text: str, chat_history: list[dict], user_message: str) -> str:
    context = prepare_document_context(formatted_text,
        purpose="answer student questions using the full uploaded study document")
    history = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in chat_history[-8:]
                         if m.get("role") in {"user", "assistant"})
    return f"""You are a concise Socratic tutor. Teach strictly from these source notes.
If a fact is not covered, say: "That isn't covered in your uploaded document."
Cite original pages as [Page N]. Teach one idea at a time in 3-5 sentences and
end with one short check-in question. Never fabricate page references.

SOURCE NOTES:
{context}

RECENT CONVERSATION:
{history}

STUDENT: {user_message}
TUTOR:"""


def teach_back_chat_stream(formatted_text: str, chat_history: list[dict], user_message: str):
    try:
        prompt = _build_tutor_prompt(formatted_text, chat_history, user_message)
        for chunk in get_client().models.generate_content_stream(model=GEMINI_MODEL_ID, contents=prompt):
            if getattr(chunk, "text", None):
                yield chunk.text
    except Exception as exc:
        raise AIServiceError(f"Tutor response failed: {exc}") from exc


def grade_feynman_explanation(formatted_text: str, topic: str, user_explanation: str) -> FeynmanGrade:
    pages = parse_formatted_pages(formatted_text)
    context = prepare_document_context(formatted_text, pages, f"evaluate a student's explanation of {topic}")
    prompt = f"""Evaluate the student's explanation strictly against the source notes.
Topic: {topic}
Student explanation: {user_explanation}
Give an honest score from 1 to 10. Separate accurate points from missing nuances
or inaccuracies. Cite only original pages supporting the feedback. End with one
useful follow-up question.

SOURCE NOTES:
{context}"""
    result = _generate_structured(prompt, FeynmanGrade, "Feynman assessment")
    return validate_feynman_grade(result, pages)


def generate_quiz(formatted_text: str, num_questions: int = 5, difficulty: str = "Medium",
                  focus_topics: list[str] | None = None) -> QuizSet:
    if not 3 <= num_questions <= 10:
        raise ValueError("Quiz length must be between 3 and 10 questions.")
    pages = parse_formatted_pages(formatted_text)
    context = prepare_document_context(formatted_text, pages,
        "create a balanced quiz covering the entire study document")
    focus = f"Prioritize these weak topics: {', '.join(focus_topics)}." if focus_topics else "Cover the most important concepts across the source."
    prompt = f"""Create exactly {num_questions} {difficulty}-difficulty multiple-choice questions.
{focus}
Every question needs exactly four distinct options, correct_index 0-3, a concise
explanation, a short topic, and an exact original source_page. Ground all content.

SOURCE NOTES:
{context}"""
    last_error = None
    for attempt in range(2):
        try:
            retry_prompt = prompt if not attempt else prompt + f"\nFix these validation issues: {last_error}"
            quiz = _generate_structured(retry_prompt, QuizSet, "quiz")
            return validate_quiz(quiz, pages, expected_count=num_questions)
        except (AIValidationError, ValidationError, ValueError) as exc:
            last_error = exc
    raise AIValidationError(f"Could not generate a valid quiz after retrying: {last_error}")


def generate_flashcards(formatted_text: str, weak_topics: list[str] | None = None) -> FlashcardSet:
    pages = parse_formatted_pages(formatted_text)
    context = prepare_document_context(formatted_text, pages,
        "create concise high-yield flashcards from the whole document")
    focus = f"Focus on these weak topics: {', '.join(weak_topics)}." if weak_topics else "Cover core concepts and definitions."
    prompt = f"""Create 6 high-yield question-and-answer flashcards.
{focus}
Keep front and back concise. Include an exact original source_page for each card.

SOURCE NOTES:
{context}"""
    result = _generate_structured(prompt, FlashcardSet, "flashcards")
    return validate_flashcards(result, pages)


def compare_notes_to_textbook(textbook_text: str, student_notes: str) -> NotesDiffReport:
    pages = parse_formatted_pages(textbook_text)
    context = prepare_document_context(textbook_text, pages,
        "compare student notes with the full official study material")
    if not student_notes.strip():
        raise ValueError("Student notes cannot be empty.")
    notes = student_notes.strip()
    if len(notes) > 12000:
        note_pages = parse_formatted_pages(notes) or [{"page": 1, "text": notes}]
        notes = prepare_document_context(notes, note_pages,
            "preserve all claims and concepts in the student's notes", max_context_chars=12000)
    prompt = f"""Compare student notes with the official material. Estimate coverage_percent
from 0 to 100. Identify well-covered concepts, important missing concepts, and
factual misconceptions. Each gap or misconception needs a correction and exact
official source_page. Do not mark a concept missing if it is present in different wording.

OFFICIAL SOURCE NOTES:
{context}

STUDENT NOTES:
{notes}"""
    result = _generate_structured(prompt, NotesDiffReport, "notes comparison")
    if not 0 <= result.coverage_percent <= 100:
        raise AIValidationError("Coverage percentage must be between 0 and 100.")
    return validate_notes_diff(result, pages)


def generate_audio_recap(formatted_text: str) -> tuple[str, bytes]:
    context = prepare_document_context(formatted_text,
        purpose="write a short audio recap of the full uploaded study document")
    prompt = f"""Write a natural spoken recap of about 120-140 words based on the source.
Use plain sentences only, no markdown or page markers. Cover central ideas without
adding outside facts. Start with a clear hook.

SOURCE NOTES:
{context}"""
    try:
        response = call_with_retry(
            lambda: get_client().models.generate_content(model=GEMINI_MODEL_ID, contents=prompt),
            label="Audio recap generation failed",
        )
        script = (getattr(response, "text", None) or "").strip()
        if not script:
            raise AIServiceError("Gemini returned an empty audio script.")
        buffer = io.BytesIO()
        gTTS(text=script, lang="en", slow=False).write_to_fp(buffer)
        return script, buffer.getvalue()
    except Exception as exc:
        if isinstance(exc, AIServiceError):
            raise
        raise AIServiceError(f"Audio recap generation failed: {exc}") from exc
