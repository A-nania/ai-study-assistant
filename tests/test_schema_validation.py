"""Tests for strict Pydantic schemas and semantic validators."""

import pytest
from pydantic import ValidationError

from ai_service.validators import validate_concept_map, validate_quiz
from core.exceptions import AIValidationError
from schemas import ConceptMap, QuizQuestion, QuizSet


def test_quiz_rejects_duplicate_options():
    with pytest.raises(ValidationError):
        QuizQuestion(question="Which is correct?", options=["A", "A", "C", "D"],
            correct_index=0, explanation="Because the source says so.", topic="Basics", source_page=1)


def test_quiz_rejects_invalid_source_page():
    quiz = QuizSet(questions=[QuizQuestion(question="Which is correct?", options=["A", "B", "C", "D"],
        correct_index=0, explanation="Source explanation.", topic="Basics", source_page=3)])
    with pytest.raises(AIValidationError):
        validate_quiz(quiz, pages=[{"page": 1, "text": "source"}])


def test_concept_map_rejects_unknown_edge_target():
    cmap = ConceptMap(nodes=[
        {"id": "one_node", "label": "One", "group": "core"},
        {"id": "two_node", "label": "Two", "group": "method"},
        {"id": "three_node", "label": "Three", "group": "application"},
    ], edges=[{"source": "one_node", "target": "missing_node", "relation": "uses"}])
    with pytest.raises(AIValidationError):
        validate_concept_map(cmap)
