"""Smoke tests that render the real Streamlit app with Streamlit's AppTest.

They check that every page opens without an exception and that opening a
page never calls Gemini: AI work should only start when the student asks.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import ai

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")

VIEWS = (
    "Summary & Audio",
    "Concept Mind Map",
    "Teach-Back Tutor",
    "Notes vs. Textbook",
    "Quiz & Flashcards",
    "Agent Mode",
)


@pytest.fixture(autouse=True)
def no_gemini(monkeypatch):
    """Fail loudly if rendering a page tries to create a Gemini client."""

    def forbidden_client():
        raise AssertionError("Rendering a page must not call Gemini.")

    monkeypatch.setattr(ai, "get_client", forbidden_client)


def _app() -> AppTest:
    return AppTest.from_file(APP_PATH, default_timeout=30)


def test_home_page_renders_without_a_document():
    at = _app().run()

    assert not at.exception
    assert at.session_state["active_view"] == "Home"
    assert any(button.key == "try_sample_notes" for button in at.button)


def test_sample_notes_load_a_document():
    at = _app().run()
    at.button(key="try_sample_notes").click().run()

    assert not at.exception
    assert at.session_state["file_name"] == "Sample_ML_Notes.txt"
    assert at.session_state["pages"]


@pytest.mark.parametrize("view", VIEWS)
def test_feature_page_without_document_shows_empty_state(view):
    at = _app()
    at.session_state["active_view"] = view
    at.run()

    assert not at.exception
    assert not at.error


@pytest.mark.parametrize("view", VIEWS)
def test_feature_page_renders_with_document_and_no_ai_call(view):
    at = _app().run()
    at.button(key="try_sample_notes").click().run()

    at.session_state["active_view"] = view
    at.run()

    assert not at.exception
    assert not at.error
