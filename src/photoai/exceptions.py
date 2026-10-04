"""Custom exceptions for Photo AI Editor."""

from __future__ import annotations


class PhotoAIError(Exception):
    """Base error for the package."""


class DuplicateOpError(PhotoAIError):
    """Raised when registering an op name that already exists."""


class UnknownOpError(PhotoAIError):
    """Raised when an op name is not in the registry."""


class UnknownParamError(PhotoAIError):
    """Raised when a step includes a param not declared by the op."""
