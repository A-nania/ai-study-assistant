"""Home dashboard for the StudyForge AI learning workspace."""

from __future__ import annotations

from datetime import date
import html

import streamlit as st

from ui import ALL_TOOLS, handle_upload, load_sample_notes


TOOL_PRESENTATION = {
    "Summary & Audio": {
        "icon": ":material/description:",
        "badge": "✦",
        "color": "#34D399",
        "description": "Page-cited study guide and 60-second audio recap.",
    },
    "Concept Mind Map": {
        "icon": ":material/hub:",
        "badge": "✦",
        "color": "#34D399",
        "description": "Interactive knowledge graph of key ideas.",
    },
    "Teach-Back Tutor": {
        "icon": ":material/school:",
        "badge": "✦",
        "color": "#34D399",
        "description": "Socratic chat and Feynman explanation grader.",
    },
    "Notes vs. Textbook": {
        "icon": ":material/menu_book:",
        "badge": "✦",
        "color": "#34D399",
        "description": "Audit your notes for gaps and errors.",
    },
    "Quiz & Flashcards": {
        "icon": ":material/psychology:",
        "badge": "✦",
        "color": "#34D399",
        "description": "Adaptive MCQs and Anki CSV flashcards.",
    },
}


def _status_strip(doc_loaded: bool) -> None:
    """Show real document/session status only."""
    today = date.today().strftime("%A, %B %d")
    if doc_loaded:
        filename = st.session_state.get("file_name", "Untitled material")
        status = f"Active: {html.escape(filename)}"
        pages = len(st.session_state.get("pages", []))
        words = int(st.session_state.get("word_count", 0) or 0)
        pills = (
            f'<span class="sf-status-pill">{pages:,} pages</span>'
            f'<span class="sf-status-pill">{words:,} words</span>'
        )
        score = st.session_state.get("last_quiz_score")
        if score is not None:
            try:
                if isinstance(score, str) and "/" in score:
                    earned, possible = score.split("/", 1)
                    score_value = 100 * float(earned.strip()) / float(possible.strip())
                else:
                    score_value = float(score)
                    if 0 <= score_value <= 1:
                        score_value *= 100
                pills += f'<span class="sf-status-pill">Last Quiz: {score_value:.0f}%</span>'
            except (TypeError, ValueError, ZeroDivisionError):
                pass
    else:
        status = "No document loaded"
        pills = '<span class="sf-status-pill">Ready when you are</span>'

    st.markdown(
        '<div class="sf-status-strip">'
        '<div class="sf-status-left"><span class="sf-live-dot"></span>'
        f'<span>{html.escape(today)}</span><span>·</span>'
        f'<span class="sf-status-name">{status}</span></div>'
        f'<div class="sf-status-right">{pills}</div></div>',
        unsafe_allow_html=True,
    )


def _hero() -> None:
    st.markdown(
        '<div class="sf-home-center">'
        '<h1>How can I help you learn?</h1>'
        '<p>Bring your study material. Build understanding, one idea at a time.</p>'
        '</div>',
        unsafe_allow_html=True,
    )


def _render_upload_spotlight() -> None:
    with st.container(key="home_spotlight"):
        st.markdown(
            '<div class="sf-spotlight-label">＋ &nbsp; Upload Study Material '
            '(PDF, DOCX, TXT · max 25 MB)</div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "Upload study material",
            type=["pdf", "docx", "txt"],
            key=f"primary_uploader_{st.session_state.get('upload_widget_version', 0)}",
            label_visibility="collapsed",
        )
        handle_upload(uploaded)
        left, right = st.columns([1, 1], vertical_alignment="center")
        with left:
            st.caption("Drop a file above, or browse your computer.")
        with right:
            if st.button(
                "Try Sample ML Notes",
                icon=":material/auto_awesome:",
                key="try_sample_notes",
                use_container_width=True,
            ):
                load_sample_notes()
                st.rerun()


def _render_active_spotlight() -> None:
    filename = html.escape(st.session_state.get("file_name", "Untitled material"))
    pages = len(st.session_state.get("pages", []))
    words = int(st.session_state.get("word_count", 0) or 0)

    with st.container(key="home_spotlight"):
        st.markdown(
            '<div class="sf-spotlight-label">ACTIVE STUDY MATERIAL</div>'
            f'<div class="sf-spotlight-file">{filename}</div>'
            f'<div class="sf-spotlight-meta">{pages:,} pages · {words:,} words</div>',
            unsafe_allow_html=True,
        )
        prompt_col, send_col = st.columns([5, 1], vertical_alignment="bottom")
        with prompt_col:
            prompt = st.text_input(
                "Ask your document",
                placeholder="Ask anything about this document...",
                label_visibility="collapsed",
                key="home_document_prompt",
            )
        with send_col:
            send = st.button(
                "Send",
                icon=":material/arrow_forward:",
                type="primary",
                key="home_send_prompt",
                use_container_width=True,
            )

        continue_col, switch_col = st.columns([2, 1], vertical_alignment="center")
        with continue_col:
            if st.button(
                "Continue Studying",
                icon=":material/arrow_forward:",
                type="primary",
                key="home_continue_studying",
                use_container_width=True,
            ):
                st.session_state["active_view"] = "Summary & Audio"
                st.rerun()
        with switch_col:
            if st.button(
                "Switch Document",
                icon=":material/swap_horiz:",
                key="home_switch_document",
                use_container_width=True,
            ):
                from ui import clear_document
                clear_document()
                st.session_state["upload_widget_version"] = (
                    int(st.session_state.get("upload_widget_version", 0)) + 1
                )
                st.session_state["active_view"] = "Home"
                st.rerun()

        if send:
            if not prompt.strip():
                st.warning("Enter a question first.")
            else:
                initial_history = st.session_state.get("chat_history", [])
                if not initial_history:
                    initial_history = [{
                        "role": "assistant",
                        "content": (
                            "Let's work through your study material together. "
                            "I'll help you reason through it step by step."
                        ),
                    }]
                initial_history.append({"role": "user", "content": prompt.strip()})
                st.session_state["chat_history"] = initial_history
                st.session_state["tutor_pending_prompt"] = prompt.strip()
                st.session_state["tutor_autostart"] = True
                st.session_state["teach_back_mode"] = "Socratic Tutor Chat"
                st.session_state["active_view"] = "Teach-Back Tutor"
                st.rerun()


def _render_tool_cards(doc_loaded: bool) -> None:
    st.markdown('<div class="sf-tool-heading">STUDY TOOLS</div>', unsafe_allow_html=True)
    tool_rows = [ALL_TOOLS[:3], ALL_TOOLS[3:]]
    for row_tools in tool_rows:
        columns = st.columns(3, gap="medium")
        for col, tool in zip(columns, row_tools):
            presentation = TOOL_PRESENTATION[tool["name"]]
            with col:
                label = (
                    f"{presentation['badge']}  **{tool['name']}**\n\n"
                    f"{presentation['description']}"
                )
                if st.button(
                    label,
                    key=f"tool_card_{tool['name']}",
                    type="secondary",
                    disabled=not doc_loaded,
                    help="Upload a document first" if not doc_loaded else f"Open {tool['name']}",
                    use_container_width=True,
                ):
                    st.session_state["active_view"] = tool["name"]
                    st.rerun()


def render(doc_loaded: bool) -> None:
    """Render the Home dashboard."""
    _status_strip(doc_loaded)
    _hero()
    if doc_loaded:
        _render_active_spotlight()
    else:
        _render_upload_spotlight()
    _render_tool_cards(doc_loaded)
