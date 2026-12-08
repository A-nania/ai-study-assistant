"""Tests for transient Gemini failures and structured JSON request compatibility."""

from types import SimpleNamespace

import pytest

from ai_service import generators, retry
from core.exceptions import AIServiceError
from schemas import QuizSet


def test_transient_503_retries_then_succeeds(monkeypatch):
    attempts = {"count": 0}
    delays = []

    def operation():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("503 UNAVAILABLE: high demand")
        return "success"

    monkeypatch.setattr(retry.time, "sleep", delays.append)
    assert retry.call_with_retry(operation, label="test operation") == "success"
    assert attempts["count"] == 3
    assert delays == [1.5, 3.0]


def test_transient_503_returns_friendly_message_after_retries(monkeypatch):
    attempts = {"count": 0}
    monkeypatch.setattr(retry.time, "sleep", lambda _: None)

    def operation():
        attempts["count"] += 1
        raise RuntimeError("503 UNAVAILABLE: high demand")

    with pytest.raises(AIServiceError, match="temporarily overloaded"):
        retry.call_with_retry(operation, label="test operation")
    assert attempts["count"] == 3


def test_non_transient_error_is_not_retried(monkeypatch):
    attempts = {"count": 0}
    monkeypatch.setattr(retry.time, "sleep", lambda _: None)

    def operation():
        attempts["count"] += 1
        raise RuntimeError("400 INVALID_ARGUMENT")

    with pytest.raises(AIServiceError):
        retry.call_with_retry(operation, label="test operation")
    assert attempts["count"] == 1


def test_structured_generation_uses_json_mode_without_response_schema(monkeypatch):
    captured = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(text='{"questions": []}')

    monkeypatch.setattr(generators, "get_client", lambda: SimpleNamespace(models=FakeModels()))
    monkeypatch.setattr(generators.types, "GenerateContentConfig", lambda **kwargs: kwargs)

    with pytest.raises(Exception):
        generators._generate_structured("Create a quiz.", QuizSet, "quiz")

    assert captured["config"] == {"response_mime_type": "application/json"}
    assert "response_schema" not in captured["config"]
    assert "Return only valid JSON matching this schema." in captured["contents"]
