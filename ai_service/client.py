"""A single configured Gemini client entry point."""

from __future__ import annotations

from functools import lru_cache

from google import genai

from core.config import get_gemini_api_key


@lru_cache(maxsize=1)
def get_client() -> genai.Client:
    """Create one authenticated client per app process."""
    return genai.Client(api_key=get_gemini_api_key())


def clear_client_cache() -> None:
    """Clear the client cache, primarily for tests and credential rotation."""
    get_client.cache_clear()
