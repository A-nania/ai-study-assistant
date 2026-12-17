"""Agent Mode: a document-grounded assistant that can use StudyLab tools."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import streamlit as st

from agent import run_agent
from ai import get_client
from config import settings
from core.errors import safe_user_message
from prompts import PROMPT_VERSION
from ui import render_page_header

logger = logging.getLogger(__name__)

PAGE_MARKER_RE = re.compile(r"\[Page (\d+)(?:, Part \d+)?\]", re.IGNORECASE)
PAGE_CITATION_RE = re.compile(
    r"\[Page (\d+)(?:, Part \d+)?\]|\bpages?\s+\d+(?:(?:\s*,\s*|\s+and\s+)\d+)*",
    re.IGNORECASE,
)


def _reset_agent_conversation(doc_hash: str) -> None:
    """Start a fresh conversation when the active document changes."""
    if st.session_state.get("agent_document_hash") != doc_hash:
        st.session_state["agent_document_hash"] = doc_hash
        st.session_state["agent_chat_history"] = []
        st.session_state["agent_last_actions"] = []
        st.session_state["agent_active_quiz"] = None
        st.session_state["agent_last_quiz_result"] = None
        st.session_state["evaluation_capture_records"] = []

    st.session_state.setdefault("agent_chat_history", [])
    st.session_state.setdefault("agent_last_actions", [])
    st.session_state.setdefault("agent_active_quiz", None)
    st.session_state.setdefault("agent_last_quiz_result", None)
    st.session_state.setdefault("evaluation_capture_records", [])


def _hide_quiz_answers(value):
    """Remove answer-related fields from quiz tool output shown in the UI."""
    hidden_fields = {
        "correct_index", "correct_answer", "answer", "answer_key", "explanation",
    }
    if isinstance(value, dict):
        return {
            key: _hide_quiz_answers(item)
            for key, item in value.items()
            if key.lower() not in hidden_fields
        }
    if isinstance(value, list):
        return [_hide_quiz_answers(item) for item in value]
    return value


def _student_safe_tool_result(tool_name: str, result):
    """Prepare tool output for display without changing the original result."""
    if "quiz" in tool_name.lower():
        return _hide_quiz_answers(result)
    return result


def _tool_payload(action: dict) -> dict:
    """Unwrap the standard result envelope returned by _execute_tool."""
    result = action.get("result", {})
    if not isinstance(result, dict):
        return {}
    payload = result.get("result", result)
    return payload if isinstance(payload, dict) else {}


def _extract_retrieval(actions: list[dict]) -> tuple[list[int], list[str]]:
    """Extract exact search passages and ranked page IDs from tool actions."""
    contexts: list[str] = []
    ranked_pages: list[int] = []

    for action in actions:
        tool_name = str(action.get("tool", "")).lower()
        if "search material" not in tool_name:
            continue

        # _execute_tool wraps successful tool output as {"result": payload}.
        # Handle both wrapped and unwrapped shapes for backwards compatibility.
        payload = _tool_payload(action)
        passages = payload.get("passages")
        if isinstance(passages, str) and passages.strip():
            contexts.append(passages)

        page_ids = payload.get("retrieved_pages", [])
        if isinstance(page_ids, list):
            for page_number in page_ids:
                if (
                    isinstance(page_number, int)
                    and not isinstance(page_number, bool)
                    and page_number not in ranked_pages
                ):
                    ranked_pages.append(page_number)

    # Fallback only for older tool results without explicit ranked page IDs.
    if not ranked_pages:
        for context in contexts:
            for match in PAGE_MARKER_RE.finditer(context):
                page_number = int(match.group(1))
                if page_number not in ranked_pages:
                    ranked_pages.append(page_number)

    return ranked_pages, contexts


def build_evaluation_record(
    question_id: str,
    question: str,
    result: dict,
) -> dict:
    """Build a faithful capture; human-review fields remain explicitly unset."""
    reply = str(result.get("reply", ""))
    actions = result.get("actions", [])
    retrieved_pages, retrieval_context = _extract_retrieval(actions)

    citations_by_page: dict[int, bool] = {}
    for match in PAGE_CITATION_RE.finditer(reply):
        if match.group(1):
            page_numbers = [int(match.group(1))]
            format_valid = True
        else:
            page_numbers = [
                int(value) for value in re.findall(r"\d+", match.group(0))
            ]
            format_valid = False

        for page_number in page_numbers:
            citations_by_page.setdefault(page_number, format_valid)

    record = {
        "question_id": question_id,
        "actual_output": reply,
        "retrieved_pages": retrieved_pages,
        "retrieval_context": retrieval_context,
        "citations": [
            {
                "page": page_number,
                "supports_claim": None,
                "format_valid": format_valid,
            }
            for page_number, format_valid in citations_by_page.items()
        ],
        "human_faithfulness_score": None,
        "critical_unsupported_claim": None,
        # The agent trace, for Day 3 style checks of tool choice, arguments
        # and step count. Captured as-is; nothing here is a judgement.
        "tool_calls": [
            {
                "tool": action.get("tool"),
                "arguments": action.get("arguments", {}),
            }
            for action in actions
            if isinstance(action, dict)
        ],
        "trace": result.get("trace"),
    }
    if question_id.startswith("O"):
        record["out_of_scope_abstained"] = None
    return record


def capture_evaluation_batch(
    questions: list[dict],
    pages: list[dict],
    formatted_text: str,
    file_name: str,
    word_count: int,
    on_progress=None,
) -> list[dict]:
    """Run the full evaluation set through fresh, independent Agent Mode turns."""
    client = get_client()
    records = []

    for index, question in enumerate(questions, start=1):
        question_id = question["id"]
        try:
            result = run_agent(
                user_message=question["question"],
                history=[],
                pages=pages,
                formatted_text=formatted_text,
                file_name=file_name,
                word_count=word_count,
                client=client,
            )
            record = build_evaluation_record(
                question_id,
                question["question"],
                result,
            )
        except Exception:
            record = build_evaluation_record(
                question_id,
                question["question"],
                {
                    "reply": "Evaluation capture failed for this question. Rerun this ID.",
                    "actions": [],
                },
            )
            record["capture_error"] = True

        records.append(record)
        if on_progress:
            on_progress(index, len(questions))

    return records


def _load_evaluation_questions() -> list[dict]:
    path = Path(__file__).resolve().parents[1] / "evaluation" / "test_questions.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload.get("questions", [])
    except (OSError, json.JSONDecodeError):
        return []


def render(
    doc_hash: str,
    pages: list[dict],
    formatted_text: str,
    file_name: str,
    word_count: int,
) -> None:
    """Render the Agent Mode chat interface and optional evaluation capture."""
    _reset_agent_conversation(doc_hash)

    render_page_header(
        "Agent Mode",
        "Ask questions, explore your material, or ask the agent to create a quiz. "
        "It can choose and use StudyLab tools when they are useful.",
        doc_loaded=True,
    )

    history = st.session_state["agent_chat_history"]
    capture_questions = _load_evaluation_questions()
    capture_options = ["Do not capture"] + [
        item["id"] for item in capture_questions if "id" in item
    ]

    with st.expander("Day 4 evaluation capture", expanded=False):
        st.caption(
            "Select the matching test ID before asking its question. "
            "StudyLab will export the exact answer and any search passages "
            "returned by its Agent Mode tools. Human review fields are left blank."
        )
        st.caption(
            "You can capture the full test set automatically. Each question runs "
            "as a fresh Agent Mode turn against the active document."
        )
        if st.button(
            f"Run all {len(capture_questions)} evaluation questions",
            key="run_evaluation_batch",
            use_container_width=True,
        ):
            progress = st.progress(0)
            progress_text = st.empty()

            def update_progress(completed: int, total: int) -> None:
                progress.progress(completed / total)
                progress_text.caption(
                    f"Captured {completed} of {total} evaluation questions."
                )

            with st.spinner("Running the evaluation set. Keep this page open..."):
                batch_records = capture_evaluation_batch(
                    questions=capture_questions,
                    pages=pages,
                    formatted_text=formatted_text,
                    file_name=file_name,
                    word_count=word_count,
                    on_progress=update_progress,
                )
            st.session_state["evaluation_capture_records"] = batch_records
            failed = sum(bool(item.get("capture_error")) for item in batch_records)
            if failed:
                st.warning(
                    f"Batch finished with {failed} capture failure(s). "
                    "Rerun those question IDs individually."
                )
            else:
                st.success(
                    f"Captured all {len(batch_records)} evaluation questions."
                )
            st.rerun()
        selected_id = st.selectbox(
            "Test question ID",
            capture_options,
            key="evaluation_capture_question_id",
        )
        selected_question = next(
            (item for item in capture_questions if item.get("id") == selected_id),
            None,
        )
        if selected_question:
            st.write(selected_question.get("question", ""))
        records = st.session_state["evaluation_capture_records"]
        st.caption(f"{len(records)} test responses captured in this session.")
        if records:
            export_payload = {
                "run_status": (
                    "capture_complete"
                    if (
                        {
                            item.get("id") for item in capture_questions
                            if item.get("id")
                        }.issubset({
                            record.get("question_id") for record in records
                        })
                        and not any(record.get("capture_error") for record in records)
                    )
                    else "capture_in_progress"
                ),
                # Log what produced these answers, so a later change of model
                # or prompt wording can be told apart from a change in quality.
                "model": settings.model_id,
                "prompt_version": PROMPT_VERSION,
                "records": records,
            }
            st.download_button(
                "Download captured evaluation JSON",
                data=json.dumps(export_payload, indent=2, ensure_ascii=False),
                file_name="studylab_evaluation_capture.json",
                mime="application/json",
                use_container_width=True,
                key="download_evaluation_capture",
            )

    top_left, top_right = st.columns([5, 1])
    with top_left:
        st.caption(
            "The agent works with your active document. "
            "Its conversation is separate from Teach-Back Tutor."
        )
    with top_right:
        if st.button("New chat", key="agent_new_chat", use_container_width=True):
            st.session_state["agent_chat_history"] = []
            st.session_state["agent_last_actions"] = []
            st.session_state["agent_active_quiz"] = None
            st.session_state["agent_last_quiz_result"] = None
            st.rerun()

    st.divider()
    if not history:
        st.markdown("### What would you like to work on?")
        st.markdown(
            "- Explain a difficult concept from this document.\n"
            "- Find where a topic is discussed.\n"
            "- Compare two ideas in the material.\n"
            "- Create a quiz based on the document."
        )

    for message in history:
        role = message.get("role")
        content = message.get("content", "")
        if role in ("user", "model"):
            with st.chat_message("assistant" if role == "model" else "user"):
                st.markdown(content)

    last_result = st.session_state.get("agent_last_quiz_result")
    if isinstance(last_result, dict):
        with st.expander("Latest quiz result", expanded=False):
            score = last_result.get("score")
            total = last_result.get("total")
            percentage = last_result.get("percentage")
            if (
                isinstance(score, int) and isinstance(total, int)
                and isinstance(percentage, int) and total > 0
            ):
                st.metric("Your score", f"{score}/{total}", f"{percentage}%")
            st.markdown(last_result.get("reply", ""))

    if st.session_state.get("agent_last_actions"):
        with st.expander("Tools used in the latest response"):
            for action in st.session_state["agent_last_actions"]:
                tool_name = action.get("tool", "Unknown tool")
                safe_result = _student_safe_tool_result(
                    tool_name, action.get("result", {})
                )
                st.markdown(f"**{tool_name}**")
                st.json(safe_result)

    prompt = st.chat_input(
        "Ask something about your material...",
        key="agent_chat_input",
    )
    if not prompt:
        return

    with st.chat_message("user"):
        st.markdown(prompt)

    try:
        with st.chat_message("assistant"):
            with st.spinner("Agent is working..."):
                result = run_agent(
                    user_message=prompt,
                    history=history,
                    pages=pages,
                    formatted_text=formatted_text,
                    file_name=file_name,
                    word_count=word_count,
                    active_quiz=st.session_state.get("agent_active_quiz"),
                    last_quiz_result=st.session_state.get("agent_last_quiz_result"),
                )
            reply = result.get(
                "reply", "I couldn't produce a response. Please try again."
            )
            st.markdown(reply)

        st.session_state["agent_chat_history"] = result["history"]
        st.session_state["agent_last_actions"] = result.get("actions", [])
        st.session_state["agent_active_quiz"] = result.get(
            "active_quiz", st.session_state.get("agent_active_quiz")
        )
        st.session_state["agent_last_quiz_result"] = result.get(
            "last_quiz_result", st.session_state.get("agent_last_quiz_result")
        )

        if selected_id != "Do not capture":
            question_text = (
                selected_question.get("question", prompt)
                if selected_question else prompt
            )
            captured = build_evaluation_record(
                selected_id, question_text, result
            )
            existing = st.session_state["evaluation_capture_records"]
            st.session_state["evaluation_capture_records"] = [
                item for item in existing
                if item.get("question_id") != selected_id
            ] + [captured]

        st.rerun()

    except Exception as error:
        logger.exception("Agent Mode request failed.")
        st.error(
            f"The agent couldn't complete that request: {safe_user_message(error)} "
            "Your previous conversation has been preserved."
        )
