
"""Central application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass

import streamlit as st
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "StudyLab"
    model_id: str = "gemini-3.5-flash-lite"
    max_upload_size_mb: int = 25
    chunk_char_limit: int = 24_000
    max_retries: int = 3
    request_timeout_ms: int = 60_000


settings = Settings()


def get_api_key() -> str:
    """Load the Gemini key from environment variables or Streamlit Secrets."""

    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key:
        try:
            api_key = str(
                st.secrets.get("GEMINI_API_KEY", "")
            ).strip()
        except Exception:
            api_key = ""

    if not api_key:
        from core.errors import ConfigurationError

        raise ConfigurationError(
            "Gemini API key is missing. Add GEMINI_API_KEY to your "
            "local .env file or Streamlit Cloud Secrets."
        )

    return api_key
