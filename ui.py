"""
ui.py
-----
Design system, grouped sidebar navigation, document state helpers,
and shared empty-state components for StudyForge AI.
"""

import hashlib
import streamlit as st
from extract import extract_text_from_file, format_pages_for_llm

SAMPLE_PAGES = [
    {
        "page": 1,
        "text": (
            "Introduction to Machine Learning\n"
            "Machine Learning (ML) is a subfield of AI where systems learn patterns from data "
            "instead of following explicitly programmed rules. The three main paradigms are "
            "Supervised Learning (labeled data, e.g., spam detection and price prediction), "
            "Unsupervised Learning (unlabeled data, e.g., customer clustering and PCA), and "
            "Reinforcement Learning (learning via rewards and penalties in an environment)."
        ),
    },
    {
        "page": 2,
        "text": (
            "Overfitting, Underfitting, and Generalization\n"
            "A model underfits when it is too simple to capture the underlying trend (high bias). "
            "A model overfits when it memorizes training noise and fails on unseen test data (high variance). "
            "To prevent overfitting, engineers use train/validation/test splits, cross-validation, "
            "regularization (L1/L2), and early stopping."
        ),
    },
]

NAV_GROUPS = {
    "WORKSPACE": [
        {
            "name": "Home",
            "icon": ":material/home:",
            "desc": "Upload documents and launch study tools.",
        },
        {
            "name": "Summary & Audio",
            "icon": ":material/description:",
            "desc": "Generate structured, page-cited summaries and audio recaps.",
        },
        {
            "name": "Concept Mind Map",
            "icon": ":material/hub:",
            "desc": "Explore key concepts and their relationships visually.",
        },
    ],
    "LEARNING": [
        {
            "name": "Teach-Back Tutor",
            "icon": ":material/school:",
            "desc": "Learn through Socratic conversations and Feynman explanations.",
        },
        {
            "name": "Notes vs. Textbook",
            "icon": ":material/menu_book:",
            "desc": "Identify missing concepts, gaps and misconceptions in your notes.",
        },
        {
            "name": "Quiz & Flashcards",
            "icon": ":material/psychology:",
            "desc": "Test your knowledge with adaptive questions and flashcards.",
        },
    ],
}

ALL_TOOLS = [
    page
    for group in NAV_GROUPS.values()
    for page in group
    if page["name"] != "Home"
]


def inject_css():
    """Injects the Linear/Notion-inspired dark design system CSS."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        .block-container {
            padding-top: 3.2rem;
            padding-bottom: 3.5rem;
            max-width: 980px;
        }

        /* Sidebar (#0E1420) */
        section[data-testid="stSidebar"] {
            background-color: #0E1420;
            border-right: 1px solid rgba(148, 163, 184, 0.14);
        }
        .sidebar-brand {
            font-size: 1.05rem;
            font-weight: 600;
            color: #F1F5F9;
            letter-spacing: -0.01em;
            padding-left: 0.25rem;
            margin-bottom: 1.25rem;
        }
        .sidebar-section-label {
            font-size: 0.7rem;
            font-weight: 600;
            letter-spacing: 0.07em;
            color: #94A3B8;
            margin: 1.1rem 0 0.4rem 0.25rem;
        }
        section[data-testid="stSidebar"] .stButton > button {
            justify-content: flex-start !important;
            text-align: left !important;
            background: transparent !important;
            border: 1px solid transparent !important;
            border-radius: 8px !important;
            padding: 0.45rem 0.7rem !important;
            min-height: 36px !important;
            font-size: 0.9rem !important;
            font-weight: 500;
            color: #CBD5E1 !important;
            transition: background-color 0.15s ease, color 0.15s ease;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background-color: #1C2637 !important;
            color: #F1F5F9 !important;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background-color: rgba(87, 139, 250, 0.14) !important;
            border-left: 3px solid #578BFA !important;
            color: #F1F5F9 !important;
            font-weight: 600;
        }

        /* Typography hierarchy */
        .page-title {
            font-size: 1.65rem;
            font-weight: 600;
            color: #F1F5F9;
            letter-spacing: -0.02em;
            line-height: 1.25;
            margin: 0 0 0.35rem 0;
        }
        .page-subtitle {
            font-size: 0.95rem;
            color: #94A3B8;
            line-height: 1.5;
            margin: 0 0 1.35rem 0;
        }
        .section-label {
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            color: #94A3B8;
            margin: 1.6rem 0 0.75rem 0;
        }
        .stCaption, [data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
            font-size: 0.88rem;
        }
        input::placeholder, textarea::placeholder {
            color: #94A3B8 !important;
            opacity: 1 !important;
        }

        /* Integrated File Uploader */
        [data-testid="stFileUploader"] section {
            background-color: #111827;
            border: 1px dashed rgba(87, 139, 250, 0.4);
            border-radius: 12px;
            padding: 1.25rem 1rem;
            transition: border-color 0.18s ease, background-color 0.18s ease;
        }
        [data-testid="stFileUploader"] section:hover {
            border-color: #578BFA;
            background-color: #151E2E;
        }

        /* Responsive 3 -> 2 -> 1 Column Study Tool Cards (no truncation) */
        div[data-testid="stHorizontalBlock"]:has(.tool-card-anchor) {
            display: flex !important;
            flex-wrap: wrap !important;
            gap: 1rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(.tool-card-anchor) > div[data-testid="column"] {
            flex: 0 0 calc(33.333% - 0.67rem) !important;
            max-width: calc(33.333% - 0.67rem) !important;
            width: calc(33.333% - 0.67rem) !important;
            min-width: 0 !important;
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button {
            height: 165px !important;
            min-height: 165px !important;
            width: 100% !important;
            display: flex !important;
            flex-direction: column !important;
            align-items: flex-start !important;
            justify-content: flex-start !important;
            text-align: left !important;
            background-color: #111827 !important;
            border: 1px solid rgba(148, 163, 184, 0.16) !important;
            border-radius: 12px !important;
            padding: 1.2rem !important;
            gap: 0.55rem !important;
            cursor: pointer !important;
            overflow: hidden !important;
            transition: transform 0.18s ease, border-color 0.18s ease, background-color 0.18s ease, box-shadow 0.18s ease !important;
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button:hover:not(:disabled) {
            transform: translateY(-2px);
            background-color: #161F30 !important;
            border-color: rgba(87, 139, 250, 0.45) !important;
            box-shadow: 0 8px 22px rgba(0, 0, 0, 0.28);
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button:disabled {
            opacity: 0.55;
            cursor: not-allowed !important;
        }
        /* Force natural multi-line wrapping inside cards—never truncate */
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button *,
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button div,
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button p {
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            text-align: left !important;
            max-width: 100% !important;
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button [data-testid="stIconMaterial"] {
            font-size: 1.35rem !important;
            color: #578BFA !important;
            margin-bottom: 0.25rem !important;
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button p {
            font-size: 0.87rem !important;
            line-height: 1.45 !important;
            color: #94A3B8 !important;
            margin: 0 !important;
        }
        div[data-testid="column"]:has(.tool-card-anchor) .stButton > button p strong {
            display: block;
            font-size: 1rem !important;
            font-weight: 600;
            color: #F1F5F9 !important;
            margin-bottom: 0.3rem;
        }

        /* Content & Active Document Cards */
        .sf-card {
            background-color: #111827;
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            margin-bottom: 0.85rem;
            transition: border-color 0.18s ease;
        }
        .sf-card:hover { border-color: rgba(87, 139, 250, 0.35); }
        .sf-card-title {
            font-size: 0.98rem;
            font-weight: 600;
            color: #F1F5F9;
            margin-bottom: 0.25rem;
        }
        .sf-card-body { font-size: 0.92rem; color: #CBD5E1; line-height: 1.55; }
        .sf-quote {
            font-size: 0.86rem;
            color: #94A3B8;
            font-style: italic;
            border-left: 2px solid #578BFA;
            padding-left: 0.65rem;
            margin-top: 0.55rem;
        }
        .sf-badge {
            display: inline-block;
            background-color: #1C2637;
            border: 1px solid rgba(87, 139, 250, 0.35);
            color: #93C5FD;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 999px;
            margin-left: 8px;
        }
        .sf-doc-pill {
            display: inline-block;
            background-color: #1C2637;
            border: 1px solid rgba(148, 163, 184, 0.2);
            color: #CBD5E1;
            font-size: 0.8rem;
            padding: 3px 10px;
            border-radius: 8px;
            margin-bottom: 0.75rem;
        }
        .sf-card-warn { border-left: 3px solid #F59E0B; }
        .sf-card-err  { border-left: 3px solid #EF4444; }
        .sf-card-ok   { border-left: 3px solid #22C55E; }

        .stButton > button {
            border-radius: 10px;
            font-size: 0.9rem;
            font-weight: 500;
            min-height: 40px;
            transition: border-color 0.15s ease, background-color 0.15s ease;
        }
        .stButton > button:focus-visible {
            outline: 2px solid #578BFA !important;
            outline-offset: 2px;
        }

        div[data-testid="stChatMessage"] {
            background-color: #111827;
            border: 1px solid rgba(148, 163, 184, 0.14);
            border-radius: 12px;
            padding: 0.75rem 1rem;
            margin-bottom: 0.65rem;
        }

        /* Tablet: 2 columns */
        @media (max-width: 1024px) {
            div[data-testid="stHorizontalBlock"]:has(.tool-card-anchor) > div[data-testid="column"] {
                flex: 0 0 calc(50% - 0.5rem) !important;
                max-width: calc(50% - 0.5rem) !important;
                width: calc(50% - 0.5rem) !important;
            }
        }
        /* Mobile: 1 column */
        @media (max-width: 640px) {
            .block-container { padding: 2.2rem 1rem 2.5rem 1rem !important; }
            .page-title { font-size: 1.45rem; }
            div[data-testid="stHorizontalBlock"]:has(.tool-card-anchor) > div[data-testid="column"] {
                flex: 0 0 100% !important;
                max-width: 100% !important;
                width: 100% !important;
            }
            div[data-testid="column"]:has(.tool-card-anchor) .stButton > button {
                height: auto !important;
                min-height: 135px !important;
            }
            .stButton > button { min-height: 44px; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def compute_doc_hash(formatted_text: str) -> str:
    """Returns a short SHA-256 hash of the document text for caching."""
    return hashlib.sha256(formatted_text.encode("utf-8")).hexdigest()[:16]


def reset_doc_state():
    """Clears per-session AI outputs when a different document is loaded."""
    for key in [
        "summary",
        "concept_map",
        "chat_history",
        "last_chat_prompt",
        "feynman_grade",
        "quiz",
        "quiz_submitted",
        "quiz_answers",
        "quiz_index",
        "weak_topics",
        "flashcards",
        "last_quiz_score",
        "notes_diff",
        "audio_recap",
    ]:
        st.session_state.pop(key, None)


def clear_document():
    """Removes the active document so the user can upload a new one."""
    for key in ["file_id", "doc_hash", "file_name", "pages", "formatted_text", "word_count"]:
        st.session_state.pop(key, None)
    reset_doc_state()


def store_loaded_document(file_id: str, file_name: str, pages: list[dict]):
    """Stores extracted pages, formatted text, and doc_hash in session_state."""
    formatted_text = format_pages_for_llm(pages)
    st.session_state["file_id"] = file_id
    st.session_state["file_name"] = file_name
    st.session_state["pages"] = pages
    st.session_state["formatted_text"] = formatted_text
    st.session_state["doc_hash"] = compute_doc_hash(formatted_text)
    st.session_state["word_count"] = sum(len(p["text"].split()) for p in pages)
    reset_doc_state()


def load_sample_notes():
    """Loads built-in Machine Learning sample notes."""
    store_loaded_document("sample_ml_notes", "Sample_ML_Notes.txt", SAMPLE_PAGES)


def handle_upload(uploaded_file):
    """Validates, extracts, and stores an uploaded file with friendly errors."""
    if uploaded_file is None:
        return
    file_id = f"{uploaded_file.name}_{uploaded_file.size}"
    if st.session_state.get("file_id") == file_id:
        return

    try:
        with st.status(f"Extracting text from **{uploaded_file.name}**...", expanded=False) as status:
            pages = extract_text_from_file(uploaded_file.name, uploaded_file.read())
            store_loaded_document(file_id, uploaded_file.name, pages)
            status.update(label="Document ready", state="complete")
        st.rerun()
    except ValueError as err:
        st.error(str(err))
    except Exception as err:
        st.error(f"Could not read file: {err}")


def render_sidebar(doc_loaded: bool):
    """Renders the compact, grouped sidebar navigation and active document footer."""
    with st.sidebar:
        st.markdown('<div class="sidebar-brand">StudyForge AI</div>', unsafe_allow_html=True)

        for group_name, items in NAV_GROUPS.items():
            st.markdown(f'<div class="sidebar-section-label">{group_name}</div>', unsafe_allow_html=True)
            for page in items:
                btn_type = "primary" if st.session_state["active_view"] == page["name"] else "secondary"
                if st.button(
                    page["name"],
                    icon=page["icon"],
                    key=f"nav_{page['name']}",
                    type=btn_type,
                    use_container_width=True,
                ):
                    st.session_state["active_view"] = page["name"]
                    st.rerun()

        if doc_loaded:
            st.divider()
            st.markdown('<div class="sidebar-section-label">ACTIVE DOCUMENT</div>', unsafe_allow_html=True)
            st.markdown(f"**{st.session_state['file_name']}**")
            st.caption(
                f"{len(st.session_state['pages'])} page(s) · {st.session_state['word_count']:,} words"
            )
            if st.button(
                "Switch document",
                icon=":material/swap_horiz:",
                key="sidebar_change_doc",
                use_container_width=True,
            ):
                clear_document()
                st.session_state["active_view"] = "Home"
                st.rerun()


def render_page_header(title: str, subtitle: str, doc_loaded: bool = False):
    """Consistent header block across all pages."""
    st.markdown(f'<div class="page-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="page-subtitle">{subtitle}</div>', unsafe_allow_html=True)
    if doc_loaded:
        st.markdown(
            f'<div class="sf-doc-pill">Active: {st.session_state["file_name"]} · {len(st.session_state["pages"])} page(s)</div>',
            unsafe_allow_html=True,
        )


def render_empty_state(feature_name: str):
    """Friendly empty state on feature pages when no document is loaded."""
    render_page_header(feature_name, "No study document is currently loaded.")
    st.info(f"Upload a PDF, DOCX, or TXT file on **Home** to use **{feature_name}**.")
    if st.button("Go to Home to Upload", icon=":material/upload_file:", type="primary"):
        st.session_state["active_view"] = "Home"
        st.rerun()