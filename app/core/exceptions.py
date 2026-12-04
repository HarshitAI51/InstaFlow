"""Domain exceptions for InstaFlow."""


class InstaFlowException(Exception):
    """Base exception for all domain errors."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class VideoNotFoundError(InstaFlowException):
    def __init__(self, identifier: str):
        super().__init__(f"Video source not found: {identifier}", status_code=404)


class MediaValidationError(InstaFlowException):
    def __init__(self, reason: str):
        super().__init__(f"Media validation failed: {reason}", status_code=422)


class InvalidCSVFormatError(InstaFlowException):
    def __init__(self, details: str):
        super().__init__(f"Invalid CSV structure: {details}", status_code=422)


class StorageError(InstaFlowException):
    def __init__(self, reason: str):
        super().__init__(f"Media storage failure: {reason}", status_code=502)


class InstagramAuthError(InstaFlowException):
    def __init__(self, reason: str):
        super().__init__(f"Instagram authentication error: {reason}", status_code=401)


class InstagramPublishError(InstaFlowException):
    def __init__(self, reason: str, uncertain: bool = False):
        super().__init__(f"Instagram publishing failed: {reason}", status_code=502)
        self.uncertain = uncertain
