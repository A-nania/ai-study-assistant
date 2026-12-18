
"""Tests for the evaluation runner's input validation."""

import json
import sys
from pathlib import Path

import pytest

from evaluation import run_deepeval as runner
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
        "citations": [
            {"page": 1, "supports_claim": True, "format_valid": True}
        ],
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


@pytest.mark.parametrize(
    ("dataset_value", "results_value", "message"),
    [
        ([], {"records": []}, "Questions file must contain a JSON object"),
        ({"questions": {}}, {"records": []}, "'questions' list"),
        ({"questions": []}, [], "Results file must contain a JSON object"),
        ({"questions": []}, {"records": {}}, "'records' list"),
        ({"questions": []}, {}, "'records' list"),
    ],
)
def test_main_rejects_invalid_top_level_json_structures(
    tmp_path, monkeypatch, dataset_value, results_value, message
):
    questions_path = tmp_path / "questions.json"
    results_path = tmp_path / "results.json"
    questions_path.write_text(json.dumps(dataset_value), encoding="utf-8")
    results_path.write_text(json.dumps(results_value), encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_deepeval.py",
            "--questions",
            str(questions_path),
            "--results",
            str(results_path),
            "--validate-only",
        ],
    )

    with pytest.raises(SystemExit, match=message):
        runner.main()


@pytest.mark.parametrize(
    "bad_question",
    [None, [], "not a question", {}, {"id": ["N01"]}, {"id": "   "}],
)
def test_validation_rejects_malformed_dataset_questions(bad_question):
    questions = _questions()
    questions[0] = bad_question
    records = [_record(question) for question in _questions()]

    with pytest.raises(SystemExit, match="Question at index 0"):
        validate_records(questions, records)


def test_validation_rejects_duplicate_dataset_question_ids():
    questions = _questions()
    questions[1]["id"] = questions[0]["id"]
    records = [_record(question) for question in _questions()]

    with pytest.raises(SystemExit, match="unique id"):
        validate_records(questions, records)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("category", "unknown", "category"),
        ("category", [], "category"),
        ("category", {}, "category"),
        ("question", "", "question must be a non-empty string"),
        ("evidence_pages", [True], "evidence_pages"),
        ("evidence_pages", ["3"], "evidence_pages"),
        ("evidence_pages", [19], "page numbers from 1 to 18"),
        ("evidence_pages", [], "at least one expected evidence page"),
    ],
)
def test_validation_rejects_invalid_dataset_question_fields(
    field, value, message
):
    questions = _questions()
    questions[0][field] = value
    records = [_record(question) for question in _questions()]

    with pytest.raises(SystemExit, match=message):
        validate_records(questions, records)


def test_validation_rejects_missing_question_records():
    questions = _questions()
    records = [_record(question) for question in questions[:-1]]

    with pytest.raises(SystemExit, match="exactly the 30 dataset questions"):
        validate_records(questions, records)


@pytest.mark.parametrize(
    "bad_record",
    [
        None,
        [],
        "not a record",
        {},
        {"question_id": ["N01"]},
        {"question_id": {"id": "N01"}},
        {"question_id": ""},
        {"question_id": "   "},
    ],
)
def test_validation_rejects_malformed_result_records(bad_record):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0] = bad_record

    with pytest.raises(SystemExit, match="Result record at index 0"):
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


@pytest.mark.parametrize("bad_page", [19, 100])
def test_validation_rejects_retrieved_pages_beyond_document(bad_page):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["retrieved_pages"] = [bad_page]

    with pytest.raises(SystemExit, match="page numbers from 1 to 18"):
        validate_records(questions, records)


@pytest.mark.parametrize("bad_page", [19, 100])
def test_validation_rejects_citation_pages_beyond_document(bad_page):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["citations"][0]["page"] = bad_page

    with pytest.raises(SystemExit, match="page number from 1 to 18"):
        validate_records(questions, records)


@pytest.mark.parametrize("bad_page", [0, -1, True, "3", [], {}])
def test_validation_rejects_invalid_retrieved_page_numbers(bad_page):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["retrieved_pages"] = [bad_page]

    with pytest.raises(
        SystemExit,
        match="integer page numbers from 1 to 18",
    ):
        validate_records(questions, records)


@pytest.mark.parametrize("bad_context", [None, 7, "", "   ", []])
def test_validation_rejects_invalid_retrieval_context_entries(bad_context):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["retrieval_context"] = [bad_context]

    with pytest.raises(SystemExit, match="non-empty strings"):
        validate_records(questions, records)


@pytest.mark.parametrize("bad_page", [0, -1, True, "3", [], {}])
def test_validation_rejects_invalid_citation_page_numbers(bad_page):
    questions = _questions()
    records = [_record(question) for question in questions]
    records[0]["citations"][0]["page"] = bad_page

    with pytest.raises(
        SystemExit,
        match="positive integer page number",
    ):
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


def test_report_only_reports_partial_deepeval_mean():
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

    # A partial mean is useful for monitoring progress.
    # Completion status is tracked separately by the report.
    assert mean == pytest.approx(0.9)


def test_report_only_writes_report_without_calling_gemini(
    tmp_path, monkeypatch
):
    questions = _questions()
    records = [_record(question) for question in questions]
    results_path = tmp_path / "results.json"

    original_deepeval = {
        "metric": "FaithfulnessMetric",
        "judge_model": "gemini-3.5-flash",
        "results": [],
    }

    results_path.write_text(
        json.dumps(
            {
                "records": records,
                "deepeval": original_deepeval,
            }
        ),
        encoding="utf-8",
    )

    def fail_if_called(*args, **kwargs):
        raise AssertionError("report-only mode must not call DeepEval")

    monkeypatch.setattr(runner, "evaluate_faithfulness", fail_if_called)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_deepeval.py",
            "--questions",
            str(ROOT / "evaluation" / "test_questions.json"),
            "--results",
            str(results_path),
            "--report-only",
        ],
    )

    assert runner.main() == 0

    updated = json.loads(results_path.read_text(encoding="utf-8"))

    assert updated["run_status"] == (
        "human_review_completed_deepeval_pending"
    )
    assert updated["summary"]["deepeval_faithfulness_mean"] is None
    assert updated["deepeval"] == original_deepeval
    assert updated["human_review_status"] == "complete"


@pytest.mark.parametrize(
    "invalid_score",
    [
        None,
        True,
        "invalid",
        float("nan"),
        float("inf"),
        -0.1,
        1.1,
    ],
)
def test_judge_score_validation_rejects_invalid_values(invalid_score):
    with pytest.raises(
        SystemExit,
        match="invalid faithfulness score|outside the valid range",
    ):
        runner._validated_judge_score(invalid_score, "N01")


@pytest.mark.parametrize(
    "valid_score",
    [0, 0.0, 0.75, 1, "0.8"],
)
def test_judge_score_validation_accepts_valid_values(valid_score):
    assert runner._validated_judge_score(
        valid_score, "N01"
    ) == pytest.approx(float(valid_score))


def test_resume_filter_ignores_out_of_scope_and_duplicate_scores():
    questions = _questions()

    in_scope = next(
        question
        for question in questions
        if question["category"] != "out_of_scope"
    )
    out_of_scope = next(
        question
        for question in questions
        if question["category"] == "out_of_scope"
    )

    evaluated = runner._filter_resumable_results(
        [
            {"question_id": out_of_scope["id"], "score": 1.0},
            {"question_id": in_scope["id"], "score": 0.7},
            {"question_id": in_scope["id"], "score": 1.0},
        ],
        {
            question["id"]
            for question in questions
            if question["category"] != "out_of_scope"
        },
    )

    assert evaluated == [
        {"question_id": in_scope["id"], "score": 0.7}
    ]


def test_resume_filter_rejects_non_list_saved_results():
    assert runner._filter_resumable_results(None, {"N01"}) == []


@pytest.mark.parametrize(
    "invalid_state",
    [None, [], "invalid", 7],
)
def test_resume_state_falls_back_when_saved_deepeval_is_not_an_object(
    invalid_state,
):
    assert runner._get_deepeval_state(
        {"deepeval": invalid_state}
    ) == {}


def test_resume_state_preserves_valid_saved_deepeval_object():
    saved_state = {
        "judge_model": "gemini-2.5-flash",
        "results": [],
    }

    assert runner._get_deepeval_state(
        {"deepeval": saved_state}
    ) is saved_state


def test_resume_filter_ignores_unhashable_ids_and_boolean_scores():
    evaluated = runner._filter_resumable_results(
        [
            {"question_id": ["N01"], "score": 0.9},
            {"question_id": {"id": "N01"}, "score": 0.9},
            {"question_id": "N01", "score": True},
            {"question_id": "N01", "score": 0.75},
        ],
        {"N01"},
    )

    assert evaluated == [
        {"question_id": "N01", "score": 0.75}
    ]


def test_stored_mean_ignores_unhashable_ids_and_boolean_scores():
    questions = _questions()

    in_scope_ids = [
        question["id"]
        for question in questions
        if question["category"] != "out_of_scope"
    ]

    results = [
        {"question_id": question_id, "score": 0.8}
        for question_id in in_scope_ids
    ]

    results.extend(
        [
            {"question_id": ["N01"], "score": 1.0},
            {"question_id": {"id": "N01"}, "score": 1.0},
            {"question_id": in_scope_ids[0], "score": True},
        ]
    )

    assert _stored_deepeval_mean(
        questions,
        {"results": results},
    ) == pytest.approx(0.8)
def test_resume_filter_accepts_numeric_string_scores():
    evaluated = runner._filter_resumable_results(
        [
            {"question_id": "N01", "score": "0.9"},
        ],
        {"N01"},
    )

    assert evaluated == [
        {"question_id": "N01", "score": 0.9}
    ]


def test_stored_mean_accepts_numeric_string_scores():
    questions = _questions()

    in_scope_ids = [
        question["id"]
        for question in questions
        if question["category"] != "out_of_scope"
    ]

    results = [
        {"question_id": question_id, "score": "0.9"}
        for question_id in in_scope_ids
    ]

    assert runner._stored_deepeval_mean(
        questions,
        {"results": results},
    ) == pytest.approx(0.9)