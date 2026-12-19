"""CRF - Context Reasoning Format.

CRF files are usually multi-document YAML streams, one entity per document:

    >>> from reasoning_formats.crf import load_crf
    >>> for entity in load_crf("context/organization-acme.crf.yaml"):
    ...     print(entity.type, entity.name)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .._documents import Document, Source, load_kind
from ..schema import load_schema

__all__ = ["CRFDocument", "load_crf", "schema"]


def schema() -> Dict[str, Any]:
    """The vendored CRF JSON Schema (a fresh copy)."""
    return load_schema("crf")


def _dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


class CRFDocument(Document):
    """A thin typed view over one CRF document (`.data` is the parsed dict)."""

    kind = "crf"
    version_field = "crf_version"

    @property
    def entity(self) -> Dict[str, Any]:
        return _dict(self.data.get("entity"))

    @property
    def id(self) -> str:
        return str(self.entity.get("id", ""))

    @property
    def type(self) -> str:
        """organization, system, policy, fact, architecture, or capability."""
        return str(self.entity.get("type", ""))

    @property
    def name(self) -> str:
        return str(self.entity.get("name", ""))

    @property
    def description(self) -> Optional[str]:
        return self.entity.get("description")

    @property
    def attributes(self) -> Dict[str, Any]:
        return _dict(self.entity.get("attributes"))

    @property
    def validity(self) -> Dict[str, Any]:
        return _dict(self.entity.get("validity"))

    @property
    def relationships(self) -> List[Dict[str, Any]]:
        value = self.entity.get("relationships")
        return list(value) if isinstance(value, list) else []

    @property
    def supersedes(self) -> Optional[Dict[str, Any]]:
        value = self.entity.get("supersedes")
        return value if isinstance(value, dict) else None

    @property
    def provenance(self) -> Dict[str, Any]:
        return _dict(self.entity.get("provenance"))

    @property
    def tags(self) -> List[str]:
        value = self.entity.get("tags")
        return list(value) if isinstance(value, list) else []


def load_crf(source: Source, *, validate: bool = True) -> List[CRFDocument]:
    """Load every CRF document in a (usually multi-document) YAML stream.

    `source` is a path, a YAML/JSON string, or an open stream. Each document
    is validated independently. Raises `DocumentError` if the input is not
    YAML, is empty, or holds a document that is not CRF; and
    `SchemaValidationError` (with `.findings` for every document) if any
    document is schema-invalid, unless `validate=False`.
    """
    return [CRFDocument(data, source=name, index=index)
            for data, name, index in load_kind(source, "crf", validate)]
