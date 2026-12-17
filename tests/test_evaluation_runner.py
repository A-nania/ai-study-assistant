"""Tests for the evaluation runner's input validation."""

import json
from pathlib import Path

import pytest

from evaluation.run_deepeval import _stored_deepeval_mean, validate_records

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



def test_report_only_uses_existing_deepeval_scores_when_all_in_scope_scores_exist():
    questions = _questions()
    judge_results = [
        {"question_id": question["id"], "score": 0.8}
        for question in questions
        if question["category"] != "out_of_scope"
    ]

    mean = _stored_deepeval_mean(
        questions,
        {"results": judge_results},
    )

    assert mean == pytest.approx(0.8)


def test_report_only_does_not_report_a_partial_deepeval_mean():
    questions = _questions()
    judge_results = [
        {"question_id": question["id"], "score": 0.9}
        for question in questions
        if question["category"] != "out_of_scope"
    ][:-1]

    mean = _stored_deepeval_mean(
        questions,
        {"results": judge_results},
    )

    assert mean is None
