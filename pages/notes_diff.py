"""Notes vs. Textbook page: structured comparison workspace and categorized audit results."""

import html
import streamlit as st
from ai import compare_notes_to_textbook
from extract import extract_text_from_file, format_pages_for_llm
from ui import render_page_header


def render(formatted_text: str):
    """Renders the Notes vs. Textbook view."""
    render_page_header(
        "Notes vs. Textbook",
        "Compare your personal class notes against the official document to catch gaps and misconceptions.",
        doc_loaded=True,
    )

    col_notes, col_ref = st.columns([1.3, 1], gap="large")
    with col_notes:
        st.markdown("##### Your Notes")
        notes_file = st.file_uploader("Upload notes file (optional)", type=["pdf", "docx", "txt"], key="notes_up")
        pasted_notes = st.text_area(
            "Or paste your notes:",
            height=160,
            placeholder="Paste your rough notes here...",
        )
    with col_ref:
        st.markdown("##### Official Reference")
        with st.expander("Preview loaded document text", expanded=True):
            st.text(formatted_text[:1500] + ("\n..." if len(formatted_text) > 1500 else ""))

    if st.button("Audit My Notes", icon=":material/plagiarism:", type="primary"):
        try:
            notes_text = pasted_notes.strip()
            if notes_file is not None:
                extracted_notes = extract_text_from_file(notes_file.name, notes_file.getvalue())
                notes_text = format_pages_for_llm(extracted_notes)

            if not notes_text:
                st.warning("Please upload a notes file or paste your notes above.")
            else:
                with st.status("Auditing your notes against the textbook...", expanded=False) as status:
                    st.session_state["notes_diff"] = compare_notes_to_textbook(formatted_text, notes_text)
                    status.update(label="Audit complete", state="complete")
        except ValueError as err:
            st.error(str(err))
        except Exception as err:
            st.error(f"Notes comparison failed: {err}")

    if "notes_diff" in st.session_state:
        rep = st.session_state["notes_diff"]
        st.divider()
        st.metric("Textbook Coverage", f"{rep.coverage_percent}%")

        if rep.well_covered:
            with st.container():
                st.markdown("##### Well Covered")
                for item in rep.well_covered:
                    st.markdown(
                        f'<div class="sf-card sf-card-ok"><div class="sf-card-body">{html.escape(item)}</div></div>',
                        unsafe_allow_html=True,
                    )

        col_m, col_e = st.columns(2, gap="large")
        with col_m:
            st.markdown("##### Missing Concepts")
            if not rep.missing_concepts:
                st.info("No major concepts missing.")
            for gap in rep.missing_concepts:
                st.markdown(
                    f'<div class="sf-card sf-card-warn"><div class="sf-card-title">{html.escape(gap.concept)}<span class="sf-badge">Page {gap.source_page}</span></div><div class="sf-card-body">{html.escape(gap.issue)}<br><b>Textbook:</b> {html.escape(gap.correction)}</div></div>',
                    unsafe_allow_html=True,
                )

        with col_e:
            st.markdown("##### Misconceptions & Fixes")
            if not rep.misconceptions:
                st.info("No factual errors found.")
            for err in rep.misconceptions:
                st.markdown(
                    f'<div class="sf-card sf-card-err"><div class="sf-card-title">{html.escape(err.concept)}<span class="sf-badge">Page {err.source_page}</span></div><div class="sf-card-body">{html.escape(err.issue)}<br><b>Correction:</b> {html.escape(err.correction)}</div></div>',
                    unsafe_allow_html=True,
                )