"""Custom application exceptions for safe error handling."""


class DisasterAIError(Exception):
    """Base exception for domain and operational errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class ValidationError(DisasterAIError):
    """Raised when user input, metadata, or file uploads fail checks."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=422)


class ProcessingError(DisasterAIError):
    """Raised when vision, geospatial, or orchestration processing fails."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message=message, status_code=status_code)
