
"""Main entry point for StudyLab."""

import streamlit as st

from pages import (
    agent,
    home,
    mind_map,
    notes_diff,
    quiz_flashcards,
    summary_audio,
    teach_back,
)

from state import initialize_session_state
from ui import inject_css, render_empty_state, render_sidebar


st.set_page_config(
    page_title="StudyLab",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------
# APPLICATION INITIALIZATION
# ---------------------------------------------------------

initialize_session_state()
inject_css()

doc_loaded = bool(
    st.session_state.get("pages")
    and st.session_state.get("formatted_text")
)


# ---------------------------------------------------------
# SIDEBAR NAVIGATION
# ---------------------------------------------------------

render_sidebar(doc_loaded)

with st.sidebar:
    agent_active = st.session_state.get("active_view") == "Agent Mode"

    if st.button(
        "Agent Mode",
        icon=":material/auto_awesome:",
        key="nav_agent_mode",
        type="primary" if agent_active else "secondary",
        use_container_width=True,
    ):
        st.session_state["active_view"] = "Agent Mode"
        st.rerun()


# ---------------------------------------------------------
# PAGE ROUTING
# ---------------------------------------------------------

view = st.session_state["active_view"]

if view == "Home":
    home.render(doc_loaded)
    st.stop()


if not doc_loaded:
    render_empty_state(view)
    st.stop()


# ---------------------------------------------------------
# ACTIVE DOCUMENT CONTEXT
# ---------------------------------------------------------

pages = st.session_state["pages"]
formatted_text = st.session_state["formatted_text"]
doc_hash = st.session_state["doc_hash"]


# ---------------------------------------------------------
# FEATURE ROUTES
# ---------------------------------------------------------

if view == "Summary & Audio":
    summary_audio.render(
        doc_hash,
        formatted_text,
        pages,
    )

elif view == "Concept Mind Map":
    mind_map.render(
        doc_hash,
        formatted_text,
    )

elif view == "Teach-Back Tutor":
    teach_back.render(
        formatted_text,
        doc_hash,
    )

elif view == "Notes vs. Textbook":
    notes_diff.render(
        formatted_text,
        doc_hash,
    )

elif view == "Quiz & Flashcards":
    quiz_flashcards.render(
        formatted_text,
    )

elif view == "Agent Mode":
    agent.render(
        doc_hash=doc_hash,
        pages=pages,
        formatted_text=formatted_text,
        file_name=st.session_state.get(
            "file_name",
            "Untitled document",
        ),
        word_count=st.session_state.get(
            "word_count",
            0,
        ),
    )

else:
    st.error(f"Unknown page: {view}")

    if st.button("Return to Home"):
        st.session_state["active_view"] = "Home"
        st.rerun()
