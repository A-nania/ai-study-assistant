"""Home workspace for StudyForge AI."""

import html

import streamlit as st

from ui import (
    ALL_TOOLS,
    clear_document,
    handle_upload,
    load_sample_notes,
)


CARDS_PER_ROW = 3


def _render_tool_card(tool: dict, doc_loaded: bool) -> None:
    """Render one consistent study-tool card."""
    with st.container(key=f"tool_card_{tool['name']}"):
        st.markdown(
            f"**{tool['icon']} {html.escape(tool['name'])}**"
        )
        st.markdown(
            f'<div class="tool-card-desc">{html.escape(tool["desc"])}</div>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Open tool",
            icon=":material/arrow_forward:",
            key=f"tool_open_{tool['name']}",
            disabled=not doc_loaded,
            help="Upload a document first" if not doc_loaded else f"Open {tool['name']}",
            use_container_width=True,
        ):
            st.session_state["active_view"] = tool["name"]
            st.rerun()


def _render_hero(loaded: bool) -> None:
    eyebrow = "YOUR STUDY WORKSPACE" if loaded else "YOUR PERSONAL STUDY WORKSPACE"
    heading = (
        'Ready to <span>learn.</span>'
        if loaded
        else 'Turn study material into<br><span>real understanding.</span>'
    )
    description = (
        "Your document is ready. Choose a study tool or continue to your summary."
        if loaded
        else "Upload lecture notes or a textbook. Understand difficult concepts, "
             "connect ideas, and test what you actually remember."
    )
    st.markdown(
        f'<div class="sf-home-hero">'
        f'<div class="sf-home-eyebrow">{eyebrow}</div>'
        f'<div class="sf-home-heading">{heading}</div>'
        f'<div class="sf-home-description">{description}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_upload_workspace() -> None:
    _render_hero(False)
    with st.container(border=True):
        st.markdown("#### Start with your document")
        st.caption("PDF, DOCX or TXT · Maximum file size: 25 MB")
        uploaded_file = st.file_uploader(
            "Choose a study document",
            type=["pdf", "docx", "txt"],
            key="primary_uploader",
            label_visibility="collapsed",
        )
        handle_upload(uploaded_file)
        st.divider()
        col_copy, col_action = st.columns([3, 1.4], vertical_alignment="center")
        with col_copy:
            st.markdown("**Want to explore first?**")
            st.caption("Try the built-in Machine Learning lecture notes.")
        with col_action:
            if st.button(
                "Try sample notes",
                icon=":material/bolt:",
                use_container_width=True,
            ):
                load_sample_notes()
                st.rerun()


def _render_active_document() -> None:
    _render_hero(True)
    file_name = html.escape(st.session_state.get("file_name", "Untitled document"))
    page_count = len(st.session_state.get("pages", []))
    word_count = st.session_state.get("word_count", 0)

    with st.container(border=True):
        st.markdown("**:material/description: ACTIVE DOCUMENT**")
        st.markdown(f"### {file_name}")
        st.markdown(
            '<span class="sf-status-ready">● Ready for study</span>',
            unsafe_allow_html=True,
        )
        st.divider()
        metric_cols = st.columns(3)
        metric_cols[0].metric("Pages", f"{page_count:,}")
        metric_cols[1].metric("Words", f"{word_count:,}")
        metric_cols[2].metric("Study tools", len(ALL_TOOLS))
        st.divider()
        col_continue, col_change = st.columns([2, 1])
        with col_continue:
            if st.button(
                "Continue studying",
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
                use_container_width=True,
            ):
                clear_document()
                st.rerun()


def _render_study_tools(doc_loaded: bool) -> None:
    st.markdown(
        '<div class="section-label">YOUR STUDY TOOLS</div>',
        unsafe_allow_html=True,
    )
    st.caption("Choose the approach that best supports your next study session.")
    if not doc_loaded:
        st.caption("Upload a document to unlock all six study experiences.")

    for start in range(0, len(ALL_TOOLS), CARDS_PER_ROW):
        row_tools = ALL_TOOLS[start:start + CARDS_PER_ROW]
        columns = st.columns(CARDS_PER_ROW, gap="medium")
        for column, tool in zip(columns, row_tools):
            with column:
                _render_tool_card(tool, doc_loaded)


def render(doc_loaded: bool) -> None:
    """Render the StudyForge home workspace."""
    if doc_loaded:
        _render_active_document()
    else:
        _render_upload_workspace()
    _render_study_tools(doc_loaded)
