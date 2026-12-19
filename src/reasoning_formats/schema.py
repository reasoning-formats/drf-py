"""The vendored DRF and CRF JSON Schemas, and validators built from them.

The schemas in `reasoning_formats/schemas/` are byte-for-byte copies of the
ones published by the specification repository; they are the single source of
truth for what a valid document looks like. Nothing in this package rejects a
document the schemas accept.

`jsonschema` checks the `date-time` format only when `rfc3339-validator` is
installed; without it every timestamp assertion would be skipped in silence.
`format_checker()` therefore refuses to run without it, as the specification
repository's tooling does.
"""

from __future__ import annotations

import json
from functools import cache
from importlib import resources
from typing import Any, Dict, Optional

from jsonschema import Draft7Validator, FormatChecker

from .errors import MissingFormatSupport

__all__ = [
    "KINDS",
    "SCHEMA_FILES",
    "format_checker",
    "load_schema",
    "pick_kind",
    "validator",
]

KINDS = ("drf", "crf")
SCHEMA_FILES = {"drf": "drf-schema.json", "crf": "crf-schema.json"}
REQUIRED_FORMATS = ("date-time", "date", "uuid", "email")


def format_checker() -> FormatChecker:
    """Return a FormatChecker, refusing if date-time support is absent."""
    checker = FormatChecker()
    missing = [f for f in REQUIRED_FORMATS if f not in checker.checkers]
    if missing:
        raise MissingFormatSupport(
            "the installed jsonschema cannot check these formats: "
            f"{', '.join(missing)}; timestamps would be silently accepted. "
            "Install rfc3339-validator (a dependency of reasoning-formats)."
        )
    return checker


@cache
def _schema_text(kind: str) -> str:
    if kind not in SCHEMA_FILES:
        raise ValueError(f"unknown document kind {kind!r}; expected 'drf' or 'crf'")
    ref = resources.files("reasoning_formats") / "schemas" / SCHEMA_FILES[kind]
    return ref.read_text(encoding="utf-8")


def load_schema(kind: str) -> Dict[str, Any]:
    """Return a fresh copy of the vendored JSON Schema for `kind` ('drf' or 'crf')."""
    result: Dict[str, Any] = json.loads(_schema_text(kind))
    return result


@cache
def validator(kind: str) -> Draft7Validator:
    """Return the (cached) draft-07 validator for `kind`, with format checking."""
    schema = load_schema(kind)
    Draft7Validator.check_schema(schema)
    return Draft7Validator(schema, format_checker=format_checker())


def pick_kind(doc: Any) -> Optional[str]:
    """Return 'drf', 'crf', or None for a parsed document."""
    if not isinstance(doc, dict):
        return None
    if "drf_version" in doc:
        return "drf"
    if "crf_version" in doc:
        return "crf"
    return None
