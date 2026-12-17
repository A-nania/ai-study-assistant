
"""Notes vs. Textbook comparison page."""

import hashlib
import html

import streamlit as st

from ai import MAX_NOTES_CHARS, compare_notes_to_textbook
from core.errors import safe_user_message
from extract import extract_text_from_file, format_pages_for_llm
from ui import render_page_header


def _make_signature(doc_hash: str, notes_text: str) -> str:
    """Identify the exact textbook and notes combination."""
    content = f"{doc_hash}\n{notes_text}"

    return hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()


def _run_comparison(
    formatted_text: str,
    doc_hash: str,
    notes_text: str,
) -> bool:
    """Generate a report without destroying the previous successful report."""
    signature = _make_signature(doc_hash, notes_text)

    try:
        with st.spinner("Auditing your notes against the textbook..."):
            new_report = compare_notes_to_textbook(
                formatted_text,
                notes_text,
            )

        st.session_state["notes_diff"] = new_report
        st.session_state["notes_diff_signature"] = signature

        st.session_state.pop("notes_diff_request", None)
        st.session_state.pop("notes_diff_generation_error", None)

        return True

    except Exception as err:
        st.session_state["notes_diff_request"] = {
            "doc_hash": doc_hash,
            "signature": signature,
            "notes_text": notes_text,
        }

        st.session_state["notes_diff_generation_error"] = str(err)

        st.error(
            "Notes comparison failed. "
            "Your previous successful report has been preserved."
        )

        st.caption(safe_user_message(err))
        return False


def _render_report(report):
    """Render the structured comparison report."""
    st.divider()

    st.markdown("#### Comparison results")
    st.metric(
        "Textbook coverage",
        f"{report.coverage_percent}%",
    )

    if report.well_covered:
        st.markdown("##### Well Covered")

        for item in report.well_covered:
            st.markdown(
                '<div class="sf-card sf-card-ok">'
                f'<div class="sf-card-body">{html.escape(item)}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    col_missing, col_misconceptions = st.columns(2, gap="large")

    with col_missing:
        st.markdown("##### Missing Concepts")

        if not report.missing_concepts:
            st.info("No major concepts missing.")

        for gap in report.missing_concepts:
            st.markdown(
                '<div class="sf-card sf-card-warn">'
                '<div class="sf-card-title">'
                f'{html.escape(gap.concept)}'
                f'<span class="sf-badge">Page {gap.source_page}</span>'
                '</div>'
                '<div class="sf-card-body">'
                f'{html.escape(gap.issue)}'
                '<br><b>Textbook:</b> '
                f'{html.escape(gap.correction)}'
                '</div></div>',
                unsafe_allow_html=True,
            )

    with col_misconceptions:
        st.markdown("##### Misconceptions & Fixes")

        if not report.misconceptions:
            st.info("No factual errors found.")

        for issue in report.misconceptions:
            st.markdown(
                '<div class="sf-card sf-card-err">'
                '<div class="sf-card-title">'
                f'{html.escape(issue.concept)}'
                f'<span class="sf-badge">Page {issue.source_page}</span>'
                '</div>'
                '<div class="sf-card-body">'
                f'{html.escape(issue.issue)}'
                '<br><b>Correction:</b> '
                f'{html.escape(issue.correction)}'
                '</div></div>',
                unsafe_allow_html=True,
            )


def render(formatted_text: str, doc_hash: str):
    """Render the notes comparison workspace."""
    render_page_header(
        "Notes vs. Textbook",
        "Compare your personal class notes against the official document "
        "to catch gaps and misconceptions.",
        doc_loaded=True,
    )

    st.markdown("#### Set up your comparison")
    st.caption("Use notes from the same topic or lecture for the most useful audit.")

    col_notes, col_reference = st.columns(
        [1.15, 1],
        gap="large",
    )

    with col_notes:
        st.markdown("##### 01 · Your notes")

        notes_file = st.file_uploader(
            "Upload notes file (optional)",
            type=["pdf", "docx", "txt"],
            key="notes_up",
        )

        pasted_notes = st.text_area(
            "Or paste your notes:",
            height=160,
            placeholder="Paste your rough notes here...",
            key="notes_pasted",
        )

    with col_reference:
        st.markdown("##### 02 · Textbook reference")

        with st.expander(
            "Preview loaded document text",
            expanded=True,
        ):
            preview = formatted_text[:1500]

            if len(formatted_text) > 1500:
                preview += "\n..."

            st.text(preview)

    notes_text = pasted_notes.strip()

    if notes_file is not None:
        try:
            extracted_notes = extract_text_from_file(
                notes_file.name,
                notes_file.getvalue(),
            )

            notes_text = format_pages_for_llm(
                extracted_notes
            ).strip()

        except Exception as err:
            st.error(f"Could not read your notes file: {safe_user_message(err)}")
            notes_text = ""

    if len(notes_text) > MAX_NOTES_CHARS:
        st.info(
            f"Your notes are {len(notes_text):,} characters long. Only the first "
            f"{MAX_NOTES_CHARS:,} characters are compared with the textbook."
        )

    current_signature = (
        _make_signature(doc_hash, notes_text)
        if notes_text
        else None
    )

    st.divider()
    if st.button(
        "Compare notes with textbook",
        icon=":material/plagiarism:",
        type="primary",
    ):
        if not notes_text:
            st.warning(
                "Upload a notes file or paste your notes first."
            )
        else:
            _run_comparison(
                formatted_text,
                doc_hash,
                notes_text,
            )

    request = st.session_state.get("notes_diff_request")

    if (
        request
        and request["doc_hash"] == doc_hash
        and request["signature"] == current_signature
        and st.session_state.get("notes_diff_generation_error")
    ):
        st.warning(
            "The previous comparison failed. "
            "You can retry using the same notes."
        )

        if st.button(
            "Retry Comparison",
            icon=":material/replay:",
        ):
            _run_comparison(
                formatted_text,
                doc_hash,
                request["notes_text"],
            )

    report = st.session_state.get("notes_diff")
    report_signature = st.session_state.get("notes_diff_signature")

    if (
        report is not None
        and current_signature
        and report_signature == current_signature
    ):
        _render_report(report)

    elif report is not None:
        st.caption(
            "The previous report is hidden because your notes have changed. "
            "Run a new audit to compare the current notes."
        )
