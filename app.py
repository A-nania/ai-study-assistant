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

st.set_page_config(page_title="AI Study Assistant", page_icon="📚", layout="wide")
st.title("📚 AI Study Assistant")
st.caption("Upload any lecture or textbook -> get page-cited summaries, concept graphs, Feynman coaching, and adaptive quizzes.")

# --- Sidebar: Upload, Sample Mode, & Mastery Tracker ---
with st.sidebar:
    st.header("📄 Document")
    uploaded_file = st.file_uploader("Upload study material", type=["pdf", "docx", "txt"])

    if st.button("⚡ Load Sample ML Notes", use_container_width=True):
        st.session_state["file_id"] = "sample_ml_notes"
        st.session_state["file_name"] = "Sample_ML_Notes.txt"
        st.session_state["pages"] = SAMPLE_PAGES
        st.session_state["formatted_text"] = format_pages_for_llm(SAMPLE_PAGES)
        for key in ["summary", "concept_map", "chat_history", "feynman_grade", "quiz", "quiz_submitted", "weak_topics", "flashcards"]:
            st.session_state.pop(key, None)

    if uploaded_file is not None:
        file_id = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.get("file_id") != file_id:
            with st.spinner("Extracting text..."):
                pages = extract_text_from_file(uploaded_file.name, uploaded_file.read())
            st.session_state["file_id"] = file_id
            st.session_state["file_name"] = uploaded_file.name
            st.session_state["pages"] = pages
            st.session_state["formatted_text"] = format_pages_for_llm(pages)
            for key in ["summary", "concept_map", "chat_history", "feynman_grade", "quiz", "quiz_submitted", "weak_topics", "flashcards"]:
                st.session_state.pop(key, None)

    if "pages" in st.session_state and st.session_state["pages"]:
        st.divider()
        st.subheader("📊 Study Stats")
        word_count = sum(len(p["text"].split()) for p in st.session_state["pages"])
        st.write(f"**File:** {st.session_state.get('file_name', 'Document')}")
        st.write(f"**Pages:** {len(st.session_state['pages'])} | **Words:** {word_count:,}")

        if "feynman_grade" in st.session_state:
            st.metric("Feynman Score", f"{st.session_state['feynman_grade'].score} / 10")
        if "last_quiz_score" in st.session_state:
            st.metric("Last Quiz Score", st.session_state["last_quiz_score"])
        if st.session_state.get("weak_topics"):
            st.warning(f"Review: {', '.join(st.session_state['weak_topics'])}")

# --- Main Workspace ---
if "pages" not in st.session_state:
    st.info("👈 Upload a PDF, DOCX, or TXT file in the sidebar—or click **Load Sample ML Notes** to try it instantly.")
    st.stop()

pages = st.session_state["pages"]
formatted_text = st.session_state["formatted_text"]

if not pages:
    st.error("No readable text found. If this is a scanned PDF, OCR will be needed.")
    st.stop()

tab_summary, tab_map, tab_teach, tab_quiz = st.tabs(
    [
        "📝 Summary & Citations",
        "🕸️ Concept Mind Map",
        "🎓 Teach-Back Tutor",
        "🧠 Quiz & Flashcards",
    ]
)

with tab_summary:
    if st.button("Generate Study Summary", type="primary") or "summary" in st.session_state:
        if "summary" not in st.session_state:
            try:
                with st.spinner("Generating page-cited summary..."):
                    st.session_state["summary"] = generate_summary(formatted_text)
            except Exception as e:
                st.error(f"Could not generate summary: {e}")
                st.stop()

        summary = st.session_state["summary"]
        st.subheader(summary.title)
        st.info(summary.tldr)

        st.markdown("### 🔑 Key Terms")
        for kt in summary.key_terms:
            st.markdown(f"- **{kt.term}** *(Page {kt.source_page})*: {kt.definition}")

        st.markdown("### 📖 Section Takeaways")
        for sec in summary.sections:
            with st.expander(f"{sec.section_title} (Page {sec.source_page})", expanded=True):
                for bullet in sec.takeaways:
                    st.markdown(f"- {bullet}")

with tab_map:
    if st.button("Generate Concept Mind Map", type="primary") or "concept_map" in st.session_state:
        if "concept_map" not in st.session_state:
            try:
                with st.spinner("Building concept graph..."):
                    st.session_state["concept_map"] = generate_concept_map(formatted_text)
            except Exception as e:
                st.error(f"Could not generate mind map: {e}")
                st.stop()

        cmap = st.session_state["concept_map"]
        color_map = {"core": "#3186ff", "method": "#228a49", "application": "#d97706"}
        valid_ids = {n.id for n in cmap.nodes}

        nodes = [
            Node(
                id=n.id,
                label=n.label,
                size=25,
                color=color_map.get(n.group, "#3186ff"),
                font={"color": "#ffffff"},
            )
            for n in cmap.nodes
        ]
        edges = [
            Edge(source=e.source, target=e.target, label=e.relation)
            for e in cmap.edges
            if e.source in valid_ids and e.target in valid_ids
        ]

        config = Config(width="100%", height=500, directed=True, physics=True)
        agraph(nodes=nodes, edges=edges, config=config)

with tab_teach:
    mode = st.radio(
        "Choose learning mode",
        ["💬 Socratic Tutor Chat", "🧠 Feynman: Grade My Explanation"],
        horizontal=True,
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
        topic = st.text_input(
            "Topic you are explaining",
            placeholder="e.g., Overfitting vs Underfitting or Mean Value Theorem",
        )
        explanation = st.text_area(
            "Explain it in your own words (pretend you're teaching a classmate):",
            height=140,
        )

        if st.button("Grade My Explanation", type="primary"):
            if not topic.strip() or not explanation.strip():
                st.warning("Please enter both a topic and your explanation.")
            else:
                with st.spinner("Comparing your explanation against the document..."):
                    grade = grade_feynman_explanation(formatted_text, topic, explanation)
                st.session_state["feynman_grade"] = grade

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

with tab_quiz:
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
            st.markdown(f"**Q{i + 1}. {q.question}** *({q.topic})*")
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
                    st.error(
                        f"Q{i + 1}: Incorrect. Correct answer: **{correct_opt}** (Page {q.source_page}) — {q.explanation}"
                    )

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
            with st.expander(f"Card {idx}: {card.front} (Page {card.source_page})"):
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