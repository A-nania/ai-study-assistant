
"""Tests for StudyLab generation helpers, page retrieval, and output schemas."""

import pytest
from pydantic import ValidationError

from ai import _parse_json_response, chunk_pages, retrieve_relevant_pages
from schemas import (
    ConceptMap,
    DocumentSummary,
    FeynmanGrade,
    QuizQuestion,
)


def test_parse_plain_json():
    result = _parse_json_response('{"title": "Python", "sections": []}')

    assert result["title"] == "Python"
    assert result["sections"] == []


def test_parse_json_inside_markdown_fence():
    response = """```json
    {"title": "Computer Science", "sections": []}
    ```"""

    result = _parse_json_response(response)

    assert result["title"] == "Computer Science"


def test_parse_json_rejects_invalid_json():
    with pytest.raises(ValueError):
        _parse_json_response('{"title": "Missing closing brace"')


def test_parse_json_rejects_non_object_json():
    with pytest.raises(ValueError):
        _parse_json_response('["not", "an", "object"]')


def test_chunk_pages_splits_oversized_page():
    pages = [
        {
            "page": 1,
            "text": "alpha beta gamma delta " * 100,
        }
    ]

    chunks = chunk_pages(pages, max_chars=120)

    assert len(chunks) > 1
    assert all(isinstance(chunk, str) for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)


def test_quiz_question_requires_four_options():
    with pytest.raises(ValidationError):
        QuizQuestion(
            question="What is Python?",
            options=["A programming language", "A snake"],
            correct_index=0,
            explanation="Python is a programming language.",
            topic="Python basics",
            source_page=1,
        )


def test_quiz_question_rejects_invalid_correct_index():
    with pytest.raises(ValidationError):
        QuizQuestion(
            question="What is Python?",
            options=["A", "B", "C", "D"],
            correct_index=4,
            explanation="Explanation",
            topic="Python basics",
            source_page=1,
        )


def test_feynman_grade_rejects_score_outside_range():
    with pytest.raises(ValidationError):
        FeynmanGrade(
            score=11,
            what_you_got_right=[],
            missing_or_inaccurate=[],
            source_pages=[1],
            follow_up_question="Can you explain this again?",
        )


def test_concept_map_rejects_duplicate_node_ids():
    with pytest.raises(ValidationError):
        ConceptMap(
            nodes=[
                {"id": "python", "label": "Python", "group": "core"},
                {"id": "python", "label": "Python Language", "group": "core"},
            ],
            edges=[],
        )


def test_concept_map_rejects_unknown_edge_target():
    with pytest.raises(ValidationError):
        ConceptMap(
            nodes=[
                {"id": "python", "label": "Python", "group": "core"},
            ],
            edges=[
                {
                    "source": "python",
                    "target": "unknown",
                    "relation": "uses",
                }
            ],
        )


def test_document_summary_accepts_valid_data():
    summary = DocumentSummary(
        title="Introduction to Python",
        tldr="Python is a programming language. It is widely used. It is beginner-friendly.",
        key_terms=[
            {
                "term": "Variable",
                "definition": "A named storage location.",
                "quote": "Variables store values.",
                "source_page": 1,
            }
        ],
        sections=[
            {
                "section_title": "Basics",
                "takeaways": ["Variables hold values."],
                "quote": "Variables store values.",
                "source_page": 1,
            }
        ],
    )

    assert summary.title == "Introduction to Python"
    assert summary.key_terms[0].source_page == 1



def test_page_retriever_finds_relevant_content_near_end_of_document():
    pages = [
        {"page": 1, "text": "Introduction to basic programming variables and loops."},
        {"page": 2, "text": "Data structures include arrays and linked lists."},
        {"page": 3, "text": "Operating systems manage processes and memory."},
        {"page": 4, "text": "Database systems organize relational tables."},
        {"page": 40, "text": "Quantum entanglement describes correlated quantum states."},
    ]

    result = retrieve_relevant_pages(
        pages,
        "Explain quantum entanglement and correlated quantum states",
        max_chars=500,
    )

    assert "[Page 40]" in result
    assert "Quantum entanglement" in result
    assert "[Page 1]" not in result


def test_page_retriever_preserves_page_markers_and_context_budget():
    pages = [
        {"page": number, "text": f"Neural networks learn features and representations. Page {number}."}
        for number in range(1, 21)
    ]

    result = retrieve_relevant_pages(
        pages,
        "neural networks learn features",
        max_chars=700,
    )

    assert "[Page " in result
    assert len(result) <= 700
