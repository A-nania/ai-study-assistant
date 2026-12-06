import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from core.schemas import DocumentSummary, ConceptMap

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