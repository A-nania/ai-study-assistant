"""Centralized configuration and secret loading."""

from __future__ import annotations

import os
from functools import lru_cache

import streamlit as st
from dotenv import load_dotenv

from core.exceptions import ConfigurationError

# Load local .env values without overriding environment variables supplied by
# the deployment platform.
load_dotenv(override=False)

GEMINI_MODEL_ID = "gemini-3.5-flash-lite"
MAX_UPLOAD_SIZE_MB = 25
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
MAX_DOCUMENT_PAGES = 1000


@lru_cache(maxsize=1)
def get_gemini_api_key() -> str:
    """Read the Gemini key from environment variables or Streamlit Secrets."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        try:
            api_key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        except Exception:
            api_key = ""

    if not api_key:
        raise ConfigurationError(
            "GEMINI_API_KEY is missing. Add it to your local .env file or "
            "to Streamlit Community Cloud → App settings → Secrets."
        )
    return api_key


def clear_configuration_cache() -> None:
    """Clear cached configuration after a test or an explicit key change."""
    get_gemini_api_key.cache_clear()
