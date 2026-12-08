
"""StudyForge AI design system, navigation, and shared UI components."""

import html

import streamlit as st

from extract import extract_text_from_file
from state import (
    clear_document_state,
    compute_doc_hash,
    store_document,
)


# ---------------------------------------------------------
# SAMPLE DOCUMENT
# ---------------------------------------------------------

SAMPLE_PAGES = [
    {
        "page": 1,
        "text": (
            "Introduction to Machine Learning\n"
            "Machine Learning (ML) is a subfield of AI where systems learn patterns "
            "from data instead of following explicitly programmed rules. The three "
            "main paradigms are Supervised Learning (labeled data, e.g., spam "
            "detection and price prediction), Unsupervised Learning (unlabeled data, "
            "e.g., customer clustering and PCA), and Reinforcement Learning "
            "(learning via rewards and penalties in an environment)."
        ),
    },
    {
        "page": 2,
        "text": (
            "Overfitting, Underfitting, and Generalization\n"
            "A model underfits when it is too simple to capture the underlying trend "
            "(high bias). A model overfits when it memorizes training noise and fails "
            "on unseen test data (high variance). To prevent overfitting, engineers "
            "use train/validation/test splits, cross-validation, regularization "
            "(L1/L2), and early stopping."
        ),
    },
]


# ---------------------------------------------------------
# NAVIGATION
# ---------------------------------------------------------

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


# ---------------------------------------------------------
# DESIGN SYSTEM
# ---------------------------------------------------------

def inject_css():
    """Inject the global StudyForge visual design system."""

    st.markdown(
        """
        <style>
        @import url(
            'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap'
        );

        /* ---------------------------------------------
           GLOBAL DESIGN TOKENS
        --------------------------------------------- */

        :root {
            --sf-bg: #0B1019;
            --sf-sidebar: #0D1522;
            --sf-surface: #111B2B;
            --sf-surface-raised: #162236;
            --sf-surface-hover: #1B2A40;

            --sf-border: rgba(148, 163, 184, 0.15);
            --sf-border-strong: rgba(148, 163, 184, 0.25);

            --sf-primary: #648FFF;
            --sf-primary-hover: #7AA0FF;
            --sf-primary-soft: rgba(100, 143, 255, 0.13);

            --sf-text: #F1F5F9;
            --sf-text-secondary: #C0CCDC;
            --sf-muted: #8D9BB0;

            --sf-success: #34D399;
            --sf-warning: #FBBF24;
            --sf-danger: #F87171;

            --sf-radius-sm: 8px;
            --sf-radius-md: 12px;
            --sf-radius-lg: 16px;

            --sf-shadow: 0 8px 24px rgba(0, 0, 0, 0.18);
        }


        /* ---------------------------------------------
           GLOBAL PAGE
        --------------------------------------------- */

        html,
        body,
        [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        .stApp {
            background: var(--sf-bg);
            color: var(--sf-text);
        }

        .block-container {
            max-width: 1060px;
            padding-top: 3rem;
            padding-bottom: 4rem;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }

        [data-testid="stHeader"] {
            background: transparent;
        }

        [data-testid="stMainBlockContainer"] {
            padding-left: 2rem;
            padding-right: 2rem;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }

        /* Remove the unwanted rectangular outline around
           the main Streamlit content area. */

        main,
        [data-testid="stMain"],
        [data-testid="stMainBlockContainer"],
        .main,
        .block-container {
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }

        main:focus,
        main:focus-visible,
        [data-testid="stMain"]:focus,
        [data-testid="stMain"]:focus-visible,
        [data-testid="stMainBlockContainer"]:focus,
        [data-testid="stMainBlockContainer"]:focus-visible {
            outline: none !important;
            box-shadow: none !important;
        }

        ::selection {
            background: rgba(100, 143, 255, 0.35);
            color: white;
        }


        /* ---------------------------------------------
           TYPOGRAPHY
        --------------------------------------------- */

        .page-title {
            font-size: 1.8rem;
            font-weight: 700;
            color: var(--sf-text);
            letter-spacing: -0.045em;
            line-height: 1.25;
            margin: 0 0 0.45rem 0;
        }

        .page-subtitle {
            font-size: 0.94rem;
            font-weight: 400;
            color: var(--sf-muted);
            line-height: 1.65;
            margin: 0 0 1.5rem 0;
            max-width: 760px;
        }

        .section-label {
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: var(--sf-muted);
            margin: 2rem 0 0.9rem 0;
        }

        h1, h2, h3, h4, h5 {
            color: var(--sf-text);
            letter-spacing: -0.025em;
        }

        h2 {
            font-weight: 650;
        }

        p, li {
            line-height: 1.65;
        }

        [data-testid="stCaptionContainer"] p,
        .stCaption {
            color: var(--sf-muted) !important;
            font-size: 0.82rem;
        }


        /* ---------------------------------------------
           SIDEBAR
        --------------------------------------------- */

        section[data-testid="stSidebar"] {
            background: var(--sf-sidebar);
            border-right: 1px solid var(--sf-border);
        }

        section[data-testid="stSidebar"] > div {
            padding-top: 1.5rem;
        }

        .sidebar-brand {
            font-size: 1.12rem;
            font-weight: 700;
            color: var(--sf-text);
            letter-spacing: -0.035em;
            padding: 0.35rem 0.3rem;
            margin-bottom: 1.8rem;
        }

        .sidebar-section-label {
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.1em;
            color: #74849B;
            margin: 1.45rem 0 0.55rem 0.3rem;
        }

        section[data-testid="stSidebar"] .stButton {
            margin-bottom: 0.18rem;
        }

        section[data-testid="stSidebar"] .stButton > button {
            display: flex;
            justify-content: flex-start !important;
            text-align: left !important;
            width: 100%;
            min-height: 40px;
            padding: 0.55rem 0.75rem;
            background: transparent !important;
            border: 1px solid transparent !important;
            border-radius: var(--sf-radius-sm) !important;
            color: var(--sf-text-secondary) !important;
            font-size: 0.85rem !important;
            font-weight: 500;
            transition: all 0.16s ease;
        }

        section[data-testid="stSidebar"] .stButton > button:hover {
            background: var(--sf-surface-hover) !important;
            color: var(--sf-text) !important;
        }

        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: var(--sf-primary-soft) !important;
            border: 1px solid rgba(100, 143, 255, 0.18) !important;
            border-left: 3px solid var(--sf-primary) !important;
            color: #FFFFFF !important;
            font-weight: 600;
        }

        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            overflow-wrap: anywhere;
        }


        /* ---------------------------------------------
           BUTTONS
        --------------------------------------------- */

        .stButton > button,
        .stDownloadButton > button {
            min-height: 40px;
            border-radius: 10px;
            font-size: 0.85rem;
            font-weight: 600;
            transition:
                background 0.16s ease,
                border-color 0.16s ease,
                transform 0.16s ease;
        }

        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {
            background: var(--sf-primary) !important;
            border: 1px solid var(--sf-primary) !important;
            color: #FFFFFF !important;
        }

        .stButton > button[kind="primary"]:hover {
            background: var(--sf-primary-hover) !important;
            border-color: var(--sf-primary-hover) !important;
        }

        .stButton > button[kind="secondary"],
        .stDownloadButton > button[kind="secondary"] {
            background: var(--sf-surface) !important;
            border: 1px solid var(--sf-border-strong) !important;
            color: var(--sf-text) !important;
        }

        .stButton > button[kind="secondary"]:hover {
            background: var(--sf-surface-hover) !important;
            border-color: rgba(100, 143, 255, 0.45) !important;
        }

        .stButton > button:active {
            transform: scale(0.985);
        }

        .stButton > button:focus-visible,
        input:focus-visible,
        textarea:focus-visible {
            outline: 2px solid var(--sf-primary) !important;
            outline-offset: 2px;
        }


        /* ---------------------------------------------
           INPUTS AND SELECTS
        --------------------------------------------- */

        input,
        textarea,
        [data-baseweb="select"] > div {
            border-radius: var(--sf-radius-sm) !important;
        }

        [data-baseweb="input"] > div,
        [data-baseweb="textarea"] > div,
        [data-baseweb="select"] > div {
            background: var(--sf-surface) !important;
            border-color: var(--sf-border-strong) !important;
        }

        [data-baseweb="input"] > div:focus-within,
        [data-baseweb="textarea"] > div:focus-within,
        [data-baseweb="select"] > div:focus-within {
            border-color: var(--sf-primary) !important;
            box-shadow: 0 0 0 1px var(--sf-primary) !important;
        }

        input::placeholder,
        textarea::placeholder {
            color: #718198 !important;
            opacity: 1 !important;
        }

        label {
            color: var(--sf-text-secondary) !important;
            font-size: 0.84rem !important;
            font-weight: 500 !important;
        }


        /* ---------------------------------------------
           DOCUMENT UPLOADER
        --------------------------------------------- */

        [data-testid="stFileUploader"] section {
            background: var(--sf-surface);
            border: 1px dashed rgba(100, 143, 255, 0.4);
            border-radius: var(--sf-radius-lg);
            padding: 1.3rem 1rem;
            transition: all 0.18s ease;
        }

        [data-testid="stFileUploader"] section:hover {
            background: var(--sf-surface-raised);
            border-color: var(--sf-primary);
        }

        [data-testid="stFileUploader"] button {
            border-radius: var(--sf-radius-sm);
        }


        /* ---------------------------------------------
           HOME TOOL CARDS
        --------------------------------------------- */

        div[class*="st-key-tool_card_"] {
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-lg);
            padding: 1.15rem 1.15rem 1rem;
            gap: 0.55rem;
            min-height: 205px;
            transition:
                transform 0.18s ease,
                border-color 0.18s ease,
                box-shadow 0.18s ease;
        }

        div[class*="st-key-tool_card_"]:hover {
            transform: translateY(-3px);
            border-color: rgba(100, 143, 255, 0.42);
            box-shadow: var(--sf-shadow);
        }

        div[class*="st-key-tool_card_"] [data-testid="stMarkdownContainer"] p {
            margin-bottom: 0;
        }

        .tool-card-desc {
            color: var(--sf-muted);
            font-size: 0.82rem;
            line-height: 1.6;
            margin: 0.35rem 0 0.7rem;
            min-height: 4.5rem;
            overflow-wrap: anywhere;
        }


        /* ---------------------------------------------
           GENERAL CARDS
        --------------------------------------------- */

        .sf-card {
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-md);
            padding: 1.2rem 1.3rem;
            margin-bottom: 0.9rem;
            transition: border-color 0.18s ease;
        }

        .sf-card:hover {
            border-color: var(--sf-border-strong);
        }

        .sf-card-title {
            color: var(--sf-text);
            font-size: 0.94rem;
            font-weight: 650;
            line-height: 1.5;
            margin-bottom: 0.35rem;
        }

        .sf-card-body {
            color: var(--sf-text-secondary);
            font-size: 0.88rem;
            line-height: 1.7;
            overflow-wrap: anywhere;
        }

        .sf-card-warn {
            border-left: 3px solid var(--sf-warning);
        }

        .sf-card-err {
            border-left: 3px solid var(--sf-danger);
        }

        .sf-card-ok {
            border-left: 3px solid var(--sf-success);
        }

        .sf-quote {
            color: var(--sf-muted);
            font-size: 0.84rem;
            font-style: italic;
            line-height: 1.6;
            border-left: 2px solid var(--sf-primary);
            padding-left: 0.75rem;
            margin-top: 0.7rem;
        }

        .sf-badge {
            display: inline-block;
            background: var(--sf-primary-soft);
            border: 1px solid rgba(100, 143, 255, 0.22);
            color: #AFC6FF;
            font-size: 0.7rem;
            font-weight: 600;
            padding: 3px 9px;
            border-radius: 999px;
            margin-left: 7px;
            vertical-align: middle;
        }

        .sf-doc-pill {
            display: inline-block;
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            color: var(--sf-text-secondary);
            font-size: 0.76rem;
            padding: 6px 11px;
            border-radius: 8px;
            margin-bottom: 0.9rem;
        }


        /* ---------------------------------------------
           CHAT
        --------------------------------------------- */

        div[data-testid="stChatMessage"] {
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-md);
            padding: 0.85rem 1rem;
            margin-bottom: 0.75rem;
        }

        [data-testid="stChatInput"] textarea {
            background: var(--sf-surface) !important;
        }


        /* ---------------------------------------------
           EXPANDERS
        --------------------------------------------- */

        [data-testid="stExpander"] {
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-md);
            overflow: hidden;
        }

        [data-testid="stExpander"] summary {
            font-weight: 600;
            color: var(--sf-text);
        }


        /* ---------------------------------------------
           ALERTS
        --------------------------------------------- */

        [data-testid="stAlert"] {
            border-radius: var(--sf-radius-md);
            border: 1px solid var(--sf-border);
        }


        /* ---------------------------------------------
           PROGRESS AND METRICS
        --------------------------------------------- */

        [data-testid="stMetric"] {
            background: var(--sf-surface);
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-md);
            padding: 1rem 1.1rem;
        }

        [data-testid="stMetricLabel"] {
            color: var(--sf-muted);
        }

        [data-testid="stMetricValue"] {
            color: var(--sf-text);
            font-weight: 700;
        }

        [data-testid="stProgressBar"] > div {
            background: var(--sf-surface-raised);
            border-radius: 999px;
        }

        [data-testid="stProgressBar"] > div > div {
            background: var(--sf-primary);
            border-radius: 999px;
        }


        /* ---------------------------------------------
           TABLES AND DIVIDERS
        --------------------------------------------- */

        [data-testid="stDataFrame"] {
            border: 1px solid var(--sf-border);
            border-radius: var(--sf-radius-md);
            overflow: hidden;
        }

        hr {
            border-color: var(--sf-border) !important;
        }


        /* ---------------------------------------------
           STAGE 4 PAGE POLISH
        --------------------------------------------- */

        .sf-home-hero {
            max-width: 780px;
            padding: 1.1rem 0 1.8rem;
        }

        .sf-home-eyebrow {
            color: var(--sf-primary);
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.13em;
            margin-bottom: 0.85rem;
        }

        .sf-home-heading {
            color: var(--sf-text);
            font-size: clamp(2rem, 4vw, 3.05rem);
            font-weight: 750;
            letter-spacing: -0.055em;
            line-height: 1.12;
            margin-bottom: 0.9rem;
        }

        .sf-home-heading span {
            color: var(--sf-primary);
        }

        .sf-home-description {
            color: var(--sf-muted);
            font-size: 0.94rem;
            line-height: 1.75;
            max-width: 660px;
        }

        .sf-status-ready {
            display: inline-block;
            color: var(--sf-success);
            background: rgba(52, 211, 153, 0.09);
            border: 1px solid rgba(52, 211, 153, 0.2);
            border-radius: 999px;
            padding: 5px 10px;
            font-size: 0.72rem;
            font-weight: 650;
        }

        div[class*="st-key-tool_card_"] {
            min-height: 190px;
        }

        div[class*="st-key-tool_card_"] .stButton {
            margin-top: auto;
        }

        /* Consistent content surfaces across study pages. */
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--sf-border) !important;
            border-radius: var(--sf-radius-lg) !important;
        }

        [data-testid="stRadio"] > label,
        [data-testid="stSelectbox"] > label,
        [data-testid="stSlider"] > label {
            color: var(--sf-text-secondary) !important;
            font-weight: 600 !important;
        }

        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {
            line-height: 1.75;
        }

        [data-testid="stAudio"] {
            width: 100%;
            border-radius: var(--sf-radius-md);
        }

        .sf-summary-overview {
            padding: 1.45rem 1.55rem;
            border-color: rgba(100, 143, 255, 0.24);
            background:
                linear-gradient(135deg, rgba(100, 143, 255, 0.075), transparent 68%),
                var(--sf-surface);
        }

        .sf-summary-overview .sf-card-title {
            font-size: 1.15rem;
            letter-spacing: -0.025em;
            margin-bottom: 0.65rem;
        }

        .sf-quote {
            overflow-wrap: anywhere;
        }

        [data-testid="stMetric"] label {
            font-size: 0.76rem;
        }

        [data-testid="stMetricValue"] {
            letter-spacing: -0.035em;
        }

        /* More breathing room between sections without adding visual noise. */
        [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"] {
            min-width: 0;
        }

        /* ---------------------------------------------
           RESPONSIVE LAYOUT
        --------------------------------------------- */

        @media (max-width: 900px) {
            .block-container {
                max-width: 100%;
            }

            .page-title {
                font-size: 1.6rem;
            }
        }

        @media (max-width: 640px) {
            .block-container {
                padding: 2.5rem 1rem 2.5rem !important;
            }

            [data-testid="stMainBlockContainer"] {
                padding-left: 1rem;
                padding-right: 1rem;
            }

            .page-title {
                font-size: 1.4rem;
            }

            .page-subtitle {
                font-size: 0.88rem;
            }

            .tool-card-desc {
                min-height: 0;
            }

            .stButton > button,
            .stDownloadButton > button {
                min-height: 44px;
            }

            .sf-card {
                padding: 1rem;
            }

            .sf-summary-overview {
                padding: 1.1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# DOCUMENT MANAGEMENT
# ---------------------------------------------------------

def clear_document():
    """Clear the active document through centralized state management."""
    clear_document_state()


def load_sample_notes():
    """Load the built-in Machine Learning sample document."""
    sample_text = "\n\n".join(
        f"[Page {page['page']}]\n{page['text']}"
        for page in SAMPLE_PAGES
    )

    store_document(
        file_name="Sample_ML_Notes.txt",
        file_bytes=sample_text.encode("utf-8"),
        pages=SAMPLE_PAGES,
    )


def handle_upload(uploaded_file):
    """Extract and store uploaded documents using content identity."""
    if uploaded_file is None:
        return

    try:
        file_bytes = uploaded_file.getvalue()

        if not file_bytes:
            st.error("The selected file is empty.")
            return

        file_hash = compute_doc_hash(file_bytes)

        if st.session_state.get("file_id") == file_hash:
            return

        with st.status(
            f"Extracting text from **{uploaded_file.name}**...",
            expanded=False,
        ) as status:
            pages = extract_text_from_file(
                uploaded_file.name,
                file_bytes,
            )

            store_document(
                uploaded_file.name,
                file_bytes,
                pages,
            )

            status.update(
                label="Document ready",
                state="complete",
            )

        st.rerun()

    except ValueError as err:
        st.error(str(err))

    except Exception as err:
        st.error(f"Could not read file: {err}")


# ---------------------------------------------------------
# NAVIGATION
# ---------------------------------------------------------

def render_sidebar(doc_loaded: bool):
    """Render grouped navigation and active document information."""
    with st.sidebar:
        st.markdown(
            '<div class="sidebar-brand">StudyForge AI</div>',
            unsafe_allow_html=True,
        )

        for group_name, items in NAV_GROUPS.items():
            st.markdown(
                f'<div class="sidebar-section-label">{group_name}</div>',
                unsafe_allow_html=True,
            )

            for page in items:
                btn_type = (
                    "primary"
                    if st.session_state["active_view"] == page["name"]
                    else "secondary"
                )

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

            st.markdown(
                '<div class="sidebar-section-label">ACTIVE DOCUMENT</div>',
                unsafe_allow_html=True,
            )

            file_name = html.escape(
                st.session_state["file_name"]
            )

            st.markdown(f"**{file_name}**")

            st.caption(
                f"{len(st.session_state['pages'])} page(s) · "
                f"{st.session_state['word_count']:,} words"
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


# ---------------------------------------------------------
# SHARED PAGE COMPONENTS
# ---------------------------------------------------------

def render_page_header(
    title: str,
    subtitle: str,
    doc_loaded: bool = False,
):
    """Render a consistent page header."""
    st.markdown(
        f'<div class="page-title">{html.escape(title)}</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        f'<div class="page-subtitle">{html.escape(subtitle)}</div>',
        unsafe_allow_html=True,
    )

    if doc_loaded:
        file_name = html.escape(
            st.session_state.get("file_name", "Untitled document")
        )

        page_count = len(
            st.session_state.get("pages", [])
        )

        st.markdown(
            f'<div class="sf-doc-pill">'
            f'Active document: {file_name} · {page_count} page(s)'
            f'</div>',
            unsafe_allow_html=True,
        )


def render_empty_state(feature_name: str):
    """Render an empty state when no document is active."""
    render_page_header(
        feature_name,
        "No study document is currently loaded.",
    )

    st.info(
        f"Upload a PDF, DOCX, or TXT file on **Home** "
        f"to use **{feature_name}**."
    )

    if st.button(
        "Go to Home to Upload",
        icon=":material/upload_file:",
        type="primary",
    ):
        st.session_state["active_view"] = "Home"
        st.rerun()
