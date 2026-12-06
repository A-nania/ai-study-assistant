import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from core.schemas import (
    DocumentSummary,
    ConceptMap,
    FeynmanGrade,
    QuizSet,
    FlashcardSet,
)

load_dotenv()

MODEL_ID = "gemini-3.5-flash-lite"


def get_client() -> genai.Client:
    return genai.Client(api_key=os.getenv("GEMINI_API_KEY"))


def generate_summary(formatted_text: str) -> DocumentSummary:
    client = get_client()
    prompt = f"""
You are an expert academic study assistant.
Analyze the following document and produce a structured, accurate study guide.
Rules:
- Ground every claim strictly in the provided text.
- Attach the exact integer source_page from the [Page X] markers.
- Keep definitions and takeaways clear, concise, and student-friendly.

Document:
{formatted_text}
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
    client = get_client()
    prompt = f"""
Extract the 10 to 15 most important concepts from this document and how they connect.
Rules:
- Every edge's source and target MUST exactly match a node id from your nodes list.
- Keep labels short (1-4 words) so the graph stays readable.

Document:
{formatted_text}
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


def teach_back_chat(
    formatted_text: str, chat_history: list[dict], user_message: str
) -> str:
    client = get_client()
    history_text = "\n".join(
        f"{m['role'].upper()}: {m['content']}" for m in chat_history[-8:]
    )
    prompt = f"""
You are a Socratic AI tutor teaching strictly from the uploaded document below.
Rules:
1. Only use facts from the document. If something is not covered, say: "That isn't covered in your uploaded document."
2. Always cite page numbers like [Page 3] when explaining a concept.
3. Teach one clear idea at a time (keep responses concise, 3-5 sentences) and end with ONE short check-in question to make sure the student understands before moving on.

Document:
{formatted_text}

Recent Conversation:
{history_text}

STUDENT: {user_message}
TUTOR:
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
    )
    return response.text


def grade_feynman_explanation(
    formatted_text: str, topic: str, user_explanation: str
) -> FeynmanGrade:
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
{formatted_text}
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


def generate_quiz(
    formatted_text: str,
    num_questions: int = 5,
    difficulty: str = "Medium",
    focus_topics: list[str] | None = None,
) -> QuizSet:
    client = get_client()
    focus_note = (
        f"Prioritize questions on these weak topics: {', '.join(focus_topics)}."
        if focus_topics
        else "Cover the most important concepts across the document."
    )
    prompt = f"""
Create a {difficulty}-difficulty multiple-choice quiz with exactly {num_questions} questions from the document below.
Rules:
- {focus_note}
- Every question must have exactly 4 options and a valid correct_index (0 to 3).
- Ground every question and explanation strictly in the document and include the exact integer source_page.

Document:
{formatted_text}
"""
    response = client.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=QuizSet,
        ),
    )
    return QuizSet.model_validate_json(response.text)


def generate_flashcards(formatted_text: str, weak_topics: list[str]) -> FlashcardSet:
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
{formatted_text}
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