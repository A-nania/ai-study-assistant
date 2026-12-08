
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
