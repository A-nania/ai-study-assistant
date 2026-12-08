
"""Application-level exceptions used across StudyForge AI."""


class StudyForgeError(Exception):
    """Base exception for expected application errors."""


class DocumentError(StudyForgeError):
    """Document upload, extraction or processing failure."""


class ConfigurationError(StudyForgeError):
    """Missing or invalid application configuration."""


class AIServiceError(StudyForgeError):
    """AI provider or generation failure."""


class AIValidationError(StudyForgeError):
    """AI returned data that failed validation."""


def safe_user_message(error: Exception) -> str:
    """Return an expected application message without exposing internals."""
    if isinstance(error, StudyForgeError):
        return str(error)
    if isinstance(error, ValueError):
        return str(error)
    return "An unexpected error occurred. Please try again. If it continues, contact support."
