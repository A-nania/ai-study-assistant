
"""StudyLab design system, navigation, and shared UI components."""

import html

import streamlit as st

from config import settings
from core.errors import safe_user_message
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
    "AI AGENT": [
        {
            "name": "Agent Mode",
            "icon": ":material/auto_awesome:",
            "desc": "Ask questions; the agent searches the document and can build a quiz.",
            "key": "nav_agent_mode",
        },
    ],
}


ALL_TOOLS = [
    page
    for group in NAV_GROUPS.values()
    for page in group
    if page["name"] not in {"Home", "Agent Mode"}
]


# ---------------------------------------------------------
# DESIGN SYSTEM
# ---------------------------------------------------------

def inject_css():
    """Inject StudyLab's Apple-inspired glass visual system."""

    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@400;500;600;700;800&display=swap');

        :root {
            color-scheme: dark;
            --sf-bg: #0B0F17;
            --sf-sidebar: #0E1420;
            --sf-glass: #111827;
            --sf-glass-strong: rgba(25, 34, 58, .78);
            --sf-glass-hover: rgba(38, 49, 79, .72);
            --sf-border: rgba(148, 163, 184, .16);
            --sf-border-bright: rgba(148, 163, 184, .25);
            --sf-blue: #578BFA;
            --sf-violet: #A78BFA;
            --sf-cyan: #67E8F9;
            --sf-primary: #578BFA;
            --sf-primary-soft: rgba(87, 139, 250, .14);
            --sf-text: #F1F5F9;
            --sf-secondary: #CBD5E1;
            --sf-muted: #94A3B8;
            --sf-success: #6EE7B7;
            --sf-warning: #FCD68A;
            --sf-danger: #FDA4AF;
            --sf-radius-sm: 12px;
            --sf-radius-md: 18px;
            --sf-radius-lg: 24px;
            --sf-shadow: 0 24px 70px rgba(0, 0, 0, .28);
            --sf-glow: 0 0 38px rgba(124, 156, 255, .10);
        }

        html, body, [class*="css"] {
            font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: var(--sf-text);
        }
        h1, h2, h3, h4, h5, .page-title, .sf-home-heading {
            font-family: 'Manrope', -apple-system, BlinkMacSystemFont, sans-serif;
            letter-spacing: -.045em;
        }
        .stApp {
            color: var(--sf-text);
            background:
                radial-gradient(ellipse at 12% 0%, rgba(89, 113, 255, .17), transparent 34%),
                radial-gradient(ellipse at 88% 8%, rgba(139, 92, 246, .13), transparent 30%),
                radial-gradient(ellipse at 58% 100%, rgba(34, 211, 238, .07), transparent 34%),
                var(--sf-bg);
            background-attachment: fixed;
        }
        .block-container {
            max-width: 1180px;
            padding: 2.6rem 2.2rem 4.5rem;
            border: 0 !important;
            outline: 0 !important;
            box-shadow: none !important;
        }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stMain"], [data-testid="stMainBlockContainer"], main, .main,
        .block-container {
            border: 0 !important;
            outline: 0 !important;
            box-shadow: none !important;
        }
        [data-testid="stMainBlockContainer"] { padding-left: 2rem; padding-right: 2rem; }
        ::selection { background: rgba(124, 156, 255, .35); color: white; }

        .page-title {
            color: var(--sf-text);
            font-size: clamp(1.85rem, 3vw, 2.35rem);
            font-weight: 800;
            line-height: 1.2;
            margin: 0 0 .55rem;
        }
        .page-subtitle {
            color: var(--sf-muted);
            font-size: .96rem;
            line-height: 1.75;
            max-width: 760px;
            margin: 0 0 1.35rem;
        }
        .section-label, .sidebar-section-label {
            color: #9AA8CB;
            font-size: .68rem;
            font-weight: 700;
            letter-spacing: .15em;
            text-transform: uppercase;
        }
        h1, h2, h3, h4, h5 { color: var(--sf-text); }
        h2 { font-weight: 750; }
        p, li { line-height: 1.72; }
        [data-testid="stCaptionContainer"] p, .stCaption {
            color: var(--sf-muted) !important;
            font-size: .82rem;
        }

        /* Frosted navigation rail */
        section[data-testid="stSidebar"] {
            background: var(--sf-sidebar);
            border-right: 1px solid rgba(148, 163, 184, .14);
            backdrop-filter: blur(28px) saturate(145%);
            -webkit-backdrop-filter: blur(28px) saturate(145%);
        }
        section[data-testid="stSidebar"] > div { padding-top: 1.5rem; }
        .sidebar-brand {
            display: flex;
            align-items: center;
            gap: .65rem;
            color: var(--sf-text);
            font-family: 'Manrope', sans-serif;
            font-size: 1.14rem;
            font-weight: 800;
            letter-spacing: -.045em;
            padding: .5rem .3rem;
            margin-bottom: 1.7rem;
        }
        .sidebar-section-label { margin: 1.45rem 0 .6rem .35rem; color: #7785A6; }
        section[data-testid="stSidebar"] .stButton { margin-bottom: .22rem; }
        section[data-testid="stSidebar"] .stButton > button {
            display: flex;
            justify-content: flex-start !important;
            text-align: left !important;
            width: 100%;
            min-height: 43px;
            padding: .62rem .8rem;
            background: transparent !important;
            border: 1px solid transparent !important;
            border-radius: 13px !important;
            color: var(--sf-secondary) !important;
            font-size: .86rem !important;
            font-weight: 550;
            transition: background .22s ease, border-color .22s ease, transform .22s ease;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: rgba(255,255,255,.055) !important;
            border-color: var(--sf-border) !important;
            color: white !important;
            transform: translateX(2px);
        }
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: linear-gradient(110deg, rgba(104,133,255,.22), rgba(157,115,255,.13)) !important;
            border: 1px solid rgba(142,167,255,.22) !important;
            box-shadow: inset 0 1px 0 rgba(255,255,255,.07), 0 6px 24px rgba(88,105,255,.08);
            color: #FFFFFF !important;
            font-weight: 700;
        }
        section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { overflow-wrap: anywhere; }

        /* Buttons: luminous, but restrained */
        .stButton > button, .stDownloadButton > button {
            min-height: 42px;
            border-radius: 13px;
            font-size: .86rem;
            font-weight: 650;
            transition: transform .2s cubic-bezier(.2,.8,.2,1), box-shadow .2s ease,
                        background .2s ease, border-color .2s ease;
        }
        .stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
            color: #0A1020 !important;
            background: linear-gradient(115deg, #A9BCFF 0%, #9B9BFF 52%, #8DE6F2 100%) !important;
            border: 1px solid rgba(255,255,255,.34) !important;
            box-shadow: 0 7px 24px rgba(113,133,255,.2), inset 0 1px 0 rgba(255,255,255,.6);
        }
        .stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
            transform: translateY(-2px);
            box-shadow: 0 11px 32px rgba(113,133,255,.3), inset 0 1px 0 rgba(255,255,255,.7);
            filter: saturate(1.12);
        }
        .stButton > button[kind="secondary"], .stDownloadButton > button[kind="secondary"] {
            background: rgba(255,255,255,.045) !important;
            border: 1px solid var(--sf-border-bright) !important;
            color: var(--sf-text) !important;
        }
        .stButton > button[kind="secondary"]:hover, .stDownloadButton > button[kind="secondary"]:hover {
            background: rgba(137,158,255,.12) !important;
            border-color: rgba(157,181,255,.42) !important;
            transform: translateY(-1px);
        }
        .stButton > button:active { transform: scale(.985); }
        .stButton > button:focus-visible, input:focus-visible, textarea:focus-visible {
            outline: 2px solid var(--sf-cyan) !important;
            outline-offset: 3px;
        }

        /* Inputs */
        input, textarea, [data-baseweb="select"] > div { border-radius: 13px !important; }
        [data-baseweb="input"] > div, [data-baseweb="textarea"] > div,
        [data-baseweb="select"] > div {
            background: rgba(10,15,29,.72) !important;
            border-color: var(--sf-border-bright) !important;
        }
        [data-baseweb="input"] > div:focus-within,
        [data-baseweb="textarea"] > div:focus-within,
        [data-baseweb="select"] > div:focus-within {
            border-color: var(--sf-blue) !important;
            box-shadow: 0 0 0 1px rgba(124,156,255,.48), 0 0 24px rgba(124,156,255,.10) !important;
        }
        input::placeholder, textarea::placeholder { color: #74809F !important; opacity: 1 !important; }
        label { color: var(--sf-secondary) !important; font-size: .84rem !important; font-weight: 550 !important; }

        /* Frosted glass panels */
        [data-testid="stVerticalBlockBorderWrapper"] {
            background: #111827 !important;
            border: 1px solid var(--sf-border) !important;
            border-radius: 12px !important;
            box-shadow: 0 18px 55px rgba(0,0,0,.16), inset 0 1px 0 rgba(255,255,255,.045);
            backdrop-filter: blur(22px) saturate(140%);
            -webkit-backdrop-filter: blur(22px) saturate(140%);
        }
        .sf-card, div[class*="st-key-tool_card_"] {
            position: relative;
            background: #111827 !important;
            border: 1px solid var(--sf-border) !important;
            border-radius: 12px !important;
            box-shadow: 0 14px 38px rgba(0,0,0,.16), inset 0 1px 0 rgba(255,255,255,.05);
            backdrop-filter: blur(20px) saturate(145%);
            -webkit-backdrop-filter: blur(20px) saturate(145%);
        }
        .sf-card {
            padding: 1.25rem 1.35rem;
            margin-bottom: .95rem;
            transition: border-color .24s ease, transform .24s ease, box-shadow .24s ease;
        }
        .sf-card:hover {
            border-color: var(--sf-border-bright) !important;
            box-shadow: 0 18px 48px rgba(0,0,0,.22), var(--sf-glow);
        }
        .sf-card-title { color: var(--sf-text); font-size: .96rem; font-weight: 700; line-height: 1.5; margin-bottom: .4rem; }
        .sf-card-body { color: var(--sf-secondary); font-size: .89rem; line-height: 1.75; overflow-wrap: anywhere; }
        .sf-card-warn { border-left: 3px solid var(--sf-warning) !important; }
        .sf-card-err { border-left: 3px solid var(--sf-danger) !important; }
        .sf-card-ok { border-left: 3px solid var(--sf-success) !important; }
        .sf-quote { color: var(--sf-muted); font-size: .84rem; font-style: italic; line-height: 1.7; border-left: 2px solid var(--sf-violet); padding-left: .8rem; margin-top: .7rem; overflow-wrap: anywhere; }
        .sf-badge {
            display: inline-block; color: #D7DDFF;
            background: linear-gradient(110deg, rgba(124,156,255,.2), rgba(167,139,250,.16));
            border: 1px solid rgba(157,181,255,.22);
            font-size: .7rem; font-weight: 700; padding: 4px 10px; border-radius: 999px;
            margin-left: 7px; vertical-align: middle;
        }
        .sf-doc-pill {
            display: inline-block; color: #C8D3F5;
            background: rgba(124,156,255,.09); border: 1px solid rgba(157,181,255,.17);
            font-size: .76rem; padding: 7px 12px; border-radius: 999px; margin-bottom: 1rem;
        }

        /* Upload zone */
        [data-testid="stFileUploader"] section {
            background: linear-gradient(145deg, rgba(124,156,255,.09), rgba(103,232,249,.035)) !important;
            border: 1px dashed rgba(157,181,255,.42) !important;
            border-radius: 19px !important;
            padding: 1.45rem 1rem;
            transition: border-color .22s ease, background .22s ease, box-shadow .22s ease;
        }
        [data-testid="stFileUploader"] section:hover {
            background: rgba(124,156,255,.12) !important;
            border-color: rgba(103,232,249,.58) !important;
            box-shadow: 0 0 32px rgba(124,156,255,.08);
        }
        [data-testid="stFileUploader"] button { border-radius: 11px; }

        /* Home hero and tool collection */
        .sf-home-hero {
            position: relative;
            max-width: 850px;
            padding: 1.35rem 0 2.25rem;
            animation: sf-rise-in .7s cubic-bezier(.2,.75,.25,1) both;
        }
        .sf-home-eyebrow {
            display: inline-flex; align-items: center; gap: .5rem;
            color: var(--sf-cyan); font-size: .69rem; font-weight: 750;
            letter-spacing: .16em; margin-bottom: 1rem;
        }
        .sf-home-heading {
            color: var(--sf-text); font-size: clamp(2.35rem, 5vw, 4.15rem);
            font-weight: 800; letter-spacing: -.075em; line-height: 1.08;
            margin-bottom: 1.05rem;
        }
        .sf-home-heading span {
            color: transparent;
            background: linear-gradient(105deg, #A9BCFF 4%, #B7A5FF 49%, #7DE5F1 96%);
            background-clip: text; -webkit-background-clip: text;
            filter: drop-shadow(0 0 24px rgba(145,157,255,.16));
        }
        .sf-home-description { color: var(--sf-secondary); font-size: 1rem; line-height: 1.8; max-width: 660px; }
        .sf-status-ready {
            display: inline-flex; align-items: center; gap: .45rem;
            color: var(--sf-success); background: rgba(110,231,183,.08);
            border: 1px solid rgba(110,231,183,.2); border-radius: 999px;
            padding: 6px 11px; font-size: .72rem; font-weight: 700;
        }
        div[class*="st-key-tool_card_"] {
            min-height: 194px; padding: 1.2rem 1.2rem 1.05rem;
            gap: .55rem; overflow: hidden;
            transition: transform .28s cubic-bezier(.2,.8,.2,1), border-color .28s ease, box-shadow .28s ease;
        }
        div[class*="st-key-tool_card_"]::before {
            content: ""; position: absolute; inset: 0 auto auto 0; width: 100%; height: 1px;
            background: linear-gradient(90deg, transparent, rgba(180,196,255,.4), transparent);
            opacity: .65; pointer-events: none;
        }
        div[class*="st-key-tool_card_"]:hover {
            transform: translateY(-5px);
            border-color: rgba(157,181,255,.32) !important;
            box-shadow: 0 22px 50px rgba(0,0,0,.24), 0 0 32px rgba(124,156,255,.08);
        }
        div[class*="st-key-tool_card_"] [data-testid="stMarkdownContainer"] p { margin-bottom: 0; }
        div[class*="st-key-tool_card_"] .stButton { margin-top: auto; }
        .tool-card-desc { color: var(--sf-muted); font-size: .82rem; line-height: 1.65; margin: .35rem 0 .7rem; min-height: 4.5rem; overflow-wrap: anywhere; }
        .section-label { margin: 2rem 0 .8rem; }

        /* Chat, expanders, alerts */
        div[data-testid="stChatMessage"] {
            background: rgba(22,30,51,.65);
            border: 1px solid var(--sf-border);
            border-radius: 19px; padding: .95rem 1.1rem; margin-bottom: .8rem;
            backdrop-filter: blur(18px); -webkit-backdrop-filter: blur(18px);
        }
        [data-testid="stChatInput"] textarea { background: rgba(10,15,29,.8) !important; }
        [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] { line-height: 1.78; }
        [data-testid="stExpander"] {
            background: rgba(20,27,47,.55); border: 1px solid var(--sf-border);
            border-radius: 16px; overflow: hidden;
        }
        [data-testid="stExpander"] summary { font-weight: 650; color: var(--sf-text); }
        [data-testid="stAlert"] { border-radius: 15px; border: 1px solid var(--sf-border); background: rgba(20,27,47,.55); }

        /* Metrics and progress */
        [data-testid="stMetric"] {
            background: rgba(255,255,255,.035); border: 1px solid var(--sf-border);
            border-radius: 17px; padding: 1rem 1.1rem;
        }
        [data-testid="stMetricLabel"] { color: var(--sf-muted); }
        [data-testid="stMetricValue"] { color: var(--sf-text); font-weight: 800; letter-spacing: -.045em; }
        [data-testid="stMetric"] label { font-size: .76rem; }
        [data-testid="stProgressBar"] > div { background: rgba(255,255,255,.08); border-radius: 999px; }
        [data-testid="stProgressBar"] > div > div {
            background: linear-gradient(90deg, var(--sf-blue), var(--sf-violet), var(--sf-cyan));
            border-radius: 999px;
        }
        [data-testid="stDataFrame"] { border: 1px solid var(--sf-border); border-radius: 16px; overflow: hidden; }
        [data-testid="stAudio"] { width: 100%; border-radius: 14px; }
        [data-testid="stRadio"] > label, [data-testid="stSelectbox"] > label,
        [data-testid="stSlider"] > label { color: var(--sf-secondary) !important; font-weight: 650 !important; }
        hr { border-color: rgba(194,208,255,.1) !important; }

        .sf-summary-overview {
            padding: 1.5rem 1.6rem;
            border-color: rgba(157,181,255,.22) !important;
            background: linear-gradient(130deg, rgba(124,156,255,.10), rgba(167,139,250,.045) 48%, rgba(255,255,255,.025)) !important;
        }
        .sf-summary-overview .sf-card-title { font-size: 1.18rem; letter-spacing: -.03em; margin-bottom: .7rem; }

        /* Gentle entrance motion, with a full reduced-motion fallback */
        @keyframes sf-rise-in {
            from { opacity: 0; transform: translateY(12px); }
            to { opacity: 1; transform: translateY(0); }
        }
        @keyframes sf-ambient {
            0%, 100% { background-position: 0% 0%, 100% 0%, 50% 100%; }
            50% { background-position: 5% 4%, 95% 8%, 48% 96%; }
        }
        @media (prefers-reduced-motion: no-preference) {
            .stApp { background-size: 110% 110%, 110% 110%, 110% 110%, auto; animation: sf-ambient 22s ease-in-out infinite; }
        }
        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; scroll-behavior: auto !important; }
        }

        @media (max-width: 900px) {
            .block-container { max-width: 100%; }
            .page-title { font-size: 1.7rem; }
        }
        @media (max-width: 640px) {
            .block-container { padding: 2.25rem 1rem 2.7rem !important; }
            [data-testid="stMainBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
            .page-title { font-size: 1.45rem; }
            .page-subtitle { font-size: .88rem; }
            .sf-home-heading { font-size: clamp(2.25rem, 12vw, 3.1rem); }
            .tool-card-desc { min-height: 0; }
            .stButton > button, .stDownloadButton > button { min-height: 45px; }
            .sf-card { padding: 1rem; }
            .sf-summary-overview { padding: 1.1rem; }
        }
        
        /* Exact StudyLab workspace palette and compact navigation */
        :root {
            --sf-bg: #0B0F17;
            --sf-sidebar: #0E1420;
            --sf-glass: #111827;
            --sf-border: rgba(148, 163, 184, .16);
            --sf-border-bright: rgba(148, 163, 184, .25);
            --sf-blue: #578BFA;
            --sf-primary: #578BFA;
            --sf-text: #F1F5F9;
            --sf-secondary: #CBD5E1;
            --sf-muted: #94A3B8;
        }
        .stApp { background: #0B0F17 !important; }
        section[data-testid="stSidebar"] {
            background: #0E1420 !important;
            border-right: 1px solid rgba(148, 163, 184, .14) !important;
        }
        .sidebar-brand { gap: .7rem; font-size: 1.08rem; margin: .2rem 0 2rem; }
        .sidebar-brand-icon {
            display: inline-grid; place-items: center; width: 31px; height: 31px;
            border-radius: 10px; color: #DCE8FF; font-size: 1rem;
            background: linear-gradient(145deg, #578BFA, #7C6CF2);
            box-shadow: 0 5px 18px rgba(87,139,250,.25);
        }
        .brand-ai { color: #94A3B8; font-weight: 600; }
        .sidebar-section-label { margin: 1.25rem 0 .55rem .55rem; color: #718096; font-size: .65rem; letter-spacing: .13em; }
        section[data-testid="stSidebar"] .stButton { margin: 0 0 .18rem; }
        section[data-testid="stSidebar"] .stButton > button {
            min-height: 38px; padding: .45rem .7rem; border-radius: 9px !important;
            border: 1px solid transparent !important; background: transparent !important;
            box-shadow: none !important; color: #94A3B8 !important;
            font-size: .84rem !important; font-weight: 550 !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: rgba(148,163,184,.07) !important; color: #F1F5F9 !important;
            border-color: transparent !important; transform: none !important;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: rgba(87,139,250,.12) !important;
            border-left: 2px solid #578BFA !important; border-radius: 7px !important;
            color: #E7EEFF !important; box-shadow: none !important;
        }
        .sidebar-upload-wrap { margin-top: 1.1rem; }
        section[data-testid="stSidebar"] .stButton:has(button[kind="primary"][data-testid*="sidebar_upload"]) button {
            background: #1C2637 !important; border: 1px solid rgba(148,163,184,.15) !important;
        }
        .active-material-label { margin-top: 2rem; }
        .sidebar-material-card {
            padding: .85rem; border-radius: 11px; background: #111827;
            border: 1px solid rgba(148,163,184,.14); margin-top: .45rem;
        }
        .sidebar-material-icon { color: #578BFA; font-size: .9rem; margin-bottom: .4rem; }
        .sidebar-material-name { color: #E2E8F0; font-size: .78rem; font-weight: 650; overflow-wrap: anywhere; line-height: 1.45; }
        .sidebar-material-meta { color: #94A3B8; font-size: .69rem; margin-top: .35rem; }
        .sidebar-material-meta span { padding: 0 .18rem; color: #526078; }

        /* Home dashboard layout */
        .st-key-home_spotlight {
            max-width: 760px; margin: 0 auto 2.3rem; padding: 1.25rem !important;
            background: #111827 !important; border: 1px solid rgba(87,139,250,.45) !important;
            border-radius: 14px !important; box-shadow: 0 0 0 1px rgba(87,139,250,.05), 0 14px 42px rgba(0,0,0,.17);
        }
        .st-key-home_spotlight [data-testid="stFileUploader"] section {
            background: rgba(87,139,250,.045) !important; border: 1px dashed rgba(87,139,250,.35) !important;
            border-radius: 10px !important; padding: .8rem !important;
        }
        .st-key-home_spotlight [data-testid="stTextInput"] input {
            background: #0B0F17 !important; border-color: rgba(148,163,184,.2) !important;
        }
        .sf-status-strip {
            display: flex; align-items: center; justify-content: space-between; gap: 1rem;
            padding: .58rem .8rem; margin: -.35rem 0 2.3rem;
            border: 1px solid rgba(148,163,184,.13); border-radius: 10px;
            background: rgba(17,24,39,.72); color: #94A3B8; font-size: .74rem;
        }
        .sf-status-left, .sf-status-right { display: flex; align-items: center; gap: .6rem; flex-wrap: wrap; }
        .sf-live-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; background: #22C55E; box-shadow: 0 0 9px rgba(34,197,94,.45); }
        .sf-status-name { color: #CBD5E1; font-weight: 600; }
        .sf-status-pill { background: #1C2637; color: #CBD5E1; border: 1px solid rgba(148,163,184,.1); border-radius: 7px; padding: 4px 8px; white-space: nowrap; }
        .sf-home-center { text-align: center; max-width: 760px; margin: 0 auto 1.5rem; }
        .sf-home-center h1 { font-size: clamp(1.65rem, 3vw, 1.95rem); font-weight: 750; letter-spacing: -.055em; margin: 0 0 .55rem; color: #F1F5F9; }
        .sf-home-center p { color: #94A3B8; font-size: .88rem; margin: 0; }
        .sf-spotlight {
            max-width: 760px; margin: 0 auto 2.3rem; padding: 1.25rem;
            background: #111827; border: 1px solid rgba(87,139,250,.45);
            border-radius: 14px; box-shadow: 0 0 0 1px rgba(87,139,250,.05), 0 14px 42px rgba(0,0,0,.17);
        }
        .sf-spotlight-label {
            display: inline-flex; align-items: center; gap: .4rem; color: #AFC8FF;
            background: rgba(87,139,250,.12); border: 1px solid rgba(87,139,250,.2);
            border-radius: 7px; padding: .36rem .6rem; font-size: .7rem; font-weight: 650;
            margin-bottom: .9rem;
        }
        .sf-spotlight-file { color: #F1F5F9; font-size: .94rem; font-weight: 650; overflow-wrap: anywhere; }
        .sf-spotlight-meta { color: #94A3B8; font-size: .75rem; margin-top: .25rem; }
        .sf-spotlight .stFileUploader section {
            background: rgba(87,139,250,.045) !important; border: 1px dashed rgba(87,139,250,.35) !important;
            border-radius: 10px !important; padding: .8rem !important;
        }
        .sf-tool-heading { color: #94A3B8; font-size: .67rem; font-weight: 750; letter-spacing: .15em; margin: 1.7rem 0 .8rem; }
        .sf-tool-card {
            min-height: 148px; height: 100%; padding: 1rem;
            background: #111827; border: 1px solid rgba(148,163,184,.16);
            border-radius: 12px; transition: border-color .18s ease, background .18s ease, transform .18s ease;
        }
        .sf-tool-card:hover { border-color: rgba(87,139,250,.42); background: #141E2F; transform: translateY(-2px); }
        .sf-tool-icon {
            width: 30px; height: 30px; display: grid; place-items: center; border-radius: 9px;
            font-size: .88rem; margin-bottom: .8rem; font-weight: 700;
        }
        .sf-tool-title { color: #F1F5F9; font-size: .87rem; font-weight: 700; margin-bottom: .35rem; }
        .sf-tool-description { color: #94A3B8; font-size: .76rem; line-height: 1.55; overflow-wrap: anywhere; }
        div[class*="st-key-tool_card_"] { min-height: 0; padding: 0; background: transparent !important; border: 0 !important; box-shadow: none !important; backdrop-filter: none !important; }
        div[class*="st-key-tool_card_"] .stButton > button {
            width: 100%; min-height: 148px; height: 100%; padding: 1rem !important;
            display: flex; align-items: flex-start; justify-content: flex-start; text-align: left;
            white-space: pre-wrap; background: #111827 !important;
            border: 1px solid rgba(148,163,184,.16) !important; border-radius: 12px !important;
            color: #F1F5F9 !important; box-shadow: none !important;
        }
        div[class*="st-key-tool_card_"] .stButton > button:hover {
            background: #141E2F !important; border-color: rgba(87,139,250,.45) !important;
            transform: translateY(-2px); box-shadow: 0 8px 22px rgba(0,0,0,.14) !important;
        }
        div[class*="st-key-tool_card_"] .stButton > button:disabled { opacity: .55; }
        @media (max-width: 850px) {
            .sf-status-strip { align-items: flex-start; flex-direction: column; }
        }
        @media (max-width: 640px) {
            .sf-status-strip { margin-bottom: 1.6rem; }
            .sf-spotlight { padding: 1rem; }
            div[class*="st-key-tool_card_"] .stButton > button { min-height: 132px; }
        }

        
        /* -----------------------------------------------------
           StudyLab neutral charcoal + emerald design refresh
           ----------------------------------------------------- */
        :root {
            color-scheme: dark;
            --sf-bg: #131314;
            --sf-sidebar: #0D0D0E;
            --sf-glass: #1E1F20;
            --sf-glass-strong: #1E1F20;
            --sf-glass-hover: #282A2C;
            --sf-border: transparent;
            --sf-border-bright: transparent;
            --sf-blue: #10B981;
            --sf-violet: #10B981;
            --sf-cyan: #34D399;
            --sf-primary: #10B981;
            --sf-primary-soft: rgba(16, 185, 129, .12);
            --sf-text: #ECECEC;
            --sf-secondary: #9CA3AF;
            --sf-muted: #9CA3AF;
            --sf-success: #34D399;
            --sf-radius-sm: 12px;
            --sf-radius-md: 14px;
            --sf-radius-lg: 16px;
            --sf-shadow: none;
            --sf-glow: none;
        }

        html, body, [class*="css"] { color: #ECECEC; }
        .stApp {
            background: #131314 !important;
            background-image: none !important;
            color: #ECECEC !important;
        }
        .block-container {
            max-width: 780px !important;
            padding: 2.25rem 1.5rem 3.5rem !important;
            margin-left: auto !important;
            margin-right: auto !important;
        }
        [data-testid="stMainBlockContainer"] {
            max-width: 780px !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
        }
        [data-testid="stMain"], [data-testid="stMainBlockContainer"],
        main, .main, .block-container {
            border: 0 !important;
            outline: 0 !important;
            box-shadow: none !important;
        }
        [data-testid="stHeader"] { background: #131314 !important; }
        ::selection { background: rgba(16,185,129,.28); color: #ECECEC; }

        section[data-testid="stSidebar"] {
            background: #0D0D0E !important;
            border-right: 0 !important;
            box-shadow: none !important;
        }
        section[data-testid="stSidebar"] > div {
            padding-top: .75rem !important;
            padding-bottom: .5rem !important;
        }
        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            padding-top: .75rem !important;
        }
        .sidebar-brand {
            font-size: 1.02rem !important;
            padding: .15rem .3rem !important;
            margin: 0 0 .65rem !important;
            gap: .55rem !important;
        }
        .sidebar-brand-icon {
            background: #10B981 !important;
            color: #06251B !important;
            box-shadow: none !important;
            border-radius: 9px !important;
        }
        .brand-ai { color: #9CA3AF !important; }
        .sidebar-section-label {
            margin: .65rem 0 .22rem .45rem !important;
            color: #737980 !important;
            font-size: .62rem !important;
            letter-spacing: .12em !important;
        }
        section[data-testid="stSidebar"] .stButton {
            margin: 0 0 2px !important;
        }
        section[data-testid="stSidebar"] .stButton > button {
            min-height: 32px !important;
            height: 32px !important;
            padding: .3rem .6rem !important;
            margin: 0 !important;
            border: 0 !important;
            border-radius: 8px !important;
            background: transparent !important;
            color: #A1A1AA !important;
            box-shadow: none !important;
            transform: none !important;
            font-size: .81rem !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }
        section[data-testid="stSidebar"] .stButton > button > div,
        section[data-testid="stSidebar"] .stButton > button span {
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }
        section[data-testid="stSidebar"] .stButton > button:hover {
            background: #1E1F20 !important;
            color: #ECECEC !important;
            border: 0 !important;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: rgba(16,185,129,.13) !important;
            color: #34D399 !important;
            border: 0 !important;
            border-left: 2px solid #10B981 !important;
            box-shadow: none !important;
            font-weight: 650 !important;
        }
        .sidebar-upload-wrap { margin-top: .55rem !important; }
        section[data-testid="stSidebar"] .stButton:has(button[data-testid*="sidebar_upload"]) button,
        section[data-testid="stSidebar"] .stButton:has(button[kind="primary"]) button {
            white-space: nowrap !important;
        }
        .active-material-label { margin-top: .7rem !important; }
        .sidebar-material-card {
            background: #1E1F20 !important;
            border: 0 !important;
            border-radius: 12px !important;
            padding: .55rem .65rem !important;
            margin-top: .3rem !important;
            box-shadow: none !important;
        }
        .sidebar-material-icon { display: none !important; }
        .sidebar-material-name {
            color: #ECECEC !important;
            font-size: .76rem !important;
            line-height: 1.25 !important;
            font-weight: 600 !important;
            white-space: nowrap !important;
            overflow: hidden !important;
            text-overflow: ellipsis !important;
        }
        .sidebar-material-meta {
            color: #9CA3AF !important;
            font-size: .68rem !important;
            margin-top: .22rem !important;
            white-space: nowrap !important;
        }

        .page-title, h1, h2, h3, h4, h5,
        .sf-home-heading, .sf-home-center h1 { color: #ECECEC !important; }
        .page-subtitle, p, li, .sf-card-body, .sf-home-description,
        .sf-home-center p, .tool-card-desc { color: #9CA3AF; }

        .stButton > button, .stDownloadButton > button {
            min-height: 38px !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: background .16s ease, color .16s ease !important;
            box-shadow: none !important;
            transform: none !important;
        }
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {
            background: #10B981 !important;
            color: #06251B !important;
            border: 0 !important;
            box-shadow: none !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover {
            background: #34D399 !important;
            color: #06251B !important;
            box-shadow: none !important;
            filter: none !important;
            transform: none !important;
        }
        .stButton > button[kind="secondary"],
        .stDownloadButton > button[kind="secondary"] {
            background: #1E1F20 !important;
            color: #ECECEC !important;
            border: 0 !important;
            box-shadow: none !important;
        }
        .stButton > button[kind="secondary"]:hover,
        .stDownloadButton > button[kind="secondary"]:hover {
            background: #282A2C !important;
            border: 0 !important;
            transform: none !important;
        }
        .stButton > button:focus-visible, input:focus-visible, textarea:focus-visible {
            outline: 2px solid #10B981 !important;
            outline-offset: 2px !important;
        }

        [data-baseweb="input"] > div,
        [data-baseweb="textarea"] > div,
        [data-baseweb="select"] > div,
        [data-testid="stChatInput"] textarea {
            background: #1E1F20 !important;
            border: 0 !important;
            border-radius: 12px !important;
            box-shadow: none !important;
        }
        [data-baseweb="input"] > div:focus-within,
        [data-baseweb="textarea"] > div:focus-within,
        [data-baseweb="select"] > div:focus-within {
            border: 0 !important;
            box-shadow: 0 0 0 1px rgba(16,185,129,.45) !important;
        }
        input, textarea { color: #ECECEC !important; }
        input::placeholder, textarea::placeholder { color: #858B91 !important; }

        /* Remove rectangular outlines from Streamlit wrappers and status UI. */
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stStatusWidget"],
        [data-testid="stStatus"],
        [data-testid="stStatusWidget"] > div,
        [data-testid="stStatus"] > div {
            background: #1E1F20 !important;
            border: 0 !important;
            outline: 0 !important;
            border-radius: 14px !important;
            box-shadow: none !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] > div {
            border: 0 !important;
            box-shadow: none !important;
            border-radius: 14px !important;
        }
        .sf-card, .sf-status-strip, .sf-status-pill, .sf-doc-pill,
        .sf-spotlight, .st-key-home_spotlight,
        div[class*="st-key-tool_card_"] .stButton > button,
        [data-testid="stMetric"], [data-testid="stExpander"],
        [data-testid="stAlert"], div[data-testid="stChatMessage"] {
            border: 0 !important;
            outline: 0 !important;
            box-shadow: none !important;
            border-radius: 14px !important;
        }
        .sf-card, .sf-spotlight, .st-key-home_spotlight {
            background: #1E1F20 !important;
        }
        .sf-card { padding: 1.05rem 1.15rem !important; }
        .sf-status-strip {
            background: transparent !important;
            padding: .35rem 0 !important;
        }
        .sf-status-pill {
            background: #1E1F20 !important;
            color: #9CA3AF !important;
            padding: 4px 9px !important;
        }
        .sf-status-ready {
            background: rgba(16,185,129,.12) !important;
            color: #34D399 !important;
            border: 0 !important;
            box-shadow: none !important;
        }
        .sf-live-dot { background: #10B981 !important; box-shadow: none !important; }
        .sf-home-eyebrow, .sf-spotlight-label {
            color: #34D399 !important;
            background: rgba(16,185,129,.10) !important;
            border: 0 !important;
            box-shadow: none !important;
            border-radius: 8px !important;
        }
        .sf-spotlight, .st-key-home_spotlight {
            max-width: 760px !important;
            border: 0 !important;
            padding: 1.1rem !important;
        }
        .sf-spotlight-file, .sf-tool-title, .sf-card-title { color: #ECECEC !important; }
        .sf-spotlight-meta, .sf-tool-description { color: #9CA3AF !important; }
        .sf-tool-card,
        div[class*="st-key-tool_card_"] .stButton > button {
            background: #1E1F20 !important;
            border: 0 !important;
            border-radius: 14px !important;
            box-shadow: none !important;
        }
        .sf-tool-card:hover,
        div[class*="st-key-tool_card_"] .stButton > button:hover {
            background: #282A2C !important;
            border: 0 !important;
            box-shadow: none !important;
            transform: none !important;
        }
        .sf-badge {
            color: #34D399 !important;
            background: rgba(16,185,129,.12) !important;
            border: 0 !important;
        }
        .sf-quote { border-left-color: #10B981 !important; }
        .sf-card-warn, .sf-card-err, .sf-card-ok { border-left: 0 !important; }
        [data-testid="stFileUploader"] section {
            background: #1E1F20 !important;
            border: 0 !important;
            border-radius: 12px !important;
            box-shadow: none !important;
        }
        [data-testid="stFileUploader"] section:hover {
            background: #282A2C !important;
            border: 0 !important;
            box-shadow: none !important;
        }
        [data-testid="stExpander"] { background: #1E1F20 !important; }
        [data-testid="stAlert"] { background: #1E1F20 !important; }
        [data-testid="stMetric"] { background: #1E1F20 !important; }
        [data-testid="stProgressBar"] > div > div { background: #10B981 !important; }
        [data-testid="stDataFrame"] { border: 0 !important; }
        hr { border-color: rgba(156,163,175,.12) !important; }
        @media (max-width: 640px) {
            .block-container { padding: 1.25rem 1rem 2.5rem !important; }
            [data-testid="stMainBlockContainer"] { padding-left: 1rem !important; padding-right: 1rem !important; }
        }

        
:root{color-scheme:dark;--sf-ease:cubic-bezier(.22,1,.36,1);--sf-glass-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 8px 32px rgba(0,0,0,.3)}
html,body,[class*="css"]{color:#F4F4F5;font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",sans-serif}
.stApp,[data-testid="stAppViewContainer"]{position:relative;isolation:isolate;background:#0B0B10!important;color:#F4F4F5!important;background-image:none!important}
[data-testid="stAppViewContainer"]::before{content:"";position:fixed;inset:-18%;z-index:-1;pointer-events:none;background:radial-gradient(ellipse at 17% 17%,rgba(139,92,246,.19),transparent 31%),radial-gradient(ellipse at 82% 22%,rgba(45,212,191,.17),transparent 30%),radial-gradient(ellipse at 55% 84%,rgba(79,70,229,.18),transparent 34%);filter:blur(54px);animation:sf-aurora-drift 34s ease-in-out infinite alternate}
[data-testid="stAppViewContainer"]::after{content:"";position:fixed;inset:0;z-index:-1;pointer-events:none;background:linear-gradient(135deg,rgba(255,255,255,.018),transparent 42%,rgba(45,212,191,.018))}
@keyframes sf-aurora-drift{0%{transform:translate3d(-1.5%,-1%,0) scale(1)}50%{transform:translate3d(1.5%,1%,0) scale(1.06)}100%{transform:translate3d(-.5%,2%,0) scale(1.025)}}
@keyframes sf-glass-enter{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:translateY(0)}}
.block-container,[data-testid="stMainBlockContainer"]{max-width:740px!important;padding:2.4rem 1.5rem 4rem!important;margin:auto!important;background:transparent!important;border:0!important;box-shadow:none!important}
[data-testid="stMain"],main,.main,[data-testid="stHeader"]{background:transparent!important;border:0!important;box-shadow:none!important}
section[data-testid="stSidebar"]{background:rgba(16,16,22,.52)!important;backdrop-filter:blur(24px) saturate(160%)!important;-webkit-backdrop-filter:blur(24px) saturate(160%)!important;border:0!important;box-shadow:inset -1px 0 0 rgba(255,255,255,.06)!important}
section[data-testid="stSidebar"]>div,section[data-testid="stSidebar"] [data-testid="stSidebarContent"]{padding-top:.75rem!important;padding-bottom:.5rem!important}
.sidebar-brand{gap:.58rem!important;padding:.1rem .3rem!important;margin:0 0 .65rem!important;color:#F4F4F5!important;font-size:1.02rem!important}
.sidebar-brand-icon{background:linear-gradient(145deg,#8B5CF6,#2DD4BF)!important;color:white!important;box-shadow:0 0 22px rgba(139,92,246,.22)!important;border-radius:10px!important}.brand-ai{color:#A1A1AA!important}
.sidebar-section-label{color:rgba(161,161,170,.72)!important;font-size:.61rem!important;letter-spacing:.14em!important;margin:.62rem 0 .18rem .48rem!important}
section[data-testid="stSidebar"] .stButton{margin:0 0 2px!important}
section[data-testid="stSidebar"] .stButton>button{min-height:32px!important;height:32px!important;padding:.3rem .6rem!important;border:0!important;border-radius:10px!important;background:transparent!important;color:#A1A1AA!important;box-shadow:none!important;font-size:.81rem!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;transition:all .3s var(--sf-ease)!important}
section[data-testid="stSidebar"] .stButton>button span,section[data-testid="stSidebar"] .stButton>button div{white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important}
section[data-testid="stSidebar"] .stButton>button:hover{background:rgba(255,255,255,.055)!important;color:#F4F4F5!important;transform:translateX(2px)!important}
section[data-testid="stSidebar"] .stButton>button[kind="primary"]{background:rgba(255,255,255,.075)!important;color:#F4F4F5!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.08),0 4px 18px rgba(0,0,0,.14)!important;font-weight:650!important}
.sidebar-upload-wrap{margin-top:.42rem!important}.active-material-label{margin-top:.65rem!important}
.sidebar-material-card{padding:.52rem .62rem!important;margin-top:.28rem!important;border:0!important;border-radius:13px!important;background:rgba(255,255,255,.055)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)!important;backdrop-filter:blur(16px)!important}
.sidebar-material-icon{display:none!important}.sidebar-material-name{color:#F4F4F5!important;font-size:.72rem!important;line-height:1.25!important;font-weight:600!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important}.sidebar-material-meta{color:#A1A1AA!important;font-size:.66rem!important;margin:0!important;white-space:nowrap!important}
.sf-card,.sf-spotlight,.st-key-home_spotlight,.sf-status-pill,.sf-doc-pill,.sf-status-ready,[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stStatusWidget"],[data-testid="stStatus"],[data-testid="stMetric"],[data-testid="stExpander"],[data-testid="stAlert"],[data-testid="stChatMessage"]{border:0!important;outline:0!important;border-radius:16px!important;background:rgba(28,28,36,.48)!important;backdrop-filter:blur(18px) saturate(150%)!important;-webkit-backdrop-filter:blur(18px) saturate(150%)!important;box-shadow:var(--sf-glass-shadow)!important}
[data-testid="stVerticalBlockBorderWrapper"]>div,[data-testid="stStatusWidget"]>div,[data-testid="stStatus"]>div{border:0!important;outline:0!important;border-radius:16px!important;box-shadow:none!important}
.sf-card{padding:1.15rem 1.25rem!important;margin-bottom:.9rem!important}.sf-card-title,.sf-spotlight-file,.sf-tool-title,.page-title,h1,h2,h3,h4,h5,.sf-home-center h1{color:#F4F4F5!important}
.sf-card-body,.sf-spotlight-meta,.sf-tool-description,.page-subtitle,.sf-home-center p,.tool-card-desc{color:#A1A1AA!important}
.sf-status-strip{display:flex;align-items:center;justify-content:space-between;gap:.8rem;padding:.3rem 0!important;margin:-.3rem 0 2.1rem!important;background:transparent!important;border:0!important;box-shadow:none!important;color:#A1A1AA!important;font-size:.73rem}
.sf-status-left,.sf-status-right{display:flex;align-items:center;gap:.55rem;flex-wrap:wrap}
.sf-status-pill,.sf-doc-pill{display:inline-flex!important;align-items:center;padding:5px 10px!important;color:#C4C4CC!important;background:rgba(255,255,255,.055)!important;border:0!important;border-radius:999px!important;white-space:nowrap}
.sf-live-dot{width:7px;height:7px;display:inline-block;border-radius:50%;background:#2DD4BF!important;box-shadow:0 0 12px rgba(45,212,191,.65)!important}.sf-status-name{color:#D4D4D8!important}
.sf-home-center{max-width:740px!important;margin:.8rem auto 1.8rem!important;text-align:center!important;animation:sf-glass-enter .65s var(--sf-ease) both}
.sf-home-center h1{font-size:clamp(1.9rem,4vw,2.65rem)!important;font-weight:700!important;letter-spacing:-.06em!important;line-height:1.12!important;margin-bottom:.65rem!important}.sf-home-center p{font-size:.91rem!important;margin:0!important}
.st-key-home_spotlight{max-width:740px!important;margin:0 auto 1.8rem!important;padding:1.1rem 1.2rem!important;background:rgba(28,28,36,.48)!important;border:0!important;border-radius:18px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 12px 36px rgba(0,0,0,.28)!important;animation:sf-glass-enter .72s var(--sf-ease) both}
.sf-spotlight-label{display:inline-flex;align-items:center;color:#A5F3E8!important;background:rgba(45,212,191,.09)!important;border:0!important;border-radius:999px!important;padding:.34rem .68rem!important;margin-bottom:.75rem!important;font-size:.68rem!important;font-weight:650!important}
.sf-spotlight-file{font-size:.94rem;font-weight:650;overflow-wrap:anywhere}.sf-spotlight-meta{font-size:.75rem;margin-top:.2rem}
[data-testid="stFileUploader"] section{background:rgba(255,255,255,.035)!important;border:0!important;border-radius:14px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)!important;padding:.9rem!important;transition:all .32s var(--sf-ease)!important}
[data-testid="stFileUploader"] section:hover{background:rgba(45,212,191,.07)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.1),0 0 24px rgba(45,212,191,.07)!important}
.st-key-home_spotlight [data-testid="stTextInput"] [data-baseweb="input"]>div{min-height:48px!important;background:rgba(255,255,255,.055)!important;border:0!important;border-radius:999px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)!important}
.st-key-home_spotlight [data-testid="stTextInput"] input{background:transparent!important;border:0!important;padding-left:1rem!important;color:#F4F4F5!important}
.st-key-home_spotlight [data-testid="stTextInput"] [data-baseweb="input"]>div:focus-within{box-shadow:0 0 0 1px rgba(45,212,191,.3),0 0 26px rgba(139,92,246,.13)!important}
.sf-tool-heading{color:rgba(161,161,170,.8)!important;font-size:.66rem!important;font-weight:700!important;letter-spacing:.16em!important;margin:1.6rem 0 .8rem!important}
div[class*="st-key-tool_card_"]{min-height:0!important;padding:0!important;background:transparent!important;border:0!important;box-shadow:none!important;animation:sf-glass-enter .6s var(--sf-ease) both}
div[class*="st-key-tool_card_"] .stButton>button{min-height:138px!important;height:100%!important;width:100%!important;display:flex!important;align-items:flex-start!important;justify-content:flex-start!important;text-align:left!important;white-space:pre-wrap!important;padding:1rem 1.05rem!important;color:#F4F4F5!important;background:rgba(28,28,36,.48)!important;border:0!important;border-radius:16px!important;box-shadow:var(--sf-glass-shadow)!important;transition:all .32s var(--sf-ease)!important}
div[class*="st-key-tool_card_"] .stButton>button:hover{transform:translateY(-2px)!important;background:rgba(43,43,56,.62)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 12px 34px rgba(0,0,0,.32),0 0 22px rgba(139,92,246,.08)!important}
.stButton>button,.stDownloadButton>button{border:0!important;border-radius:12px!important;transition:all .32s var(--sf-ease)!important;box-shadow:none!important}
.stButton>button[kind="primary"],.stDownloadButton>button[kind="primary"]{color:#071B19!important;background:linear-gradient(110deg,#2DD4BF,#8B5CF6)!important;border:0!important;box-shadow:0 5px 22px rgba(45,212,191,.12)!important}
.stButton>button[kind="primary"]:hover,.stDownloadButton>button[kind="primary"]:hover{transform:translateY(-2px)!important;box-shadow:0 8px 28px rgba(45,212,191,.18),0 0 22px rgba(139,92,246,.13)!important}
.stButton>button[kind="secondary"],.stDownloadButton>button[kind="secondary"]{color:#E4E4E7!important;background:rgba(255,255,255,.055)!important;border:0!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)!important}
.stButton>button[kind="secondary"]:hover,.stDownloadButton>button[kind="secondary"]:hover{transform:translateY(-2px)!important;background:rgba(255,255,255,.09)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.1),0 0 20px rgba(45,212,191,.07)!important}
.stButton>button:active{transform:scale(.98)!important}
[data-baseweb="input"]>div,[data-baseweb="textarea"]>div,[data-baseweb="select"]>div,[data-testid="stChatInput"] textarea{background:rgba(28,28,36,.58)!important;border:0!important;border-radius:14px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.07)!important}
[data-baseweb="input"]>div:focus-within,[data-baseweb="textarea"]>div:focus-within,[data-baseweb="select"]>div:focus-within{box-shadow:0 0 0 1px rgba(45,212,191,.32),0 0 24px rgba(139,92,246,.12)!important}
input,textarea{color:#F4F4F5!important}input::placeholder,textarea::placeholder{color:#A1A1AA!important}
[data-testid="stStatusWidget"],[data-testid="stStatus"],[data-testid="stAlert"],[data-testid="stExpander"],[data-testid="stMetric"],[data-testid="stChatMessage"]{border:0!important;border-radius:16px!important;background:rgba(28,28,36,.48)!important;backdrop-filter:blur(18px) saturate(150%)!important;box-shadow:var(--sf-glass-shadow)!important}
[data-testid="stExpander"] details,[data-testid="stExpander"] summary{border:0!important;background:transparent!important}
[data-testid="stProgressBar"]>div{background:rgba(255,255,255,.09)!important}[data-testid="stProgressBar"]>div>div{background:linear-gradient(90deg,#2DD4BF,#8B5CF6)!important;border-radius:999px!important}
[data-testid="stDataFrame"]{border:0!important;border-radius:16px!important;overflow:hidden}.sf-badge{color:#C4B5FD!important;background:rgba(139,92,246,.14)!important;border:0!important}.sf-quote{border-left-color:#2DD4BF!important}.sf-card-warn,.sf-card-err,.sf-card-ok{border-left:0!important}
.page-title,.page-subtitle{animation:sf-glass-enter .55s var(--sf-ease) both}hr{border-color:rgba(255,255,255,.08)!important}
@media(max-width:640px){.block-container,[data-testid="stMainBlockContainer"]{padding:1.5rem 1rem 2.8rem!important}.sf-status-strip{flex-direction:column;align-items:flex-start;margin-bottom:1.4rem!important}div[class*="st-key-tool_card_"] .stButton>button{min-height:124px!important}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}[data-testid="stAppViewContainer"]::before{animation:none!important}}


/* Targeted polish: softer geometry, readable actions, compact tool rail */
[data-testid="stAppViewContainer"] {
    border-radius: 20px !important;
    overflow: clip !important;
}
[data-testid="stMain"], main, .main {
    border-radius: 20px !important;
    background: rgba(20, 20, 28, .16) !important;
}
.st-key-home_spotlight,
.sf-spotlight,
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stAlert"],
[data-testid="stStatusWidget"],
[data-testid="stStatus"] {
    border-radius: 22px !important;
}
[data-testid="stFileUploader"] section {
    border-radius: 18px !important;
}
.stButton > button,
.stDownloadButton > button,
section[data-testid="stSidebar"] .stButton > button {
    border-radius: 999px !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    border-radius: 999px !important;
}
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    text-shadow: 0 1px 1px rgba(0, 0, 0, .22) !important;
}
.stButton > button[kind="primary"] *,
.stDownloadButton > button[kind="primary"] *,
.stButton > button[kind="primary"] svg,
.stDownloadButton > button[kind="primary"] svg {
    color: #FFFFFF !important;
    fill: currentColor !important;
    stroke: currentColor !important;
}
.st-key-study_tool_summary .stButton > button,
.st-key-study_tool_mind_map .stButton > button,
.st-key-study_tool_teach_back .stButton > button,
.st-key-study_tool_notes_diff .stButton > button,
.st-key-study_tool_quiz .stButton > button {
    min-height: 38px !important;
    height: 38px !important;
    width: 100% !important;
    padding: .35rem .55rem !important;
    border-radius: 999px !important;
    white-space: nowrap !important;
    overflow: visible !important;
    text-overflow: clip !important;
    background: rgba(255,255,255,.065) !important;
    color: #E4E4E7 !important;
    box-shadow: inset 0 1px 0 rgba(255,255,255,.09) !important;
    font-size: .72rem !important;
    font-weight: 600 !important;
}
.st-key-study_tool_summary .stButton > button:hover,
.st-key-study_tool_mind_map .stButton > button:hover,
.st-key-study_tool_teach_back .stButton > button:hover,
.st-key-study_tool_notes_diff .stButton > button:hover,
.st-key-study_tool_quiz .stButton > button:hover {
    transform: translateY(-2px) !important;
    background: rgba(139,92,246,.17) !important;
    color: #FFFFFF !important;
}
.st-key-study_tool_summary .stButton > button:disabled,
.st-key-study_tool_mind_map .stButton > button:disabled,
.st-key-study_tool_teach_back .stButton > button:disabled,
.st-key-study_tool_notes_diff .stButton > button:disabled,
.st-key-study_tool_quiz .stButton > button:disabled {
    opacity: .48 !important;
}
.sf-tool-pill-row {
    max-width: 740px;
    margin: .2rem auto 0;
}
@media (max-width: 640px) {
    .st-key-study_tool_summary .stButton > button,
    .st-key-study_tool_mind_map .stButton > button,
    .st-key-study_tool_teach_back .stButton > button,
    .st-key-study_tool_notes_diff .stButton > button,
    .st-key-study_tool_quiz .stButton > button {
        padding-left: .2rem !important;
        padding-right: .2rem !important;
        font-size: .62rem !important;
    }
}


.sf-verified-badge{display:inline-flex;align-items:center;gap:.25rem;color:#A5F3E8;font-size:.7rem;font-style:normal;font-weight:700;letter-spacing:.01em;margin-bottom:.28rem;padding:.2rem .48rem;border-radius:999px;background:rgba(45,212,191,.1);}
/* Demo-critical contrast: all primary actions remain readable on gradients. */
.stButton > button[kind="primary"],
.stDownloadButton > button[kind="primary"] {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}
.stButton > button[kind="primary"] *,
.stDownloadButton > button[kind="primary"] *,
.stButton > button[kind="primary"] svg,
.stDownloadButton > button[kind="primary"] svg {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    fill: currentColor !important;
    stroke: currentColor !important;
}

/* Final polish: left-align the sidebar menu, ease the heading spacing,
   and highlight the active document's name. */
section[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button,
section[data-testid="stSidebar"] [class*="st-key-nav_"] .stButton > button > div {
    justify-content: flex-start !important;
    text-align: left !important;
}
.sf-home-center h1 { letter-spacing: -.03em !important; }
.sf-status-name.is-active { color: #5EEAD4 !important; font-weight: 650 !important; }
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

        max_bytes = settings.max_upload_size_mb * 1024 * 1024
        if len(file_bytes) > max_bytes:
            st.error(
                f"This file is larger than the {settings.max_upload_size_mb} MB "
                "upload limit. Choose a smaller document."
            )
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
        st.error(f"Could not read file: {safe_user_message(err)}")


# ---------------------------------------------------------
# NAVIGATION
# ---------------------------------------------------------

def render_sidebar(doc_loaded: bool):
    """Render compact grouped navigation and active material details."""
    with st.sidebar:
        st.markdown(
            '<div class="sidebar-brand"><span class="sidebar-brand-icon">✦</span>'
            '<span>StudyLab <span class="brand-ai">AI</span></span></div>',
            unsafe_allow_html=True,
        )

        for group_name, items in NAV_GROUPS.items():
            st.markdown(
                f'<div class="sidebar-section-label">{group_name}</div>',
                unsafe_allow_html=True,
            )
            for page in items:
                active = st.session_state.get("active_view") == page["name"]
                if st.button(
                    page["name"],
                    icon=page["icon"],
                    key=page.get("key", f"nav_{page['name']}"),
                    type="primary" if active else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["active_view"] = page["name"]
                    st.rerun()

        st.markdown('<div class="sidebar-upload-wrap"></div>', unsafe_allow_html=True)
        if doc_loaded and st.button(
            "Switch",
            icon=":material/add:",
            key="sidebar_upload_material",
            type="primary",
            use_container_width=True,
        ):
            clear_document()
            st.session_state["upload_widget_version"] = (
                int(st.session_state.get("upload_widget_version", 0)) + 1
            )
            st.session_state["active_view"] = "Home"
            st.rerun()

        if doc_loaded:
            file_name = html.escape(st.session_state.get("file_name", "Untitled material"))
            page_count = len(st.session_state.get("pages", []))
            st.markdown(
                '<div class="sidebar-section-label active-material-label">ACTIVE MATERIAL</div>'
                '<div class="sidebar-material-card">'
                '<div class="sidebar-material-icon">▤</div>'
                f'<div class="sidebar-material-name" title="{file_name}">{file_name}</div>'
                f'<div class="sidebar-material-meta">{page_count:,} pages</div>'
                '</div>',
                unsafe_allow_html=True,
            )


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
