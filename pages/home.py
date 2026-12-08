
"""Home page for StudyForge AI."""

import html

import streamlit as st

from ui import (
    ALL_TOOLS,
    clear_document,
    handle_upload,
    load_sample_notes,
    render_page_header,
)


CARDS_PER_ROW = 3


def _render_tool_card(tool: dict, doc_loaded: bool):
    """Render one study tool card."""
    with st.container(key=f"tool_card_{tool['name']}"):
        st.markdown(f"**{tool['icon']} {tool['name']}**")

        st.markdown(
            f'<div class="tool-card-desc">'
            f'{html.escape(tool["desc"])}'
            f'</div>',
            unsafe_allow_html=True,
        )

        if st.button(
            "Open",
            icon=":material/arrow_forward:",
            key=f"tool_open_{tool['name']}",
            disabled=not doc_loaded,
            help="Upload a document first" if not doc_loaded else f"Open {tool['name']}",
            use_container_width=True,
        ):
            st.session_state["active_view"] = tool["name"]
            st.rerun()


def render(doc_loaded: bool):
    """Render the StudyForge home workspace."""
    render_page_header(
        "Welcome to StudyForge AI",
        "Upload your lecture notes or textbook to summarize, map concepts, "
        "teach back, and quiz yourself.",
    )

    if not doc_loaded:
        uploaded_file = st.file_uploader(
            "Upload study material (PDF, DOCX, TXT · max 25 MB)",
            type=["pdf", "docx", "txt"],
            key="primary_uploader",
        )

        handle_upload(uploaded_file)

        col_hint, col_sample = st.columns(
            [3.2, 1.3],
            vertical_alignment="center",
        )

        with col_hint:
            st.caption(
                "No file handy? Try the workspace with built-in "
                "Machine Learning lecture notes."
            )

        with col_sample:
            if st.button(
                "Load sample notes",
                icon=":material/bolt:",
                type="secondary",
                use_container_width=True,
            ):
                load_sample_notes()
                st.rerun()

    else:
        file_name = html.escape(
            st.session_state["file_name"]
        )

        st.markdown(
            f"""
            <div class="sf-card">
                <div class="sf-card-title">{file_name}</div>
                <div class="sf-card-body">
                    {len(st.session_state['pages'])} page(s) ·
                    {st.session_state['word_count']:,} words ·
                    Ready for study
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_continue, col_change, _ = st.columns([1.4, 1.2, 2])

        with col_continue:
            if st.button(
                "Continue Studying",
                icon=":material/arrow_forward:",
                type="primary",
                use_container_width=True,
            ):
                st.session_state["active_view"] = "Summary & Audio"
                st.rerun()

        with col_change:
            if st.button(
                "Change document",
                icon=":material/swap_horiz:",
                key="home_change_doc",
                type="secondary",
                use_container_width=True,
            ):
                clear_document()
                st.rerun()

    st.markdown(
        '<div class="section-label">Study Tools</div>',
        unsafe_allow_html=True,
    )

    if not doc_loaded:
        st.caption(
            "Upload a document (or load the sample notes) "
            "to unlock the tools below."
        )

    for start in range(0, len(ALL_TOOLS), CARDS_PER_ROW):
        row_tools = ALL_TOOLS[start:start + CARDS_PER_ROW]
        columns = st.columns(CARDS_PER_ROW, gap="medium")

        for column, tool in zip(columns, row_tools):
            with column:
                _render_tool_card(tool, doc_loaded)
