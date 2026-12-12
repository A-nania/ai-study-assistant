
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

        with st.chat_message(
            "assistant" if role == "model" else "user"
        ):
            st.markdown(content)

    if st.session_state.get("agent_last_actions"):
        with st.expander("Tools used in the latest response"):
            for action in st.session_state["agent_last_actions"]:
                tool_name = action.get("tool", "Unknown tool")
                result = action.get("result", {})

                st.markdown(f"**{tool_name}**")
                st.json(result)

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
                )

            reply = result.get(
                "reply",
                "I couldn't produce a response. Please try again.",
            )

            st.markdown(reply)

        st.session_state["agent_chat_history"] = result["history"]
        st.session_state["agent_last_actions"] = result.get("actions", [])
        st.rerun()

    except Exception as error:
        st.error(
            "The agent couldn't complete that request. "
            "Your previous conversation has been preserved."
        )
        st.caption(str(error))
