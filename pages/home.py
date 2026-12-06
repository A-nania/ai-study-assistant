"""Home page: open workspace layout, primary uploader, active document card, and 5 clickable tool cards."""

import html
import streamlit as st
from ui import ALL_TOOLS, clear_document, handle_upload, load_sample_notes, render_page_header


def render(doc_loaded: bool):
    """Renders the refined Home workspace."""
    render_page_header(
        "Welcome to StudyForge AI",
        "Upload your lecture notes or textbook to summarize, map concepts, teach back, and quiz yourself.",
        doc_loaded=False,
    )

    if not doc_loaded:
        uploaded_file = st.file_uploader(
            "Upload study material (PDF, DOCX, TXT · max 25 MB)",
            type=["pdf", "docx", "txt"],
            key="primary_uploader",
        )
        handle_upload(uploaded_file)

        col_hint, col_sample = st.columns([3.2, 1.3], vertical_alignment="center")
        with col_hint:
            st.caption("No file handy? Try the workspace with built-in Machine Learning lecture notes.")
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
        st.markdown(
            f"""
            <div class="sf-card">
                <div class="sf-card-title">{html.escape(st.session_state['file_name'])}</div>
                <div class="sf-card-body">{len(st.session_state['pages'])} page(s) · {st.session_state['word_count']:,} words · Ready for study</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, _ = st.columns([1.4, 1.2, 2])
        with c1:
            if st.button(
                "Continue Studying",
                icon=":material/arrow_forward:",
                type="primary",
                use_container_width=True,
            ):
                st.session_state["active_view"] = "Summary & Audio"
                st.rerun()
        with c2:
            if st.button(
                "Change document",
                icon=":material/swap_horiz:",
                key="home_change_doc",
                type="secondary",
                use_container_width=True,
            ):
                clear_document()
                st.rerun()

    # 5 Clickable Study Tool Cards (flex-wrapped 3-col desktop, 2-col tablet, 1-col mobile)
    st.markdown('<div class="section-label">Study Tools</div>', unsafe_allow_html=True)

    cols = st.columns(len(ALL_TOOLS))
    for col, tool in zip(cols, ALL_TOOLS):
        with col:
            st.markdown('<span class="tool-card-anchor"></span>', unsafe_allow_html=True)
            card_label = f"**{tool['name']}**\n\n{tool['desc']}"
            if st.button(
                card_label,
                icon=tool["icon"],
                key=f"tool_card_{tool['name']}",
                disabled=not doc_loaded,
                help="Upload a document first" if not doc_loaded else f"Open {tool['name']}",
                use_container_width=True,
            ):
                st.session_state["active_view"] = tool["name"]
                st.rerun()