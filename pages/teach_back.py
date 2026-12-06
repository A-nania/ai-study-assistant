"""Teach-Back Tutor page: streaming Socratic chat (duplicate-safe) and Feynman grader."""

import streamlit as st
from ai import grade_feynman_explanation, teach_back_chat_stream
from ui import render_page_header


def render(formatted_text: str):
    """Renders the Teach-Back Tutor view."""
    render_page_header(
        "Teach-Back Tutor",
        "Learn through Socratic dialogue or test your understanding with the Feynman grader.",
        doc_loaded=True,
    )

    c_mode, c_clear = st.columns([3, 1])
    with c_mode:
        mode = st.radio(
            "Mode",
            ["Socratic Tutor Chat", "Feynman: Grade My Explanation"],
            horizontal=True,
            label_visibility="collapsed",
        )
    with c_clear:
        if mode == "Socratic Tutor Chat" and st.button("Clear Chat", icon=":material/delete_outline:", use_container_width=True):
            st.session_state.pop("chat_history", None)
            st.session_state.pop("last_chat_prompt", None)
            st.rerun()

    if mode == "Socratic Tutor Chat":
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = [
                {
                    "role": "assistant",
                    "content": "Hi! Tell me which topic from your document you'd like to explore, or ask me to walk you through it step by step.",
                }
            ]

        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        user_input = st.chat_input("Ask a question or answer the tutor...")
        # Duplicate submission guard across Streamlit reruns
        if user_input and user_input != st.session_state.get("last_chat_prompt"):
            st.session_state["last_chat_prompt"] = user_input
            st.session_state["chat_history"].append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.markdown(user_input)

            with st.chat_message("assistant"):
                try:
                    reply = st.write_stream(
                        teach_back_chat_stream(
                            formatted_text, st.session_state["chat_history"][:-1], user_input
                        )
                    )
                    st.session_state["chat_history"].append({"role": "assistant", "content": reply})
                except Exception as err:
                    st.error(f"Tutor error: {err}")
    else:
        topic = st.text_input("Concept or topic", placeholder="e.g., Overfitting vs Underfitting")
        explanation = st.text_area(
            "Explain it in your own words (as if teaching a classmate):",
            height=150,
            placeholder="Write your explanation here...",
        )
        if st.button("Grade My Explanation", icon=":material/fact_check:", type="primary"):
            if not topic.strip() or not explanation.strip():
                st.warning("Please enter both a topic and your explanation.")
            else:
                try:
                    with st.spinner("Evaluating your explanation against the document..."):
                        st.session_state["feynman_grade"] = grade_feynman_explanation(
                            formatted_text, topic, explanation
                        )
                except Exception as err:
                    st.error(f"Grading failed: {err}")

        if "feynman_grade" in st.session_state:
            g = st.session_state["feynman_grade"]
            st.metric("Understanding Score", f"{g.score} / 10")
            st.caption(f"Source pages: {', '.join(f'Page {p}' for p in g.source_pages)}")
            col1, col2 = st.columns(2)
            with col1:
                st.success("**What you got right**")
                for item in g.what_you_got_right:
                    st.markdown(f"- {item}")
            with col2:
                st.warning("**Missing or inaccurate**")
                for item in g.missing_or_inaccurate:
                    st.markdown(f"- {item}")
            st.info(f"**Follow-up question:** {g.follow_up_question}")