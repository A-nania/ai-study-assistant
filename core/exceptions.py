"""Application-level exceptions with user-safe messages."""


class StudyForgeError(Exception):
    """Base exception for expected StudyForge failures."""


class ConfigurationError(StudyForgeError):
    """Raised when required runtime configuration is missing."""


class DocumentProcessingError(StudyForgeError):
    """Raised when an uploaded document cannot be processed safely."""


class AIServiceError(StudyForgeError):
    """Raised when a Gemini request or response fails."""


class AIValidationError(AIServiceError):
    """Raised when generated content fails structural or semantic checks."""
