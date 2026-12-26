"""Custom exceptions for Chiaro."""


class PhotoAIError(Exception):
    """Base error for the package."""


class DuplicateOpError(PhotoAIError):
    """Raised when registering an op name that already exists."""


class UnknownOpError(PhotoAIError):
    """Raised when an op name is not in the registry."""


class UnknownParamError(PhotoAIError):
    """Raised when a step includes a param not declared by the op."""


class SidecarError(PhotoAIError):
    """Raised when a recipe sidecar file cannot be read, validated or written."""
