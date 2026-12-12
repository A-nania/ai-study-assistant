
"""Agent Mode: a document-grounded assistant that can use StudyLab tools."""

import streamlit as st

from agent import run_agent
from ui import render_page_header


def _reset_agent_conversation(doc_hash: str) -> None:
    """Start a fresh conversation when the active document changes."""
    if st.session_state.get("agent_document_hash") != doc_hash:
        st.session_state["agent_document_hash"] = doc_hash
        st.session_state["agent_chat_history"] = []
        st.session_state["agent_last_actions"] = []
        st.session_state["agent_active_quiz"] = None
        st.session_state["agent_last_quiz_result"] = None

    st.session_state.setdefault("agent_chat_history", [])
    st.session_state.setdefault("agent_last_actions", [])
    st.session_state.setdefault("agent_active_quiz", None)
    st.session_state.setdefault("agent_last_quiz_result", None)


def _hide_quiz_answers(value):
    """Remove answer-related fields from quiz tool output shown in the UI."""
    hidden_fields = {
        "correct_index",
        "correct_answer",
        "answer",
        "answer_key",
        "explanation",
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


def render(
    doc_hash: str,
    pages: list[dict],
    formatted_text: str,
    file_name: str,
    word_count: int,
) -> None:
    """Render the Agent Mode chat interface."""
    _reset_agent_conversation(doc_hash)

    render_page_header(
        "Agent Mode",
        "Ask questions, explore your material, or ask the agent to create a quiz. "
        "It can choose and use StudyLab tools when they are useful.",
        doc_loaded=True,
    )

    history = st.session_state["agent_chat_history"]

    top_left, top_right = st.columns([5, 1])

    with top_left:
        st.caption(
            "The agent works with your active document. "
            "Its conversation is separate from Teach-Back Tutor."
        )

    with top_right:
        if st.button(
            "New chat",
            key="agent_new_chat",
            use_container_width=True,
        ):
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

        if role not in ("user", "model"):
            continue

        with st.chat_message("assistant" if role == "model" else "user"):
            st.markdown(content)

    # Show the saved result independently of the conversation text.
    # This also makes the grade easy to find after a Streamlit rerun.
    last_result = st.session_state.get("agent_last_quiz_result")

    if isinstance(last_result, dict):
        with st.expander("Latest quiz result", expanded=False):
            score = last_result.get("score")
            total = last_result.get("total")
            percentage = last_result.get("percentage")

            if (
                isinstance(score, int)
                and isinstance(total, int)
                and isinstance(percentage, int)
                and total > 0
            ):
                st.metric(
                    "Your score",
                    f"{score}/{total}",
                    f"{percentage}%",
                )

            st.markdown(last_result.get("reply", ""))

    if st.session_state.get("agent_last_actions"):
        with st.expander("Tools used in the latest response"):
            for action in st.session_state["agent_last_actions"]:
                tool_name = action.get("tool", "Unknown tool")
                tool_result = action.get("result", {})

                safe_result = _student_safe_tool_result(
                    tool_name,
                    tool_result,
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
                    last_quiz_result=st.session_state.get(
                        "agent_last_quiz_result"
                    ),
                )

            reply = result.get(
                "reply",
                "I couldn't produce a response. Please try again.",
            )
            st.markdown(reply)

        st.session_state["agent_chat_history"] = result["history"]
        st.session_state["agent_last_actions"] = result.get("actions", [])

        st.session_state["agent_active_quiz"] = result.get(
            "active_quiz",
            st.session_state.get("agent_active_quiz"),
        )

        st.session_state["agent_last_quiz_result"] = result.get(
            "last_quiz_result",
            st.session_state.get("agent_last_quiz_result"),
        )

        st.rerun()

    except Exception:
        st.error(
            "The agent couldn't complete that request. "
            "Your previous conversation has been preserved."
        )
