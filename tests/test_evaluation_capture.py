"""Tests for Day 4 evaluation capture helpers."""

from pages.agent import build_evaluation_record


def test_capture_preserves_answer_and_exact_retrieval_context():
    passages = "[Page 4]\ncreate_world(avenues = 9, streets = 7)\n\n[Page 5]\nHarvest4"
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
    assert record["citations"] == [{"page": 4, "supports_claim": None}]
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
