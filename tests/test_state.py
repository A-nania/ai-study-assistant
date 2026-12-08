"""Tests for document and session-state lifecycle helpers."""

import state


def test_compute_doc_hash_is_stable_for_bytes_and_text():
    text = "StudyLab document content"

    assert state.compute_doc_hash(text) == state.compute_doc_hash(text.encode("utf-8"))


def test_reset_study_state_clears_all_registered_outputs(monkeypatch):
    session = {
        key: "stale"
        for key in state.STUDY_OUTPUT_KEYS
    }
    monkeypatch.setattr(state.st, "session_state", session)

    state.reset_study_state()

    assert session == {}


def test_clear_document_state_removes_document_and_study_outputs(monkeypatch):
    keys = state.DOCUMENT_KEYS + state.STUDY_OUTPUT_KEYS
    session = {key: "stale" for key in keys}
    monkeypatch.setattr(state.st, "session_state", session)

    state.clear_document_state()

    assert session == {}
