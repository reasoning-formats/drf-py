"""Exceptions raised by reasoning_formats."""

from __future__ import annotations

from typing import TYPE_CHECKING, List, Sequence

if TYPE_CHECKING:
    from .report import Finding

__all__ = [
    "DocumentError",
    "MissingFormatSupport",
    "ReasoningFormatsError",
    "SchemaValidationError",
]


class ReasoningFormatsError(Exception):
    """Base class for every error raised by this package."""


class MissingFormatSupport(ReasoningFormatsError, RuntimeError):
    """jsonschema cannot check `date-time` (rfc3339-validator is missing)."""


class DocumentError(ReasoningFormatsError, ValueError):
    """A stream could not be read as the expected kind of document."""


class SchemaValidationError(DocumentError):
    """A document does not validate against its JSON Schema.

    `findings` holds one `Finding` (rule `schema`, severity ERROR) per schema
    error, in the same form `validate()` reports them.
    """

    def __init__(self, message: str, findings: Sequence[Finding]) -> None:
        super().__init__(message)
        self.findings: List[Finding] = list(findings)
