"""Quiz & Flashcards page: question-by-question navigation, progress bar, scoring, and Anki export."""

import csv
import html
import io
import streamlit as st
from ai import generate_flashcards, generate_quiz
from ui import render_page_header


def render(formatted_text: str):
    """Renders the Quiz & Flashcards view."""
    render_page_header(
        "Quiz & Flashcards",
        "Test your recall with adaptive questions and export targeted Anki flashcards.",
        doc_loaded=True,
    )

    weak_topics = st.session_state.get("weak_topics", [])
    if weak_topics:
        st.warning(f"Weak spots detected: **{', '.join(weak_topics)}** \u2014 your next quiz will focus on these.")

    col_a, col_b, col_c = st.columns([1.2, 1.2, 1])
    with col_a:
        num_q = st.slider("Questions", 3, 10, 5)
    with col_b:
        difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)
    with col_c:
        st.markdown("<br>", unsafe_allow_html=True)
        gen_quiz = st.button("Generate Quiz", icon=":material/quiz:", type="primary", use_container_width=True)

    if gen_quiz:
        try:
            with st.status("Generating & validating quiz...", expanded=False) as status:
                st.session_state["quiz"] = generate_quiz(
                    formatted_text, num_q, difficulty, weak_topics or None
                )
                st.session_state["quiz_submitted"] = False
                st.session_state["quiz_answers"] = {}
                st.session_state["quiz_index"] = 0
                # New id per quiz so radio widgets never reuse state from an older quiz
                st.session_state["quiz_version"] = st.session_state.get("quiz_version", 0) + 1
                status.update(label="Quiz ready", state="complete")
        except Exception as err:
            st.error(f"Quiz generation failed: {err}")

    if "quiz" in st.session_state:
        quiz = st.session_state["quiz"]
        total = len(quiz.questions)
        if "quiz_answers" not in st.session_state:
            st.session_state["quiz_answers"] = {}
        if "quiz_index" not in st.session_state:
            st.session_state["quiz_index"] = 0

        idx = st.session_state["quiz_index"]
        answered_count = sum(1 for v in st.session_state["quiz_answers"].values() if v is not None)

        st.progress(answered_count / total, text=f"Question {idx + 1} of {total} \u00b7 {answered_count} answered")

        q = quiz.questions[idx]
        st.markdown(
            f'<div class="sf-card"><div class="sf-card-title">Q{idx + 1}. {html.escape(q.question)}<span class="sf-badge">{html.escape(q.topic)}</span></div></div>',
            unsafe_allow_html=True,
        )

        saved_choice = st.session_state["quiz_answers"].get(idx)
        saved_opt_idx = q.options.index(saved_choice) if saved_choice in q.options else None
        choice = st.radio(
            "Select an answer:",
            q.options,
            index=saved_opt_idx,
            key=f"quiz_q_{st.session_state.get('quiz_version', 0)}_{idx}",
            label_visibility="collapsed",
        )
        st.session_state["quiz_answers"][idx] = choice

        # Question navigation bar
        nav1, nav2, nav3 = st.columns([1, 1, 1.4])
        with nav1:
            if st.button("Previous", icon=":material/arrow_back:", disabled=(idx == 0), use_container_width=True):
                st.session_state["quiz_index"] = idx - 1
                st.rerun()
        with nav2:
            if st.button("Next", icon=":material/arrow_forward:", disabled=(idx == total - 1), use_container_width=True):
                st.session_state["quiz_index"] = idx + 1
                st.rerun()
        with nav3:
            if st.button("Submit Quiz", icon=":material/check_circle:", type="primary", use_container_width=True):
                st.session_state["quiz_submitted"] = True
                st.rerun()

        if st.session_state.get("quiz_submitted"):
            st.divider()
            score = 0
            missed = []
            for i, item in enumerate(quiz.questions):
                correct_opt = item.options[item.correct_index]
                chosen = st.session_state["quiz_answers"].get(i)
                if chosen == correct_opt:
                    score += 1
                    st.success(f"Q{i + 1}: Correct (Page {item.source_page}) \u2014 {item.explanation}")
                else:
                    missed.append(item.topic)
                    st.error(
                        f"Q{i + 1}: Incorrect. Correct answer: **{correct_opt}** (Page {item.source_page}) \u2014 {item.explanation}"
                    )

            st.session_state["weak_topics"] = list(dict.fromkeys(missed))
            st.session_state["last_quiz_score"] = f"{score} / {total}"
            st.metric("Final Score", st.session_state["last_quiz_score"])

            if st.button("Generate Flashcards for Weak Spots", icon=":material/style:"):
                try:
                    with st.spinner("Building targeted flashcards..."):
                        st.session_state["flashcards"] = generate_flashcards(
                            formatted_text, st.session_state["weak_topics"]
                        )
                except Exception as err:
                    st.error(f"Flashcard generation failed: {err}")

    if "flashcards" in st.session_state:
        fc_set = st.session_state["flashcards"]
        st.markdown("##### Targeted Review Flashcards")
        for idx, card in enumerate(fc_set.cards, start=1):
            with st.expander(f"Card {idx}: {card.front} \u00b7 Page {card.source_page}"):
                st.write(card.back)

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Front", "Back", "Source Page"])
        for card in fc_set.cards:
            writer.writerow([card.front, card.back, f"Page {card.source_page}"])

        st.download_button(
            "Download Flashcards (.csv for Anki)",
            icon=":material/download:",
            data=buf.getvalue(),
            file_name="study_flashcards.csv",
            mime="text/csv",
        )