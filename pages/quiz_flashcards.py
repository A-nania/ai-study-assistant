
"""Quiz & Flashcards page: question-by-question navigation, progress, scoring, and Anki export."""

import csv
import html
import io

import streamlit as st

from core.errors import safe_user_message

from ai import generate_flashcards, generate_quiz
from ui import render_page_header


def _generate_quiz_safely(formatted_text: str, request: dict) -> None:
    """Generate a quiz and replace the saved quiz only after success."""

    try:
        with st.status("Generating & validating quiz...", expanded=False) as status:
            new_quiz = generate_quiz(
                formatted_text,
                request["num_q"],
                request["difficulty"],
                request["weak_topics"] or None,
            )
            status.update(label="Quiz ready", state="complete")

        # Commit the new result only after generation succeeds.
        st.session_state["quiz"] = new_quiz
        st.session_state["quiz_submitted"] = False
        st.session_state["quiz_answers"] = {}
        st.session_state["quiz_index"] = 0
        st.session_state["quiz_version"] = (
            st.session_state.get("quiz_version", 0) + 1
        )

        st.session_state.pop("quiz_generation_error", None)
        st.session_state.pop("quiz_generation_request", None)

    except Exception as err:
        st.session_state["quiz_generation_error"] = str(err)
        st.error(f"Quiz generation failed: {safe_user_message(err)}")
        st.info("Your previous quiz and its answers have been preserved.")


def _generate_flashcards_safely(
    formatted_text: str,
    request: dict,
) -> None:
    """Generate flashcards without replacing an existing set on failure."""

    try:
        with st.spinner("Building targeted flashcards..."):
            new_flashcards = generate_flashcards(
                formatted_text,
                request["weak_topics"],
            )

        # Replace the old set only after a successful response.
        st.session_state["flashcards"] = new_flashcards

        st.session_state.pop("flashcard_generation_error", None)
        st.session_state.pop("flashcard_generation_request", None)

        st.success("Flashcards generated successfully.")

    except Exception as err:
        st.session_state["flashcard_generation_error"] = str(err)
        st.error(f"Flashcard generation failed: {safe_user_message(err)}")
        st.info("Your previously generated flashcards have been preserved.")


def render(formatted_text: str):
    """Renders the Quiz & Flashcards view."""

    render_page_header(
        "Quiz & Flashcards",
        "Test your recall with adaptive questions and export targeted Anki flashcards.",
        doc_loaded=True,
    )

    weak_topics = st.session_state.get("weak_topics", [])

    if weak_topics:
        st.warning(
            f"Weak spots detected: **{', '.join(weak_topics)}** "
            "— your next quiz will focus on these."
        )

    st.markdown("#### Configure your quiz")
    st.caption("Choose the question count and difficulty. Your previous successful quiz remains available if regeneration fails.")

    col_a, col_b, col_c = st.columns([1.1, 1.1, 1.2], gap="medium")

    with col_a:
        num_q = st.slider("Questions", 3, 10, 5)

    with col_b:
        difficulty = st.selectbox(
            "Difficulty",
            ["Easy", "Medium", "Hard"],
            index=1,
        )

    with col_c:
        st.markdown("<br>", unsafe_allow_html=True)
        gen_quiz = st.button(
            "Generate Quiz" if "quiz" not in st.session_state else "Regenerate Quiz",
            icon=":material/quiz:",
            type="primary",
            use_container_width=True,
        )

    if gen_quiz:
        request = {
            "num_q": num_q,
            "difficulty": difficulty,
            "weak_topics": list(weak_topics),
        }

        # Save the request so it can be retried without re-uploading.
        st.session_state["quiz_generation_request"] = request
        _generate_quiz_safely(formatted_text, request)

    if st.session_state.get("quiz_generation_error"):
        if st.button(
            "Retry Quiz Generation",
            icon=":material/refresh:",
            key="retry_quiz_generation",
            use_container_width=True,
        ):
            request = st.session_state.get("quiz_generation_request")

            if request:
                _generate_quiz_safely(formatted_text, request)
            else:
                st.error("The previous quiz request is unavailable. Please generate a new quiz.")

    if "quiz" in st.session_state:
        quiz = st.session_state["quiz"]
        total = len(quiz.questions)

        if total == 0:
            st.warning("The saved quiz contains no questions.")
        else:
            if "quiz_answers" not in st.session_state:
                st.session_state["quiz_answers"] = {}

            if "quiz_index" not in st.session_state:
                st.session_state["quiz_index"] = 0

            idx = min(
                max(st.session_state["quiz_index"], 0),
                total - 1,
            )

            st.session_state["quiz_index"] = idx

            answered_count = sum(
                1
                for value in st.session_state["quiz_answers"].values()
                if value is not None
            )

            st.progress(
                answered_count / total,
                text=(
                    f"Question {idx + 1} of {total} "
                    f"· {answered_count} answered"
                ),
            )

            question = quiz.questions[idx]

            st.markdown("#### Knowledge check")
            st.markdown(
                f'<div class="sf-card"><div class="sf-card-title">'
                f'Q{idx + 1}. {html.escape(question.question)}'
                f'<span class="sf-badge">{html.escape(question.topic)}</span>'
                f'</div></div>',
                unsafe_allow_html=True,
            )

            saved_choice = st.session_state["quiz_answers"].get(idx)

            saved_opt_idx = (
                question.options.index(saved_choice)
                if saved_choice in question.options
                else None
            )

            choice = st.radio(
                "Select an answer:",
                question.options,
                index=saved_opt_idx,
                key=f"quiz_q_{st.session_state.get('quiz_version', 0)}_{idx}",
                label_visibility="collapsed",
            )

            st.session_state["quiz_answers"][idx] = choice

            nav1, nav2, nav3 = st.columns([1, 1, 1.4])

            with nav1:
                if st.button(
                    "Previous",
                    icon=":material/arrow_back:",
                    disabled=(idx == 0),
                    use_container_width=True,
                ):
                    st.session_state["quiz_index"] = idx - 1
                    st.rerun()

            with nav2:
                if st.button(
                    "Next",
                    icon=":material/arrow_forward:",
                    disabled=(idx == total - 1),
                    use_container_width=True,
                ):
                    st.session_state["quiz_index"] = idx + 1
                    st.rerun()

            with nav3:
                if st.button(
                    "Submit Quiz",
                    icon=":material/check_circle:",
                    type="primary",
                    use_container_width=True,
                ):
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
                        st.success(
                            f"Q{i + 1}: Correct (Page {item.source_page}) "
                            f"— {item.explanation}"
                        )
                    else:
                        missed.append(item.topic)
                        st.error(
                            f"Q{i + 1}: Incorrect. "
                            f"Correct answer: **{correct_opt}** "
                            f"(Page {item.source_page}) — {item.explanation}"
                        )

                st.session_state["weak_topics"] = list(dict.fromkeys(missed))
                st.session_state["last_quiz_score"] = f"{score} / {total}"

                score_col, percent_col = st.columns(2, gap="medium")
                with score_col:
                    st.metric(
                        "Final score",
                        st.session_state["last_quiz_score"],
                    )
                with percent_col:
                    st.metric(
                        "Accuracy",
                        f"{score / total:.0%}",
                    )

                if st.button(
                    "Generate Flashcards for Weak Spots",
                    icon=":material/style:",
                ):
                    request = {
                        "weak_topics": list(
                            st.session_state.get("weak_topics", [])
                        ),
                    }

                    st.session_state["flashcard_generation_request"] = request
                    _generate_flashcards_safely(formatted_text, request)

    # Keep the retry control outside the submitted-quiz block so it remains
    # available after a failed attempt and subsequent Streamlit reruns.
    if st.session_state.get("flashcard_generation_error"):
        if st.button(
            "Retry Flashcard Generation",
            icon=":material/refresh:",
            key="retry_flashcard_generation",
            use_container_width=True,
        ):
            request = st.session_state.get("flashcard_generation_request")

            if request:
                _generate_flashcards_safely(formatted_text, request)
            else:
                st.error(
                    "The previous flashcard request is unavailable. "
                    "Please generate flashcards again."
                )

    if "flashcards" in st.session_state:
        fc_set = st.session_state["flashcards"]

        st.markdown("#### Targeted review flashcards")
        st.caption("Review each card, then export the set for Anki.")

        for idx, card in enumerate(fc_set.cards, start=1):
            with st.expander(
                f"Card {idx}: {card.front} · Page {card.source_page}"
            ):
                st.write(card.back)

        buf = io.StringIO()
        writer = csv.writer(buf)

        writer.writerow(["Front", "Back", "Source Page"])

        for card in fc_set.cards:
            writer.writerow(
                [card.front, card.back, f"Page {card.source_page}"]
            )

        st.download_button(
            "Download Flashcards (.csv for Anki)",
            icon=":material/download:",
            data=buf.getvalue(),
            file_name="study_flashcards.csv",
            mime="text/csv",
        )
