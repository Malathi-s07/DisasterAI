class DisasterAIError(Exception):
    """Base domain exception for DisasterAI."""

    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class ValidationError(DisasterAIError):
    """Raised when uploaded files, metadata, or parameters fail validation."""

    def __init__(self, message: str):
        super().__init__(message, status_code=422)


class SecurityViolationError(DisasterAIError):
    """Raised when path traversal or unsafe file activity is detected."""

    def __init__(self, message: str):
        super().__init__(message, status_code=403)


class ResourceNotFoundError(DisasterAIError):
    """Raised when an assessment or export file does not exist."""

    def __init__(self, message: str):
        super().__init__(message, status_code=404)


class ProcessingError(DisasterAIError):
    """Raised when AI inference or geospatial processing fails."""

    def __init__(self, message: str):
        super().__init__(message, status_code=500)
