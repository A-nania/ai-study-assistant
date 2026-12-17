"""Tests for Day 4 evaluation capture helpers."""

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


def test_capture_accepts_bracketed_multiple_page_citations():
    result = {
        "reply": (
            "The practice tasks connect these ideas [Page 6, 14], "
            "and the hurdles exercises use iteration [Page 10 and 13]."
        ),
        "actions": [],
    }

    record = build_evaluation_record("H10", "Connect the lecture topics.", result)

    assert record["citations"] == [
        {"page": 6, "supports_claim": None, "format_valid": True},
        {"page": 14, "supports_claim": None, "format_valid": True},
        {"page": 10, "supports_claim": None, "format_valid": True},
        {"page": 13, "supports_claim": None, "format_valid": True},
    ]


def test_capture_keeps_part_markers_attached_to_the_correct_page():
    result = {
        "reply": "The source is shown here [Page 12, Part 2].",
        "actions": [],
    }

    record = build_evaluation_record("H10", "Find the function.", result)

    assert record["citations"] == [
        {"page": 12, "supports_claim": None, "format_valid": True}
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
