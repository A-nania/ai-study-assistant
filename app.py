"""
app.py
------
Main entry point for StudyForge AI. Sets page configuration, injects the
design system, renders the grouped sidebar, and routes to pages/.
"""

import streamlit as st
from pages import home, mind_map, notes_diff, quiz_flashcards, summary_audio, teach_back
from ui import inject_css, render_empty_state, render_sidebar

st.set_page_config(
    page_title="StudyForge AI",
    page_icon=":material/school:",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_css()

if "active_view" not in st.session_state:
    st.session_state["active_view"] = "Home"

doc_loaded = bool(st.session_state.get("pages"))
render_sidebar(doc_loaded)

view = st.session_state["active_view"]

if view == "Home":
    home.render(doc_loaded)
    st.stop()

if not doc_loaded:
    render_empty_state(view)
    st.stop()

pages = st.session_state["pages"]
formatted_text = st.session_state["formatted_text"]
doc_hash = st.session_state["doc_hash"]

if view == "Summary & Audio":
    summary_audio.render(doc_hash, formatted_text, pages)
elif view == "Concept Mind Map":
    mind_map.render(doc_hash, formatted_text)
elif view == "Teach-Back Tutor":
    teach_back.render(formatted_text)
elif view == "Notes vs. Textbook":
    notes_diff.render(formatted_text)
elif view == "Quiz & Flashcards":
    quiz_flashcards.render(formatted_text)