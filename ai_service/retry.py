"""Bounded retries and user-safe handling for transient Gemini failures."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

from core.exceptions import AIServiceError

T = TypeVar("T")
_TRANSIENT_MARKERS = (
    "503", "unavailable", "service unavailable", "high demand",
    "429", "resource_exhausted", "rate limit", "too many requests",
    "500", "internal", "502", "bad gateway", "504", "deadline exceeded",
)


def _error_text(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}".casefold()


def _is_transient(exc: Exception) -> bool:
    message = _error_text(exc)
    return any(marker in message for marker in _TRANSIENT_MARKERS)


def _safe_message(exc: Exception) -> str:
    message = _error_text(exc)
    if any(marker in message for marker in ("503", "unavailable", "high demand")):
        return (
            "Gemini is temporarily overloaded. StudyForge tried again automatically, "
            "but the service is still unavailable. Please wait a short while and retry."
        )
    if any(marker in message for marker in ("429", "resource_exhausted", "rate limit", "too many requests")):
        return (
            "Gemini is temporarily rate-limiting requests. Please wait before trying again. "
            "If this continues, check your API quota and billing limits."
        )
    if any(marker in message for marker in ("500", "internal", "502", "bad gateway", "504", "deadline exceeded")):
        return (
            "Gemini encountered a temporary server or timeout error. "
            "Please retry in a moment."
        )
    return "Gemini could not complete this request. Check your API configuration and try again."


def call_with_retry(
    operation: Callable[[], T],
    *,
    label: str,
    max_attempts: int = 3,
    initial_delay: float = 1.5,
) -> T:
    """Call a Gemini operation with bounded retries for transient service errors."""
    for attempt in range(max_attempts):
        try:
            return operation()
        except Exception as exc:
            transient = _is_transient(exc)
            if not transient:
                raise AIServiceError(f"{label}: {_safe_message(exc)}") from exc
            if attempt + 1 >= max_attempts:
                raise AIServiceError(f"{label}: {_safe_message(exc)}") from exc
            time.sleep(initial_delay * (2 ** attempt))
    raise AIServiceError(f"{label}: Gemini could not complete this request.")
