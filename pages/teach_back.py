
"""Teach-Back Tutor: Socratic chat and Feynman grader."""

import hashlib

import streamlit as st

from ai import grade_feynman_explanation, teach_back_chat_stream
from core.errors import safe_user_message
from ui import render_page_header


def _run_tutor_response(formatted_text: str) -> bool:
    """Generate a response to the latest unanswered user message."""
    history = st.session_state.get("chat_history", [])

    if not history or history[-1]["role"] != "user":
        st.session_state.pop("tutor_pending_prompt", None)
        return False

    prompt = st.session_state["tutor_pending_prompt"]

    try:
        with st.chat_message("assistant"):
            with st.spinner("Preparing your explanation..."):
                reply = st.write_stream(
                    teach_back_chat_stream(
                        formatted_text,
                        history[:-1],
                        prompt,
                    )
                )

        if not reply or not reply.strip():
            raise RuntimeError("The tutor returned an empty response.")

        history.append({
            "role": "assistant",
            "content": reply,
        })

        st.session_state["chat_history"] = history[-40:]
        st.session_state.pop("tutor_pending_prompt", None)
        st.session_state.pop("tutor_generation_error", None)

        return True

    except Exception as err:
        st.session_state["tutor_generation_error"] = str(err)

        st.error(
            "The tutor could not complete that response. "
            "Your question is preserved. Retry when Gemini is available."
        )

        st.caption(safe_user_message(err))
        return False


def _feynman_signature(
    doc_hash: str,
    topic: str,
    explanation: str,
) -> str:
    """Identify the exact document and explanation being graded."""
    raw = f"{doc_hash}\n{topic.strip()}\n{explanation.strip()}"

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def _grade_safely(
    formatted_text: str,
    signature: str,
    topic: str,
    explanation: str,
) -> bool:
    """Replace a previous grade only after successful generation."""
    try:
        with st.spinner("Evaluating your explanation..."):
            new_grade = grade_feynman_explanation(
                formatted_text,
                topic,
                explanation,
            )

        st.session_state["feynman_grade"] = new_grade
        st.session_state["feynman_grade_signature"] = signature

        st.session_state.pop("feynman_generation_error", None)
        st.session_state.pop("feynman_grade_request", None)

        return True

    except Exception as err:
        st.session_state["feynman_generation_error"] = str(err)

        st.session_state["feynman_grade_request"] = {
            "signature": signature,
            "topic": topic,
            "explanation": explanation,
        }

        st.error(
            "Grading failed. Your previous successful grade "
            "has been preserved."
        )

        st.caption(safe_user_message(err))
        return False


def render(formatted_text: str, doc_hash: str):
    """Render the Teach-Back Tutor."""
    render_page_header(
        "Teach-Back Tutor",
        "Learn through detailed Socratic explanations or test your "
        "understanding with the Feynman grader.",
        doc_loaded=True,
    )

    st.markdown("#### Choose your learning mode")
    mode = st.radio(
        "Mode",
        ["Socratic Tutor Chat", "Feynman: Grade My Explanation"],
        horizontal=True,
        label_visibility="collapsed",
        key="teach_back_mode",
    )
    st.divider()

    if mode == "Socratic Tutor Chat":
        if st.session_state.pop("tutor_autostart", False):
            pending_prompt = st.session_state.get("tutor_pending_prompt")
            if pending_prompt:
                _run_tutor_response(formatted_text)
                st.rerun()

        st.markdown("#### Socratic tutor")
        st.caption("Ask questions, challenge an explanation, or work through a difficult idea one step at a time.")

        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = [
                {
                    "role": "assistant",
                    "content": (
                        "Let's work through your study material together. "
                        "Choose a topic, ask a question, or tell me which "
                        "concept you find difficult. I'll explain it step "
                        "by step, use examples where helpful, and check "
                        "your understanding."
                    ),
                }
            ]

        col_chat, col_clear = st.columns([4, 1])

        with col_clear:
            if st.button(
                "Clear Chat",
                icon=":material/delete_outline:",
                use_container_width=True,
            ):
                st.session_state.pop("chat_history", None)
                st.session_state.pop("tutor_pending_prompt", None)
                st.session_state.pop("tutor_generation_error", None)
                st.rerun()

        for message in st.session_state["chat_history"]:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        pending = st.session_state.get("tutor_pending_prompt")

        if pending:
            st.warning(
                "Your last question is still waiting for a tutor response."
            )

            if st.button(
                "Retry Tutor Response",
                icon=":material/replay:",
                type="primary",
            ):
                if _run_tutor_response(formatted_text):
                    st.rerun()

        user_input = st.chat_input(
            "Ask a question or answer the tutor...",
            disabled=bool(pending),
        )

        if user_input and user_input.strip() and not pending:
            prompt = user_input.strip()

            history = st.session_state["chat_history"]

            history = history[-39:]
            history.append({
                "role": "user",
                "content": prompt,
            })

            st.session_state["chat_history"] = history
            st.session_state["tutor_pending_prompt"] = prompt

            with st.chat_message("user"):
                st.markdown(prompt)

            if _run_tutor_response(formatted_text):
                st.rerun()

        return

    st.markdown("#### Feynman self-test")
    st.caption("Explain the concept in your own words. The tutor will identify strengths, gaps, and a useful follow-up question.")

    topic = st.text_input(
        "Concept or topic",
        placeholder="e.g., Overfitting vs Underfitting",
        key="feynman_topic",
    )

    explanation = st.text_area(
        "Explain it in your own words:",
        height=180,
        placeholder=(
            "Explain the concept as clearly as you can. "
            "Use your own words and examples."
        ),
        key="feynman_explanation",
    )

    current_signature = _feynman_signature(
        doc_hash,
        topic,
        explanation,
    )

    if st.button(
        "Grade My Explanation",
        icon=":material/fact_check:",
        type="primary",
    ):
        if not topic.strip() or not explanation.strip():
            st.warning("Enter both a topic and your explanation.")
        else:
            _grade_safely(
                formatted_text,
                current_signature,
                topic,
                explanation,
            )

    request = st.session_state.get("feynman_grade_request")

    if (
        request
        and request["signature"] == current_signature
        and st.session_state.get("feynman_generation_error")
    ):
        if st.button(
            "Retry Grading",
            icon=":material/replay:",
        ):
            _grade_safely(
                formatted_text,
                current_signature,
                topic,
                explanation,
            )

    # Read session state after the generation attempt.
    grade = st.session_state.get("feynman_grade")
    grade_signature = st.session_state.get("feynman_grade_signature")

    if grade is not None and grade_signature == current_signature:
        st.divider()

        score_col, source_col = st.columns([1, 2], gap="medium")
        with score_col:
            st.metric(
                "Understanding score",
                f"{grade.score} / 10",
            )
        with source_col:
            st.markdown("**Evaluation**")
            st.caption("Review the strengths and gaps below, then answer the follow-up question to deepen your understanding.")

        if grade.source_pages:
            st.caption(
                "Source pages: "
                + ", ".join(
                    f"Page {page}" for page in grade.source_pages
                )
            )
        else:
            st.caption("No source page references were returned.")

        col_right, col_missing = st.columns(2)

        with col_right:
            st.success("**What you got right**")

            if grade.what_you_got_right:
                for item in grade.what_you_got_right:
                    st.markdown(f"- {item}")
            else:
                st.write("No specific strengths were identified.")

        with col_missing:
            st.warning("**Missing or inaccurate**")

            if grade.missing_or_inaccurate:
                for item in grade.missing_or_inaccurate:
                    st.markdown(f"- {item}")
            else:
                st.write("No major gaps or inaccuracies were identified.")

        st.info(
            f"**Follow-up question:** {grade.follow_up_question}"
        )

    elif grade is not None:
        st.caption(
            "The previous grade is hidden because the document, topic, "
            "or explanation has changed. Grade the current explanation "
            "to see an updated result."
        )
