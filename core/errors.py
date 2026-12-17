
"""Application-level exceptions used across StudyLab."""


class StudyLabError(Exception):
    """Base exception for expected application errors."""


class DocumentError(StudyLabError):
    """Document upload, extraction or processing failure."""


class ConfigurationError(StudyLabError):
    """Missing or invalid application configuration."""


class AIServiceError(StudyLabError):
    """AI provider or generation failure."""


class AIValidationError(StudyLabError):
    """AI returned data that failed validation."""


def safe_user_message(error: Exception) -> str:
    """Return an expected application message without exposing internals."""
    if isinstance(error, StudyLabError):
        return str(error)
    if isinstance(error, ValueError):
        return str(error)
    return "An unexpected error occurred. Please try again. If it continues, contact support."
