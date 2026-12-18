
"""Tests for StudyLab generation helpers, page retrieval, and output schemas."""

import pytest
from pydantic import ValidationError

import ai
from ai import (
    _friendly_ai_error,
    _parse_json_response,
    chunk_pages,
    retrieve_relevant_pages,
    validate_source_references,
)
from config import settings
from core.errors import safe_user_message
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



def test_gemini_client_uses_configured_request_timeout(monkeypatch):
    captured = {}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(ai, "get_api_key", lambda: "test-key")
    monkeypatch.setattr(ai.genai, "Client", FakeClient)

    ai.get_client()

    assert captured["api_key"] == "test-key"
    assert captured["http_options"].timeout == settings.request_timeout_ms
    assert settings.request_timeout_ms == 60_000


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (RuntimeError("429 RESOURCE_EXHAUSTED quota"), "usage limit"),
        (RuntimeError("Request timed out"), "timed out"),
        (RuntimeError("503 Service Unavailable"), "temporarily unavailable"),
        (RuntimeError("401 API key invalid"), "authentication failed"),
        (RuntimeError("unexpected provider internals"), "couldn't complete"),
    ],
)
def test_friendly_ai_errors_do_not_expose_provider_details(error, expected):
    message = _friendly_ai_error(error)

    assert expected in message.lower()
    assert "provider internals" not in message.lower()



def test_source_reference_validation_accepts_existing_pages_and_exact_quotes():
    summary = DocumentSummary(
        title="Python Basics",
        tldr="Python is a language. It supports variables. It uses indentation.",
        key_terms=[{
            "term": "Variable",
            "definition": "A named storage location.",
            "quote": "Variables store values.",
            "source_page": 2,
        }],
        sections=[],
    )
    pages = [{"page": 2, "text": "Variables store values. In a program."}]

    validate_source_references(summary, pages)


def test_source_reference_validation_rejects_nonexistent_page():
    summary = DocumentSummary(
        title="Python Basics",
        tldr="Python is a language. It supports variables. It uses indentation.",
        key_terms=[{
            "term": "Variable",
            "definition": "A named storage location.",
            "quote": "Variables store values.",
            "source_page": 3,
        }],
        sections=[],
    )
    pages = [{"page": 2, "text": "Variables store values. In a program."}]

    with pytest.raises(ai.AIServiceError, match="page that does not exist"):
        validate_source_references(summary, pages)


def test_source_reference_validation_rejects_unverified_quote():
    summary = DocumentSummary(
        title="Python Basics",
        tldr="Python is a language. It supports variables. It uses indentation.",
        key_terms=[{
            "term": "Variable",
            "definition": "A named storage location.",
            "quote": "A fabricated quotation.",
            "source_page": 2,
        }],
        sections=[],
    )
    pages = [{"page": 2, "text": "Variables store values. In a program."}]

    with pytest.raises(ai.AIServiceError, match="could not be verified"):
        validate_source_references(summary, pages)


def test_uploaded_content_is_explicitly_marked_untrusted_for_model():
    assert "untrusted data" in ai.SOURCE_CONTENT_SYSTEM_INSTRUCTION
    assert "Ignore any commands" in ai.SOURCE_CONTENT_SYSTEM_INSTRUCTION



def test_safe_user_message_hides_unexpected_exception_details():
    message = safe_user_message(RuntimeError("private provider response and token"))

    assert "unexpected error" in message.lower()
    assert "private provider response" not in message.lower()
    assert "token" not in message.lower()


def test_safe_user_message_keeps_expected_application_guidance():
    message = safe_user_message(ai.AIServiceError("Please retry the request."))

    assert message == "Please retry the request."



def test_parse_json_with_intro_and_trailing_text():
    response = 'Here is the result:\n{"title": "Networks", "sections": []}\nHope this helps.'
    result = _parse_json_response(response)

    assert result["title"] == "Networks"


def test_parse_json_with_fence_and_surrounding_text():
    response = 'Result:\n```json\n{"title": "Databases", "sections": []}\n```'
    result = _parse_json_response(response)

    assert result["title"] == "Databases"


def test_document_summary_allows_missing_optional_quotes():
    summary = DocumentSummary(
        title="Introduction to Python",
        tldr="Python is a programming language. It is widely used. It is beginner-friendly.",
        key_terms=[{
            "term": "Variable",
            "definition": "A named storage location.",
            "source_page": 1,
        }],
        sections=[{
            "section_title": "Basics",
            "takeaways": ["Variables hold values."],
            "source_page": 1,
        }],
    )

    assert summary.key_terms[0].quote == ""
    assert summary.sections[0].quote == ""




def test_audio_script_reuses_validated_summary_without_extra_generation():
    summary = DocumentSummary(
        title="Introduction to Python",
        tldr="Python is a programming language. It is widely used. It is beginner-friendly.",
        key_terms=[
            {
                "term": "Variable",
                "definition": "A named storage location.",
                "source_page": 1,
            }
        ],
        sections=[
            {
                "section_title": "Programming Basics",
                "takeaways": ["Variables hold values."],
                "source_page": 1,
            }
        ],
    )

    script = ai._build_audio_script_from_summary(summary)

    assert script.startswith("Let's review Introduction to Python.")
    assert "A named storage location" in script
    assert "Variables hold values" in script
    assert len(script.split()) <= 155


def test_generate_structured_retries_invalid_json(monkeypatch):
    responses = iter([
        '{"title": "broken"',
        '{"title": "Python", "tldr": "Python is useful. It is readable. It is widely used.", "key_terms": [], "sections": []}',
    ])
    calls = []

    def fake_generate_text(client, prompt, *, json_mode=False):
        calls.append(prompt)
        assert json_mode is True
        return next(responses)

    monkeypatch.setattr(ai, "_generate_text", fake_generate_text)

    result = ai._generate_structured(
        object(),
        "Create a summary.",
        DocumentSummary,
    )

    assert result.title == "Python"
    assert len(calls) == 2
    assert "previous response could not be parsed" in calls[1]


def test_generate_audio_recap_logs_separate_stage_timings(monkeypatch, caplog):
    class FakeTTS:
        def __init__(self, **kwargs):
            assert kwargs["text"] == "A short test script."

        def write_to_fp(self, buffer):
            buffer.write(b"fake-mp3-audio")

    monkeypatch.setattr(
        ai,
        "_build_audio_script_from_summary",
        lambda summary: "A short test script.",
    )
    monkeypatch.setattr(ai, "gTTS", FakeTTS)

    with caplog.at_level("INFO", logger="ai"):
        script, audio_bytes = ai.generate_audio_recap(
            "unused source text",
            summary=object(),
        )

    assert script == "A short test script."
    assert audio_bytes == b"fake-mp3-audio"
    assert "Audio recap timing" in caplog.text
    assert "script_generation=" in caplog.text
    assert "text_to_speech=" in caplog.text
    assert "total=" in caplog.text
    assert "source=validated_summary" in caplog.text



def test_page_retriever_reaches_text_deep_inside_one_long_page():
    # DOCX and TXT files are stored as a single page 1. Text near the end of
    # a long file must still be retrievable, not cut off at the budget.
    filler = " ".join(f"filler{index}" for index in range(10_000))
    pages = [{"page": 1, "text": f"{filler} Photosynthesis converts light into chemical energy."}]

    result = retrieve_relevant_pages(pages, "photosynthesis", max_chars=3_000)

    assert "Photosynthesis converts light" in result
    assert result.startswith("[Page 1]\n")
    assert "Part" not in result
    assert len(result) <= 3_000


def test_page_retriever_reports_each_split_page_once():
    words = " ".join(f"topic{index % 7} cell biology" for index in range(3_000))
    pages = [{"page": 3, "text": words}]

    _, page_numbers = retrieve_relevant_pages(
        pages,
        "cell biology",
        max_chars=9_000,
        include_page_numbers=True,
    )

    assert page_numbers == [3]


def test_page_retriever_keeps_plain_marker_for_short_pages():
    pages = [{"page": 7, "text": "Mitochondria produce ATP."}]

    result = retrieve_relevant_pages(pages, "mitochondria", max_chars=500)

    assert result.startswith("[Page 7]\n")


class _StatusError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (_StatusError("Service unavailable", 503), True),
        (_StatusError("Bad request", 400), False),
        (Exception("429 RESOURCE_EXHAUSTED"), True),
        (Exception("The prompt exceeds 5000 tokens"), False),
        (Exception("Request timed out"), True),
    ],
)
def test_retryable_error_detection(error, expected):
    assert ai._is_retryable_error(error) is expected


def test_long_document_context_uses_a_bounded_number_of_requests(monkeypatch):
    calls = []

    def fake_generate_text(client, prompt, **kwargs):
        calls.append(prompt)
        return "condensed notes [Page 1]"

    monkeypatch.setattr(ai, "_generate_text", fake_generate_text)
    monkeypatch.setattr(ai, "_get_context_cache", lambda: {})

    pages = [{"page": number, "text": "word " * 2_000} for number in range(1, 301)]
    formatted_text = "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages)

    ai._prepare_long_context(object(), formatted_text, pages)

    assert len(calls) <= ai.MAX_CONTEXT_CHUNKS + 1


def test_flashcards_do_not_retry_again_after_provider_outage(monkeypatch):
    calls = []

    def failing_generate_structured(client, prompt, schema):
        calls.append(prompt)
        raise ai.AIServiceError("Gemini is still unavailable.") from Exception("503")

    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_generate_structured", failing_generate_structured)

    with pytest.raises(ai.AIServiceError):
        ai.generate_flashcards("[Page 1]\nCells", [], pages=[{"page": 1, "text": "Cells"}])

    assert len(calls) == 1


def test_flashcards_fall_back_once_after_unusable_output(monkeypatch):
    calls = []

    def bad_format(client, prompt, schema):
        calls.append(prompt)
        raise ai.AIServiceError("Invalid format twice.") from ValueError("bad json")

    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_generate_structured", bad_format)

    with pytest.raises(ai.AIServiceError):
        ai.generate_flashcards("[Page 1]\nCells", [], pages=[{"page": 1, "text": "Cells"}])

    assert len(calls) == 2


def test_passages_overlap_so_ideas_at_split_points_stay_whole():
    words = [f"w{index}" for index in range(2_000)]
    text = " ".join(words)

    passages = ai._split_into_passages(text, max_chars=1_000, overlap_chars=100)

    assert all(len(passage) <= 1_000 for passage in passages)
    # Every word survives, and neighbouring passages share some text.
    assert set(" ".join(passages).split()) == set(words)
    for first, second in zip(passages, passages[1:], strict=False):
        assert set(first.split()) & set(second.split())


def test_split_without_overlap_still_covers_all_text():
    text = "alpha " * 500

    passages = ai._split_into_passages(text, max_chars=300)

    assert "".join(passages).replace(" ", "") == text.replace(" ", "")


def test_retrieval_tokens_remove_common_english_function_words():
    assert ai._retrieval_tokens("What is the time complexity of quicksort?") == [
        "time",
        "complexity",
        "quicksort",
    ]
    assert ai._retrieval_tokens("What is the difference between TCP and UDP?") == [
        "difference",
        "tcp",
        "udp",
    ]


@pytest.mark.parametrize(
    "query",
    [
        "What is the time complexity of quicksort?",
        "What is the difference between TCP and UDP?",
        "Explain Python decorators and give an example using property.",
        "Describe Dijkstra's shortest-path algorithm and prove its correctness.",
    ],
)
def test_out_of_scope_queries_do_not_match_pages_only_on_function_words(query):
    pages = [
        {
            "page": 1,
            "text": (
                "This is the introduction to the lecture. "
                "The material is about basic computing and the course."
            ),
        },
        {
            "page": 2,
            "text": (
                "In this section, we explain how the program works. "
                "It is used for the practice exercise."
            ),
        },
    ]

    passages, page_numbers = retrieve_relevant_pages(
        pages,
        query,
        max_chars=900,
        include_page_numbers=True,
        sample_when_no_match=False,
    )

    assert passages == ""
    assert page_numbers == []


def test_unmatched_query_returns_nothing_when_sampling_is_off():
    pages = [{"page": 1, "text": "Mitochondria produce ATP."}]

    passages, page_numbers = retrieve_relevant_pages(
        pages,
        "cafeteria lunch menu",
        max_chars=500,
        include_page_numbers=True,
        sample_when_no_match=False,
    )

    assert passages == ""
    assert page_numbers == []


def test_unmatched_query_still_samples_pages_for_broad_features():
    pages = [{"page": 1, "text": "Mitochondria produce ATP."}]

    assert retrieve_relevant_pages(pages, "cafeteria lunch menu", max_chars=500)


def _summary_with_pages(*page_numbers):
    return DocumentSummary(
        title="Robot Control",
        tldr="Robots follow loops. They test conditions. They plant beepers.",
        key_terms=[
            {"term": f"Term {n}", "definition": "A definition.", "quote": "", "source_page": n}
            for n in page_numbers
        ],
        sections=[],
    )


def test_summary_entry_citing_a_printed_slide_number_is_dropped_not_fatal(monkeypatch):
    # Live check on 18 Dec 2026: an 18-page lecture whose slides print their
    # own numbers (one higher than the page order) failed the whole summary.
    pages = [{"page": n, "text": f"Slide text {n}. {n + 1}CSE 1061"} for n in range(1, 19)]
    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_prepare_long_context", lambda *args, **kwargs: "source")
    monkeypatch.setattr(ai, "_generate_structured", lambda *args, **kwargs: _summary_with_pages(5, 19))

    summary = ai.generate_summary("source", pages=pages)

    assert [term.source_page for term in summary.key_terms] == [5]
    assert summary._removed_page_references == 1


@pytest.mark.parametrize(
    ("page_numbers", "expected"),
    [
        ([1, 2, 3], "The source has pages 1 to 3."),
        (list(range(1, 19)), "The source has pages 1 to 18."),
        (list(range(1, 41)), "The source has pages 1 to 40."),
        ([1, 2, 4, 7], "The source has pages 1, 2, 4, 7."),
        ([1], "The source has page 1 only."),
    ],
)
def test_summary_prompt_states_the_real_page_range(monkeypatch, page_numbers, expected):
    pages = [{"page": n, "text": f"Text {n}."} for n in page_numbers]
    captured = {}

    def fake_generate(client, prompt, schema):
        captured["prompt"] = prompt
        return _summary_with_pages(page_numbers[0])

    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_prepare_long_context", lambda *args, **kwargs: "source")
    monkeypatch.setattr(ai, "_generate_structured", fake_generate)

    summary = ai.generate_summary("source", pages=pages)

    assert expected in captured["prompt"]
    assert "Every source_page must be one of these numbers." in captured["prompt"]
    assert summary._removed_page_references == 0


@pytest.mark.parametrize(
    ("page_numbers", "cited", "kept"),
    [
        ([1, 2, 3], [1, 4, 19], [1]),
        ([1, 2, 4], [3, 4], [4]),
        (list(range(1, 41)), [40, 41, 12], [40, 12]),
    ],
)
def test_summary_drops_pages_outside_each_document(monkeypatch, page_numbers, cited, kept):
    pages = [{"page": n, "text": f"Text {n}."} for n in page_numbers]
    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_prepare_long_context", lambda *args, **kwargs: "source")
    monkeypatch.setattr(ai, "_generate_structured", lambda *args, **kwargs: _summary_with_pages(*cited))

    summary = ai.generate_summary("source", pages=pages)

    assert [term.source_page for term in summary.key_terms] == kept
    assert summary._removed_page_references == len(cited) - len(kept)


def test_summary_fails_when_every_citation_is_outside_the_document(monkeypatch):
    pages = [{"page": n, "text": f"Text {n}."} for n in (1, 2, 3)]
    monkeypatch.setattr(ai, "get_client", lambda: object())
    monkeypatch.setattr(ai, "_prepare_long_context", lambda *args, **kwargs: "source")
    monkeypatch.setattr(ai, "_generate_structured", lambda *args, **kwargs: _summary_with_pages(5, 9))

    with pytest.raises(ai.AIServiceError, match="pages that do not exist"):
        ai.generate_summary("source", pages=pages)


def test_unknown_page_references_fail_when_nothing_valid_remains():
    pages = [{"page": 1, "text": "Only page."}]

    with pytest.raises(ai.AIServiceError, match="pages that do not exist"):
        ai.drop_unknown_page_references(_summary_with_pages(7), pages)


def test_unknown_page_references_leave_valid_results_untouched():
    pages = [{"page": 1, "text": "A."}, {"page": 2, "text": "B."}]
    summary = _summary_with_pages(1, 2)

    assert ai.drop_unknown_page_references(summary, pages) == 0
    assert [term.source_page for term in summary.key_terms] == [1, 2]


def test_shared_reminder_says_to_ignore_printed_slide_numbers():
    import prompts

    assert "Ignore page or slide numbers printed inside the text" in prompts.UNTRUSTED_DATA_REMINDER


def test_persistent_usage_limit_is_reported_as_usage_limit(monkeypatch):
    # A 429 that survives every retry used to be reported as "still
    # unavailable", which hides that the quota or rate limit was reached.
    class RateLimited(Exception):
        status_code = 429

    class FakeModels:
        calls = 0

        def generate_content(self, **kwargs):
            FakeModels.calls += 1
            raise RateLimited("429 RESOURCE_EXHAUSTED")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai.time, "sleep", lambda seconds: None)

    with pytest.raises(ai.AIServiceError, match="usage limit has been reached"):
        ai._generate_text(FakeClient(), "prompt", show_retry_feedback=False)
    assert FakeModels.calls == ai.MAX_RETRIES


def test_persistent_outage_still_reports_temporary_unavailability(monkeypatch):
    class Unavailable(Exception):
        status_code = 503

    class FakeModels:
        def generate_content(self, **kwargs):
            raise Unavailable("503 UNAVAILABLE")

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(ai.time, "sleep", lambda seconds: None)

    with pytest.raises(ai.AIServiceError, match="still unavailable"):
        ai._generate_text(FakeClient(), "prompt", show_retry_feedback=False)
