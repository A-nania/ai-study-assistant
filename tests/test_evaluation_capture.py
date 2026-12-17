"""Tests for Day 4 evaluation capture helpers."""

import hashlib
import json
from pathlib import Path

import pytest

from pages.agent import build_evaluation_record


def test_capture_preserves_answer_and_exact_retrieval_context():
    passages = "[Page 4]\\ncreate_world(avenues = 9, streets = 7)\\n\\n[Page 5]\\nHarvest4"
    result = {
        "reply": "The world is created with 9 avenues and 7 streets. [Page 4]",
        "actions": [
            {
                "tool": "Search Material",
                "result": {
                    "found": True,
                    "passages": passages,
                    "retrieved_pages": [5, 4],
                },
            }
        ],
    }

    record = build_evaluation_record("N01", "How is the world created?", result)

    assert record["actual_output"] == result["reply"]
    assert record["retrieved_pages"] == [5, 4]
    assert record["retrieval_context"] == [passages]
    assert record["citations"] == [
        {"page": 4, "supports_claim": None, "format_valid": True}
    ]
    assert record["human_faithfulness_score"] is None
    assert record["critical_unsupported_claim"] is None


def test_capture_does_not_invent_retrieval_when_search_was_not_used():
    result = {"reply": "The lecture does not say.", "actions": []}

    record = build_evaluation_record("O01", "An unrelated question", result)

    assert record["retrieved_pages"] == []
    assert record["retrieval_context"] == []
    assert record["out_of_scope_abstained"] is None


def test_capture_ignores_non_search_tool_passages():
    result = {
        "reply": "Quiz generated.",
        "actions": [
            {
                "tool": "Generate Quiz",
                "result": {"passages": "[Page 9] not retrieval context"},
            }
        ],
    }

    record = build_evaluation_record("H01", "Make a quiz", result)

    assert record["retrieved_pages"] == []
    assert record["retrieval_context"] == []


def test_retriever_can_return_ranked_page_ids_without_changing_context():
    from ai import retrieve_relevant_pages

    pages = [
        {"page": 1, "text": "apples fruit orchard harvest"},
        {"page": 2, "text": "banana banana banana fruit"},
        {"page": 3, "text": "banana plant tropical fruit"},
    ]

    passages, ranked_pages = retrieve_relevant_pages(
        pages,
        "banana",
        max_chars=2_000,
        include_page_numbers=True,
    )

    assert ranked_pages[0] == 2
    assert set(ranked_pages) == {2, 3}
    assert "[Page 2]" in passages
    assert "[Page 3]" in passages
    assert "[Page 1]" not in passages


def test_capture_unwraps_agent_tool_result_envelope():
    passages = "[Page 2]\\nOUTLINE\\nConditionals\\nWhile-loops\\nPractice"
    result = {
        "reply": "The three topics are Conditionals, While-loops, and Practice. [Page 2]",
        "actions": [
            {
                "tool": "Search Material",
                "result": {
                    "result": {
                        "found": True,
                        "query": "lecture outline topics",
                        "passages": passages,
                        "retrieved_pages": [2, 1, 13],
                    }
                },
            }
        ],
    }

    record = build_evaluation_record("N01", "What are the three main topics?", result)

    assert record["retrieved_pages"] == [2, 1, 13]
    assert record["retrieval_context"] == [passages]
    assert record["citations"] == [
        {"page": 2, "supports_claim": None, "format_valid": True}
    ]


def test_capture_detects_plain_text_page_references_as_unformatted_citations():
    result = {
        "reply": "According to pages 10 and 13 of the document, the approaches differ.",
        "actions": [],
    }

    record = build_evaluation_record("H04", "Compare approaches.", result)

    assert record["citations"] == [
        {"page": 10, "supports_claim": None, "format_valid": False},
        {"page": 13, "supports_claim": None, "format_valid": False},
    ]



def test_batch_capture_runs_each_question_as_an_independent_agent_turn(monkeypatch):
    import pages.agent as agent_page

    calls = []
    client = object()

    def fake_run_agent(**kwargs):
        calls.append(kwargs)
        return {
            "reply": f"Answer for {kwargs['user_message']} [Page 2]",
            "actions": [
                {
                    "tool": "Search Material",
                    "result": {
                        "result": {
                            "passages": "[Page 2] Supporting lecture text",
                            "retrieved_pages": [2],
                        }
                    },
                }
            ],
        }

    monkeypatch.setattr(agent_page, "get_client", lambda: client)
    monkeypatch.setattr(agent_page, "run_agent", fake_run_agent)

    questions = [
        {"id": "N01", "question": "Question one"},
        {"id": "N02", "question": "Question two"},
    ]
    progress = []

    records = agent_page.capture_evaluation_batch(
        questions=questions,
        pages=[{"page": 2, "text": "Supporting lecture text"}],
        formatted_text="[Page 2] Supporting lecture text",
        file_name="Lecture-4.pdf",
        word_count=100,
        on_progress=lambda done, total: progress.append((done, total)),
    )

    assert [record["question_id"] for record in records] == ["N01", "N02"]
    assert all(record["retrieved_pages"] == [2] for record in records)
    assert all(record["retrieval_context"] for record in records)
    assert len(calls) == 2
    assert all(call["history"] == [] for call in calls)
    assert all(call["client"] is client for call in calls)
    assert progress == [(1, 2), (2, 2)]


def test_batch_capture_records_individual_failures_and_continues(monkeypatch):
    import pages.agent as agent_page

    monkeypatch.setattr(agent_page, "get_client", lambda: object())
    call_count = 0

    def fake_run_agent(**kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise RuntimeError("temporary failure")
        return {"reply": "Supported answer [Page 2]", "actions": []}

    monkeypatch.setattr(agent_page, "run_agent", fake_run_agent)

    records = agent_page.capture_evaluation_batch(
        questions=[
            {"id": "N01", "question": "Question one"},
            {"id": "N02", "question": "Question two"},
        ],
        pages=[{"page": 2, "text": "text"}],
        formatted_text="[Page 2] text",
        file_name="Lecture-4.pdf",
        word_count=10,
    )

    assert records[0]["capture_error"] is True
    assert records[1]["actual_output"] == "Supported answer [Page 2]"
    assert len(records) == 2


def test_capture_record_keeps_the_agent_trace():
    from pages.agent import build_evaluation_record

    result = {
        "reply": "Answer [Page 2]",
        "actions": [
            {
                "tool": "Search Material",
                "arguments": {"query": "loops"},
                "result": {"result": {"passages": "[Page 2]\nLoops", "retrieved_pages": [2]}},
            }
        ],
        "trace": {"model_calls": 2, "tool_calls": 1},
    }

    record = build_evaluation_record("N01", "What are loops?", result)

    assert record["tool_calls"] == [
        {"tool": "Search Material", "arguments": {"query": "loops"}}
    ]
    assert record["trace"] == {"model_calls": 2, "tool_calls": 1}
    # Human-review fields stay empty for the reviewer.
    assert record["human_faithfulness_score"] is None


# --- Capture provenance, status and ID validation -------------------------

ROOT = Path(__file__).resolve().parents[1]


def _dataset_questions():
    return json.loads(
        (ROOT / "evaluation" / "test_questions.json").read_text(encoding="utf-8")
    )["questions"]


def _record_for(question_id, **overrides):
    record = build_evaluation_record(
        question_id,
        f"Question {question_id}",
        {"reply": "Answer [Page 2]", "actions": []},
        captured_at="2026-12-17T00:00:00+00:00",
    )
    record.update(overrides)
    return record


def test_capture_records_question_prompt_and_timestamp():
    record = build_evaluation_record(
        "N04",
        "What command creates a world?",
        {"reply": "create_world [Page 4]", "actions": []},
        prompt="What command creates a world?",
        captured_at="2026-12-17T10:00:00+00:00",
    )

    assert record["question"] == "What command creates a world?"
    assert record["prompt"] == "What command creates a world?"
    assert record["prompt_matches_question"] is True
    assert record["captured_at"] == "2026-12-17T10:00:00+00:00"


def test_capture_flags_a_prompt_that_differs_from_the_selected_question():
    record = build_evaluation_record(
        "N04",
        "What command creates a world?",
        {"reply": "Hello!", "actions": []},
        prompt="hi",
    )

    assert record["prompt"] == "hi"
    assert record["prompt_matches_question"] is False
    assert record["captured_at"]


def test_capture_records_tool_outcomes_without_passages_or_answer_key():
    result = {
        "reply": "Not covered.",
        "actions": [
            {
                "tool": "Search Material",
                "result": {"result": {"found": False, "retrieved_pages": []}},
            },
            {"tool": "Generate Quiz", "result": {"error": "Choose between 1 and 20 questions."}},
            {
                "tool": "Generate Quiz",
                "result": {"result": {"questions": [{"correct_index": 2}]}},
            },
        ],
    }

    record = build_evaluation_record("O01", "Quicksort?", result)

    assert record["tool_outcomes"] == [
        {"tool": "Search Material", "outcome": "ok", "error": None,
         "found": False, "retrieved_pages": []},
        {"tool": "Generate Quiz", "outcome": "error",
         "error": "Choose between 1 and 20 questions.", "found": None,
         "retrieved_pages": []},
        {"tool": "Generate Quiz", "outcome": "ok", "error": None,
         "found": None, "retrieved_pages": []},
    ]
    assert "correct_index" not in json.dumps(record["tool_outcomes"])
    # A search that found nothing is recorded as missing evidence, not invented.
    assert record["retrieved_pages"] == []
    assert record["retrieval_context"] == []
    assert record["out_of_scope_abstained"] is None


def test_capture_keeps_slide_references_separate_from_page_citations():
    result = {"reply": "Slide 4 and slides 6 and 7 show this. [Page 3]", "actions": []}

    record = build_evaluation_record("N02", "Which checks?", result)

    assert record["slide_references"] == ["Slide 4", "slides 6 and 7"]
    assert record["citations"] == [
        {"page": 3, "supports_claim": None, "format_valid": True}
    ]


def test_capture_preserves_the_exact_reply_text():
    reply = "  Odd *formatting*\n\nkept exactly [Page 2]  "
    record = build_evaluation_record("N01", "Q", {"reply": reply, "actions": []})

    assert record["actual_output"] == reply


def test_upsert_replaces_a_repeated_capture_of_the_same_id():
    from pages.agent import upsert_capture_record

    first = _record_for("N01", actual_output="first")
    second = _record_for("N01", actual_output="second")
    records = upsert_capture_record([], first, {"N01", "N02"})
    records = upsert_capture_record(records, second, {"N01", "N02"})

    assert [record["actual_output"] for record in records] == ["second"]


def test_upsert_rejects_unknown_question_ids():
    from pages.agent import upsert_capture_record

    with pytest.raises(ValueError, match="Unknown evaluation question ID"):
        upsert_capture_record([], _record_for("X99"), {"N01"})


def test_capture_is_complete_only_when_every_dataset_id_is_present():
    from pages.agent import capture_summary

    questions = _dataset_questions()
    records = [_record_for(question["id"]) for question in questions]

    summary = capture_summary(records, questions)
    assert summary["run_status"] == "capture_complete"
    assert summary["captured"] == summary["expected"] == 30

    partial = capture_summary(records[:-1], questions)
    assert partial["run_status"] == "capture_in_progress"
    assert partial["missing"] == [questions[-1]["id"]]


@pytest.mark.parametrize(
    "problem",
    ["duplicate", "unexpected", "capture_error", "prompt_mismatch"],
)
def test_capture_is_not_complete_when_records_are_untrustworthy(problem):
    from pages.agent import capture_summary

    questions = _dataset_questions()
    records = [_record_for(question["id"]) for question in questions]
    if problem == "duplicate":
        records.append(_record_for("N01"))
    elif problem == "unexpected":
        records.append(_record_for("X99"))
    elif problem == "capture_error":
        records[0]["capture_error"] = True
    else:
        records[0]["prompt_matches_question"] = False

    summary = capture_summary(records, questions)

    assert summary["run_status"] == "capture_in_progress"


def test_capture_export_is_valid_json_with_provenance():
    from pages.agent import build_capture_export
    from prompts import PROMPT_VERSION

    questions = _dataset_questions()
    records = [_record_for(question["id"]) for question in questions]

    payload = build_capture_export(records, questions, "Lecture-4.pdf", "abc123")
    restored = json.loads(json.dumps(payload, ensure_ascii=False))

    assert restored["run_status"] == "capture_complete"
    assert restored["source_document"] == {"file_name": "Lecture-4.pdf", "doc_hash": "abc123"}
    assert restored["prompt_version"] == PROMPT_VERSION
    assert restored["model"]
    assert restored["exported_at"]
    assert len(restored["records"]) == 30
    # Human-review fields are carried through unset, never filled in.
    assert all(record["human_faithfulness_score"] is None for record in restored["records"])
    assert all(record["critical_unsupported_claim"] is None for record in restored["records"])
    out_of_scope = [r for r in restored["records"] if r["question_id"].startswith("O")]
    assert all(record["out_of_scope_abstained"] is None for record in out_of_scope)


def test_historical_capture_is_preserved_unchanged():
    path = ROOT / "evaluation" / "historical" / "2026-12-17_capture_pre_pr10.json"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    assert digest == "5032a405d34fda8ec94d80eb04bbd83ba3c498167dec95f8c1e7dab7cbccd522"

    data = json.loads(path.read_text(encoding="utf-8"))
    ids = [record["question_id"] for record in data["records"]]
    assert sorted(ids) == sorted(question["id"] for question in _dataset_questions())
    assert all(record["human_faithfulness_score"] is None for record in data["records"])
