import csv
import io
import streamlit as st
from streamlit_agraph import agraph, Node, Edge, Config
from core.extractor import extract_text_from_file, format_pages_for_llm
from core.ai_engine import (
    generate_summary,
    generate_concept_map,
    teach_back_chat,
    grade_feynman_explanation,
    generate_quiz,
    generate_flashcards,
    compare_notes_to_textbook,
    generate_audio_recap,
)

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

st.set_page_config(
    page_title="StudyForge AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Image 3 Minimal AI Chat-First CSS ---
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 880px; }
    section[data-testid="stSidebar"] {
        background-color: #0D101A;
        border-right: 1px solid #1C2033;
    }
    .brand-header {
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 1.15rem;
        font-weight: 700;
        color: #FFFFFF;
        margin-bottom: 1rem;
    }
    .top-bar {
        display: flex;
        justify-content: flex-end;
        margin-bottom: 1.5rem;
    }
    .model-pill {
        background: #171B2B;
        border: 1px solid #272D45;
        color: #E5E7EB;
        font-size: 0.8rem;
        font-weight: 500;
        padding: 5px 12px;
        border-radius: 999px;
    }
    .center-hero {
        text-align: center;
        margin-top: 2.5rem;
        margin-bottom: 1.5rem;
    }
    .center-hero h1 {
        font-size: 2.35rem;
        font-weight: 700;
        color: #FFFFFF;
        letter-spacing: -0.025em;
        margin: 0 0 0.45rem 0;
    }
    .center-hero p {
        color: #9CA3AF;
        font-size: 0.95rem;
        margin: 0;
    }
    /* Prompt Box Styling */
    div[data-testid="stForm"] {
        background-color: #1A1D2B;
        border: 1px solid #2B3147;
        border-radius: 16px;
        padding: 0.9rem 1rem 0.65rem 1rem;
        margin-bottom: 1.1rem;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
    }
    div[data-testid="stForm"] textarea,
    div[data-testid="stForm"] input {
        background-color: transparent !important;
        border: none !important;
        box-shadow: none !important;
        color: #F9FAFB !important;
        font-size: 0.98rem !important;
    }
    .kpi-card {
        background: #131622;
        border: 1px solid #22273B;
        border-radius: 14px;
        padding: 0.9rem 1.05rem;
        margin-top: 0.9rem;
    }
    .kpi-label { font-size: 0.76rem; color: #9CA3AF; margin-bottom: 3px; }
    .kpi-value { font-size: 1.35rem; font-weight: 700; color: #F8FAFC; }
    .kpi-pill {
        display: inline-block;
        font-size: 0.68rem;
        font-weight: 600;
        padding: 2px 7px;
        border-radius: 999px;
        background: rgba(59, 91, 255, 0.16);
        color: #93C5FD;
        margin-top: 4px;
    }
    .card {
        background-color: #151824;
        border: 1px solid #252A3D;
        border-radius: 12px;
        padding: 1.1rem 1.25rem;
        margin-bottom: 0.85rem;
    }
    .page-badge {
        display: inline-block;
        background: #1D284D;
        color: #93C5FD;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 2px 8px;
        border-radius: 999px;
        margin-left: 6px;
    }
    .stButton > button {
        border-radius: 10px;
        border: 1px solid #262B3E;
        background-color: #151825;
        color: #D1D5DB;
        font-size: 0.86rem;
        font-weight: 500;
        transition: all 0.15s ease;
    }
    .stButton > button:hover {
        border-color: #3B5BFF;
        background-color: #1B2033;
        color: #FFFFFF;
    }
    .stButton > button[kind="primary"] {
        background-color: #3B5BFF;
        border-color: #3B5BFF;
        color: #FFFFFF;
    }
    /* Sidebar clean nav buttons */
    section[data-testid="stSidebar"] .stButton > button {
        justify-content: flex-start;
        background-color: transparent;
        border: 1px solid transparent;
        padding: 0.45rem 0.75rem;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background-color: #171B2B;
        border-color: #252B42;
    }
    section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
        background-color: #1D2440;
        border-color: #3B5BFF;
        color: #FFFFFF;
    }
    div[data-testid="stMetric"] {
        background-color: #151824;
        border: 1px solid #252A3D;
        border-radius: 10px;
        padding: 10px 14px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "active_view" not in st.session_state:
    st.session_state["active_view"] = "🏠 Home"


def reset_doc_state():
    for key in [
        "summary",
        "concept_map",
        "chat_history",
        "feynman_grade",
        "quiz",
        "quiz_submitted",
        "weak_topics",
        "flashcards",
        "last_quiz_score",
        "notes_diff",
        "audio_recap",
    ]:
        st.session_state.pop(key, None)


def load_sample_notes():
    st.session_state["file_id"] = "sample_ml_notes"
    st.session_state["file_name"] = "Sample_ML_Notes.txt"
    st.session_state["pages"] = SAMPLE_PAGES
    st.session_state["formatted_text"] = format_pages_for_llm(SAMPLE_PAGES)
    reset_doc_state()


# --- Left Sidebar Navigation (Clean buttons, no radio circles) ---
with st.sidebar:
    st.markdown('<div class="brand-header">🎓 StudyForge AI</div>', unsafe_allow_html=True)

    nav_options = [
        "🏠 Home",
        "📝 Summary & Citations",
        "🕸️ Concept Mind Map",
        "🎓 Teach-Back Tutor",
        "🔍 Notes vs. Textbook",
        "🧠 Quiz & Flashcards",
    ]
    for item in nav_options:
        btn_type = "primary" if st.session_state["active_view"] == item else "secondary"
        if st.button(item, key=f"nav_{item}", type=btn_type, use_container_width=True):
            st.session_state["active_view"] = item
            st.rerun()

    st.divider()
    st.caption("STUDY MATERIAL")
    uploaded_file = st.file_uploader(
        "Upload PDF, DOCX, or TXT",
        type=["pdf", "docx", "txt"],
        label_visibility="collapsed",
    )

    if st.button("⚡ Load Sample ML Notes", use_container_width=True):
        load_sample_notes()
        st.rerun()

    if uploaded_file is not None:
        file_id = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.get("file_id") != file_id:
            with st.spinner("Extracting text..."):
                pages = extract_text_from_file(uploaded_file.name, uploaded_file.read())
            st.session_state["file_id"] = file_id
            st.session_state["file_name"] = uploaded_file.name
            st.session_state["pages"] = pages
            st.session_state["formatted_text"] = format_pages_for_llm(pages)
            reset_doc_state()
            st.rerun()

    if "pages" in st.session_state and st.session_state["pages"]:
        st.divider()
        word_count = sum(len(p["text"].split()) for p in st.session_state["pages"])
        st.caption(f"📄 **{st.session_state.get('file_name', 'Document')}**")
        st.caption(f"{len(st.session_state['pages'])} pages · {word_count:,} words")
        if st.session_state.get("weak_topics"):
            st.warning(f"Review: {', '.join(st.session_state['weak_topics'])}")


# --- Top-right Model Pill (Image 3) ---
st.markdown(
    '<div class="top-bar"><span class="model-pill">✦ Gemini 3.5 Flash</span></div>',
    unsafe_allow_html=True,
)

view = st.session_state["active_view"]

if view == "🏠 Home":
    doc_name = st.session_state.get("file_name")
    sub = (
        f"Active document: <b>{doc_name}</b>"
        if doc_name
        else "Upload a document in the sidebar or start with Sample ML Notes"
    )
    st.markdown(
        f"""
        <div class="center-hero">
            <h1>What are we studying today?</h1>
            <p>{sub}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Always-visible Centered Prompt Box (Image 3)
    with st.form("quick_ask_form", clear_on_submit=True):
        quick_q = st.text_area(
            "Ask",
            height=68,
            placeholder="Message StudyForge AI... (e.g., Explain the core concepts on page 1, or quiz me)",
            label_visibility="collapsed",
        )
        col_sp, col_btn = st.columns([6, 1.1])
        with col_btn:
            submitted = st.form_submit_button("Ask ➤", type="primary", use_container_width=True)

    if submitted and quick_q.strip():
        if "pages" not in st.session_state or not st.session_state["pages"]:
            load_sample_notes()
        formatted_text = st.session_state["formatted_text"]
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = []
        st.session_state["chat_history"].append({"role": "user", "content": quick_q})
        with st.spinner("Thinking..."):
            reply = teach_back_chat(
                formatted_text, st.session_state["chat_history"][:-1], quick_q
            )
        st.session_state["chat_history"].append({"role": "assistant", "content": reply})
        st.session_state["active_view"] = "🎓 Teach-Back Tutor"
        st.rerun()

    # Always-visible Two-Row Quick-Action Pill Grid (Image 3)
    r1c1, r1c2, r1c3 = st.columns(3)
    with r1c1:
        if st.button("📝 Summarize & Audio", use_container_width=True):
            st.session_state["active_view"] = "📝 Summary & Citations"
            st.rerun()
    with r1c2:
        if st.button("🕸️ Concept Mind Map", use_container_width=True):
            st.session_state["active_view"] = "🕸️ Concept Mind Map"
            st.rerun()
    with r1c3:
        if st.button("💬 Socratic Tutor", use_container_width=True):
            st.session_state["active_view"] = "🎓 Teach-Back Tutor"
            st.rerun()

    r2c1, r2c2, r2c3 = st.columns(3)
    with r2c1:
        if st.button("🔍 Notes vs. Textbook", use_container_width=True):
            st.session_state["active_view"] = "🔍 Notes vs. Textbook"
            st.rerun()
    with r2c2:
        if st.button("🎯 Adaptive Quiz", use_container_width=True):
            st.session_state["active_view"] = "🧠 Quiz & Flashcards"
            st.rerun()
    with r2c3:
        if st.button("🗂️ Anki Flashcards", use_container_width=True):
            st.session_state["active_view"] = "🧠 Quiz & Flashcards"
            st.rerun()

    # Bento KPI Strip when document is active
    if "pages" in st.session_state and st.session_state["pages"]:
        word_count = sum(len(p["text"].split()) for p in st.session_state["pages"])
        feynman_val = f"{st.session_state['feynman_grade'].score}/10" if "feynman_grade" in st.session_state else "—"
        quiz_val = st.session_state.get("last_quiz_score", "—")
        steps_done = sum([
            "summary" in st.session_state,
            "concept_map" in st.session_state,
            "feynman_grade" in st.session_state,
            "last_quiz_score" in st.session_state,
        ])

        k1, k2, k3, k4 = st.columns(4)
        k1.markdown(f'<div class="kpi-card"><div class="kpi-label">Pages Loaded</div><div class="kpi-value">{len(st.session_state["pages"])}</div><span class="kpi-pill">Indexed</span></div>', unsafe_allow_html=True)
        k2.markdown(f'<div class="kpi-card"><div class="kpi-label">Total Words</div><div class="kpi-value">{word_count:,}</div><span class="kpi-pill">Grounded</span></div>', unsafe_allow_html=True)
        k3.markdown(f'<div class="kpi-card"><div class="kpi-label">Feynman Score</div><div class="kpi-value">{feynman_val}</div><span class="kpi-pill">Active Recall</span></div>', unsafe_allow_html=True)
        k4.markdown(f'<div class="kpi-card"><div class="kpi-label">Quiz Mastery</div><div class="kpi-value">{quiz_val}</div><span class="kpi-pill">Adaptive</span></div>', unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)
        st.caption(f"Study Loop Progress: **{steps_done} / 4** core modules completed")
        st.progress(steps_done / 4)

    st.stop()

if "pages" not in st.session_state or not st.session_state["pages"]:
    st.info("👈 Upload a document in the sidebar or click **⚡ Load Sample ML Notes** first.")
    st.stop()

formatted_text = st.session_state["formatted_text"]

if view == "📝 Summary & Citations":
    st.subheader("📝 Summary, Audio & Page Citations")
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        gen_sum = st.button("Generate Study Summary", type="primary", use_container_width=True)
    with btn_col2:
        gen_aud = st.button("🎧 Generate 60-Second Audio Recap", use_container_width=True)

    if gen_aud:
        with st.spinner("Writing script & generating audio..."):
            st.session_state["audio_recap"] = generate_audio_recap(formatted_text)

    if "audio_recap" in st.session_state:
        script, audio_bytes = st.session_state["audio_recap"]
        st.markdown('<div class="card"><b>🎧 Audio Study Briefing</b></div>', unsafe_allow_html=True)
        st.audio(audio_bytes, format="audio/mp3")
        with st.expander("Read audio transcript"):
            st.write(script)
        st.download_button("⬇️ Download MP3", data=audio_bytes, file_name="study_recap.mp3", mime="audio/mp3")

    if gen_sum or "summary" in st.session_state:
        if "summary" not in st.session_state:
            with st.spinner("Generating page-cited summary..."):
                st.session_state["summary"] = generate_summary(formatted_text)

        summary = st.session_state["summary"]
        st.markdown(
            f'<div class="card"><h3 style="margin-top:0;">{summary.title}</h3><p style="color:#CBD5E1;margin-bottom:0;">{summary.tldr}</p></div>',
            unsafe_allow_html=True,
        )

        col_terms, col_sec = st.columns([1, 1.3], gap="large")
        with col_terms:
            st.markdown("#### 🔑 Key Terms")
            for kt in summary.key_terms:
                st.markdown(
                    f'<div class="card"><b>{kt.term}</b><span class="page-badge">Page {kt.source_page}</span><br><span style="color:#CBD5E1;font-size:0.92rem;">{kt.definition}</span></div>',
                    unsafe_allow_html=True,
                )
        with col_sec:
            st.markdown("#### 📖 Section Takeaways")
            for sec in summary.sections:
                with st.expander(f"{sec.section_title} · Page {sec.source_page}", expanded=True):
                    for bullet in sec.takeaways:
                        st.markdown(f"- {bullet}")

elif view == "🕸️ Concept Mind Map":
    st.subheader("🕸️ Concept Mind Map")
    if st.button("Generate Concept Mind Map", type="primary") or "concept_map" in st.session_state:
        if "concept_map" not in st.session_state:
            with st.spinner("Building concept graph..."):
                st.session_state["concept_map"] = generate_concept_map(formatted_text)

        cmap = st.session_state["concept_map"]
        color_map = {"core": "#3B5BFF", "method": "#22C55E", "application": "#F59E0B"}
        valid_ids = {n.id for n in cmap.nodes}

        nodes = [
            Node(
                id=n.id,
                label=n.label,
                size=26,
                color=color_map.get(n.group, "#3B5BFF"),
                font={"color": "#F8FAFC"},
            )
            for n in cmap.nodes
        ]
        edges = [
            Edge(source=e.source, target=e.target, label=e.relation, color="#64748B")
            for e in cmap.edges
            if e.source in valid_ids and e.target in valid_ids
        ]
        st.caption("🔵 Core Concept · 🟢 Method · 🟠 Application (drag nodes to explore)")
        agraph(nodes=nodes, edges=edges, config=Config(width="100%", height=520, directed=True, physics=True))

elif view == "🎓 Teach-Back Tutor":
    st.subheader("🎓 Teach-Back Tutor")
    mode = st.radio(
        "Mode",
        ["💬 Socratic Tutor Chat", "🧠 Feynman: Grade My Explanation"],
        horizontal=True,
        label_visibility="collapsed",
    )

    if mode == "💬 Socratic Tutor Chat":
        if "chat_history" not in st.session_state:
            st.session_state["chat_history"] = [
                {
                    "role": "assistant",
                    "content": "Hi! Tell me which topic from this document you want to learn, or ask me to walk you through it from the beginning.",
                }
            ]

        for msg in st.session_state["chat_history"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        if user_input := st.chat_input("Ask a question or answer the tutor..."):
            st.session_state["chat_history"].append({"role": "user", "content": user_input})
            with st.chat_message("user"):
                st.markdown(user_input)
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    reply = teach_back_chat(
                        formatted_text, st.session_state["chat_history"][:-1], user_input
                    )
                st.markdown(reply)
            st.session_state["chat_history"].append({"role": "assistant", "content": reply})

    else:
        topic = st.text_input("Topic you are explaining", placeholder="e.g., Overfitting vs Underfitting")
        explanation = st.text_area("Explain it in your own words:", height=140)
        if st.button("Grade My Explanation", type="primary"):
            if not topic.strip() or not explanation.strip():
                st.warning("Please enter both a topic and your explanation.")
            else:
                with st.spinner("Evaluating against the document..."):
                    st.session_state["feynman_grade"] = grade_feynman_explanation(
                        formatted_text, topic, explanation
                    )

        if "feynman_grade" in st.session_state:
            g = st.session_state["feynman_grade"]
            st.metric("Understanding Score", f"{g.score} / 10")
            st.caption(f"Source pages: {', '.join(f'Page {p}' for p in g.source_pages)}")
            col1, col2 = st.columns(2)
            with col1:
                st.success("**What you got right**")
                for item in g.what_you_got_right:
                    st.markdown(f"- {item}")
            with col2:
                st.warning("**Missing or inaccurate**")
                for item in g.missing_or_inaccurate:
                    st.markdown(f"- {item}")
            st.info(f"**Follow-up question:** {g.follow_up_question}")

elif view == "🔍 Notes vs. Textbook":
    st.subheader("🔍 Compare My Notes vs. Textbook")
    st.caption("Upload or paste your personal class notes—StudyForge AI will audit them against your official document.")

    notes_file = st.file_uploader("Upload your notes file (optional)", type=["pdf", "docx", "txt"], key="notes_up")
    pasted_notes = st.text_area(
        "Or paste your notes here:",
        height=140,
        placeholder="e.g., ML is when computers learn from data. Supervised learning uses unlabeled data. Overfitting happens when a model is too simple...",
    )

    if st.button("Audit My Notes", type="primary"):
        notes_text = pasted_notes.strip()
        if notes_file is not None:
            extracted_notes = extract_text_from_file(notes_file.name, notes_file.read())
            notes_text = format_pages_for_llm(extracted_notes)

        if not notes_text:
            st.warning("Please upload a notes file or paste your notes above.")
        else:
            with st.spinner("Comparing your notes against the textbook..."):
                st.session_state["notes_diff"] = compare_notes_to_textbook(formatted_text, notes_text)

    if "notes_diff" in st.session_state:
        rep = st.session_state["notes_diff"]
        st.metric("Textbook Coverage", f"{rep.coverage_percent}%")

        if rep.well_covered:
            st.success("**Well Covered in Your Notes**")
            for item in rep.well_covered:
                st.markdown(f"- {item}")

        col_m, col_e = st.columns(2, gap="large")
        with col_m:
            st.markdown("#### ⚠️ Missing Key Concepts")
            if not rep.missing_concepts:
                st.info("No major concepts missing!")
            for gap in rep.missing_concepts:
                st.markdown(
                    f'<div class="card"><b>{gap.concept}</b><span class="page-badge">Page {gap.source_page}</span><br><span style="color:#FBBF24;font-size:0.88rem;">{gap.issue}</span><br><span style="color:#CBD5E1;font-size:0.88rem;"><b>Textbook:</b> {gap.correction}</span></div>',
                    unsafe_allow_html=True,
                )

        with col_e:
            st.markdown("#### ❌ Misconceptions Detected")
            if not rep.misconceptions:
                st.info("No factual errors found in your notes!")
            for err in rep.misconceptions:
                st.markdown(
                    f'<div class="card"><b>{err.concept}</b><span class="page-badge">Page {err.source_page}</span><br><span style="color:#F87171;font-size:0.88rem;">{err.issue}</span><br><span style="color:#CBD5E1;font-size:0.88rem;"><b>Correction:</b> {err.correction}</span></div>',
                    unsafe_allow_html=True,
                )

elif view == "🧠 Quiz & Flashcards":
    st.subheader("🧠 Adaptive Quiz & Flashcards")
    weak_topics = st.session_state.get("weak_topics", [])
    if weak_topics:
        st.warning(f"Weak spots detected: **{', '.join(weak_topics)}** — your next quiz will target these!")

    col_a, col_b = st.columns(2)
    with col_a:
        num_q = st.slider("Number of questions", 3, 10, 5)
    with col_b:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

    if st.button("Generate New Quiz", type="primary"):
        with st.spinner("Creating adaptive quiz..."):
            st.session_state["quiz"] = generate_quiz(
                formatted_text, num_q, difficulty, weak_topics or None
            )
        st.session_state["quiz_submitted"] = False

    if "quiz" in st.session_state:
        quiz = st.session_state["quiz"]
        user_answers = []
        for i, q in enumerate(quiz.questions):
            st.markdown(
                f'<div class="card"><b>Q{i + 1}. {q.question}</b> <span class="page-badge">{q.topic}</span></div>',
                unsafe_allow_html=True,
            )
            choice = st.radio(
                "Select an answer:",
                q.options,
                index=None,
                key=f"quiz_q_{i}",
                label_visibility="collapsed",
            )
            user_answers.append(choice)

        if st.button("Submit Quiz"):
            st.session_state["quiz_submitted"] = True

        if st.session_state.get("quiz_submitted"):
            score = 0
            missed = []
            for i, q in enumerate(quiz.questions):
                correct_opt = q.options[q.correct_index]
                if user_answers[i] == correct_opt:
                    score += 1
                    st.success(f"Q{i + 1}: Correct! (Page {q.source_page}) — {q.explanation}")
                else:
                    missed.append(q.topic)
                    st.error(f"Q{i + 1}: Incorrect. Correct answer: **{correct_opt}** (Page {q.source_page}) — {q.explanation}")

            st.session_state["weak_topics"] = list(dict.fromkeys(missed))
            st.session_state["last_quiz_score"] = f"{score} / {len(quiz.questions)}"
            st.metric("Final Score", st.session_state["last_quiz_score"])

            if st.button("Generate Flashcards for Weak Spots"):
                with st.spinner("Building targeted flashcards..."):
                    st.session_state["flashcards"] = generate_flashcards(
                        formatted_text, st.session_state["weak_topics"]
                    )

    if "flashcards" in st.session_state:
        fc_set = st.session_state["flashcards"]
        st.markdown("### 🗂️ Targeted Review Flashcards")
        for idx, card in enumerate(fc_set.cards, start=1):
            with st.expander(f"Card {idx}: {card.front} · Page {card.source_page}"):
                st.write(card.back)

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Front", "Back", "Source Page"])
        for card in fc_set.cards:
            writer.writerow([card.front, card.back, f"Page {card.source_page}"])

        st.download_button(
            "⬇️ Download Flashcards (.csv for Anki)",
            data=buf.getvalue(),
            file_name="study_flashcards.csv",
            mime="text/csv",
        )