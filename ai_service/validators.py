"""Structural and source-reference validation for generated study artifacts."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from core.exceptions import AIValidationError
from schemas import ConceptMap, DocumentSummary, FeynmanGrade, FlashcardSet, NotesDiffReport, QuizSet


def _valid_page_set(pages: list[dict[str, Any]] | None) -> set[int] | None:
    if pages is None:
        return None
    return {int(page["page"]) for page in pages}


def _check_pages(numbers: list[int], valid_pages: set[int] | None, label: str) -> None:
    if valid_pages is None:
        return
    invalid = sorted({int(number) for number in numbers if int(number) not in valid_pages})
    if invalid:
        raise AIValidationError(f"{label} contains invalid source page(s): {invalid}.")


def validate_summary(summary: DocumentSummary, pages=None) -> DocumentSummary:
    valid = _valid_page_set(pages)
    for term in summary.key_terms:
        _check_pages([term.source_page], valid, "A key term")
    for section in summary.sections:
        _check_pages([section.source_page], valid, "A section takeaway")
    return summary


def validate_concept_map(concept_map: ConceptMap) -> ConceptMap:
    if not 3 <= len(concept_map.nodes) <= 20:
        raise AIValidationError("Mind map must contain between 3 and 20 concepts.")
    ids = [node.id for node in concept_map.nodes]
    if len(ids) != len(set(ids)):
        raise AIValidationError("Mind map contains duplicate concept IDs.")
    known = set(ids)
    seen_edges: set[tuple[str, str, str]] = set()
    for edge in concept_map.edges:
        if edge.source not in known or edge.target not in known:
            raise AIValidationError("Mind map contains a relationship to an unknown concept.")
        if edge.source == edge.target:
            raise AIValidationError("Mind map contains a self-referencing relationship.")
        identity = (edge.source, edge.target, edge.relation.casefold())
        if identity in seen_edges:
            raise AIValidationError("Mind map contains duplicate relationships.")
        seen_edges.add(identity)
    if not concept_map.edges:
        raise AIValidationError("Mind map must contain at least one relationship.")
    return concept_map


def validate_feynman_grade(grade: FeynmanGrade, pages=None) -> FeynmanGrade:
    _check_pages(grade.source_pages, _valid_page_set(pages), "Feynman feedback")
    return grade


def validate_quiz(quiz: QuizSet, pages=None, expected_count: int | None = None) -> QuizSet:
    if not quiz.questions:
        raise AIValidationError("Gemini returned a quiz with no questions.")
    if expected_count is not None and len(quiz.questions) != expected_count:
        raise AIValidationError(f"Expected {expected_count} questions, but received {len(quiz.questions)}.")
    valid_pages = _valid_page_set(pages)
    for index, question in enumerate(quiz.questions, start=1):
        if len(question.options) != 4:
            raise AIValidationError(f"Question {index} must have exactly four answer options.")
        if len({option.strip().casefold() for option in question.options}) != 4:
            raise AIValidationError(f"Question {index} contains duplicate answer options.")
        if not 0 <= question.correct_index < 4:
            raise AIValidationError(f"Question {index} has an invalid correct answer index.")
        _check_pages([question.source_page], valid_pages, f"Quiz question {index}")
    return quiz


def validate_flashcards(cards: FlashcardSet, pages=None) -> FlashcardSet:
    if len(cards.cards) != 6:
        raise AIValidationError(f"Expected 6 flashcards, but received {len(cards.cards)}.")
    _check_pages([card.source_page for card in cards.cards], _valid_page_set(pages), "Flashcards")
    return cards


def validate_notes_diff(report: NotesDiffReport, pages=None) -> NotesDiffReport:
    valid_pages = _valid_page_set(pages)
    gaps = report.missing_concepts + report.misconceptions
    _check_pages([gap.source_page for gap in gaps], valid_pages, "Notes comparison")
    return report


def parse_structured_response(response: Any, schema, label: str):
    raw = getattr(response, "text", None)
    if not raw:
        raise AIValidationError(f"Gemini returned an empty {label} response.")
    try:
        return schema.model_validate_json(raw)
    except (ValidationError, ValueError, TypeError) as exc:
        raise AIValidationError(f"Gemini returned an invalid {label} structure: {exc}") from exc
