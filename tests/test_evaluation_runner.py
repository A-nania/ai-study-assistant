"""Tests for the evaluation runner's input validation."""

import json
from pathlib import Path

import pytest

from evaluation.run_deepeval import validate_records

ROOT = Path(__file__).resolve().parents[1]


def _questions():
    return json.loads(
        (ROOT / "evaluation" / "test_questions.json").read_text(encoding="utf-8")
    )["questions"]


def _record(question):
    record = {
        "question_id": question["id"],
        "actual_output": "Captured answer",
        "retrieved_pages": question["evidence_pages"][:5],
        "retrieval_context": ["Captured source passage"],
        "citations": [{"page": 1, "supports_claim": True, "format_valid": True}],
        "human_faithfulness_score": 5,
        "critical_unsupported_claim": False,
    }
    if question["category"] == "out_of_scope":
        record["out_of_scope_abstained"] = True
    return record


def test_validation_accepts_complete_dataset_records():
    questions = _questions()
    records = [_record(question) for question in questions]

    validate_records(questions, records)


def test_validation_rejects_missing_question_records():
    questions = _questions()
    records = [_record(question) for question in questions[:-1]]

    with pytest.raises(SystemExit, match="exactly the 30 dataset questions"):
        validate_records(questions, records)


def test_validation_rejects_invalid_human_score():
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["human_faithfulness_score"] = 6

    with pytest.raises(SystemExit, match="human_faithfulness_score"):
        validate_records(questions, records)

def test_validation_rejects_citation_without_format_status():
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["citations"][0].pop("format_valid")

    with pytest.raises(SystemExit, match="format_valid"):
        validate_records(questions, records)


def test_validation_rejects_failed_captures():
    questions = _questions()
    records = [_record(question) for question in questions]
    records[3]["capture_error"] = True

    with pytest.raises(SystemExit, match="capture failed"):
        validate_records(questions, records)


def test_validation_rejects_prompt_mismatches():
    questions = _questions()
    records = [_record(question) for question in questions]
    records[3]["prompt_matches_question"] = False

    with pytest.raises(SystemExit, match="differs from the dataset question"):
        validate_records(questions, records)


def test_validation_treats_unreviewed_scores_as_incomplete_not_as_a_value():
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["human_faithfulness_score"] = None
    records[1]["human_faithfulness_score"] = True
    records[2]["critical_unsupported_claim"] = None

    with pytest.raises(SystemExit) as excinfo:
        validate_records(questions, records)

    message = str(excinfo.value)
    assert "3 problem(s)" in message
    assert f"{questions[0]['id']}: human_faithfulness_score" in message
    assert f"{questions[1]['id']}: human_faithfulness_score" in message
    assert f"{questions[2]['id']}: critical_unsupported_claim" in message


def test_validation_requires_reviewed_abstention_for_out_of_scope():
    questions = _questions()
    records = [_record(question) for question in questions]
    out_of_scope = next(r for r in records if r["question_id"].startswith("O"))
    out_of_scope["out_of_scope_abstained"] = None

    with pytest.raises(SystemExit, match="out_of_scope_abstained"):
        validate_records(questions, records)


def test_validation_warns_about_missing_retrieval_evidence():
    questions = _questions()
    records = [_record(question) for question in questions]
    in_scope = next(r for r in records if r["question_id"].startswith("N"))
    in_scope["retrieval_context"] = []
    in_scope["retrieved_pages"] = []

    warnings = validate_records(questions, records)

    assert warnings == [
        f"{in_scope['question_id']}: no retrieval evidence was captured; it "
        "counts as a retrieval miss and DeepEval cannot score it."
    ]


def test_validation_returns_no_warnings_for_complete_records():
    questions = _questions()
    records = [_record(question) for question in questions]

    assert validate_records(questions, records) == []
