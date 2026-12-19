"""DRF - Decision Reasoning Format.

    >>> from reasoning_formats.drf import load_drf
    >>> doc = load_drf("decisions/database-selection.drf.yaml")
    >>> doc.title, doc.status, doc.outcome
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .._documents import Document, Source, load_kind
from ..errors import DocumentError
from ..schema import load_schema

__all__ = ["DRFDocument", "load_drf", "schema"]


def schema() -> Dict[str, Any]:
    """The vendored DRF JSON Schema (a fresh copy)."""
    return load_schema("drf")


def _list(value: Any) -> List[Any]:
    return list(value) if isinstance(value, list) else []


def _dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


class DRFDocument(Document):
    """A thin typed view over a DRF document (`.data` is the parsed dict)."""

    kind = "drf"
    version_field = "drf_version"

    # decision ---------------------------------------------------------------
    @property
    def decision(self) -> Dict[str, Any]:
        return _dict(self.data.get("decision"))

    @property
    def id(self) -> str:
        return str(self.decision.get("id", ""))

    @property
    def title(self) -> str:
        return str(self.decision.get("title", ""))

    @property
    def intent(self) -> str:
        return str(self.decision.get("intent", ""))

    @property
    def domain(self) -> Optional[str]:
        return self.decision.get("domain")

    @property
    def related_decisions(self) -> List[Dict[str, Any]]:
        return _list(self.decision.get("related_decisions"))

    # context ----------------------------------------------------------------
    @property
    def context(self) -> Dict[str, Any]:
        return _dict(self.data.get("context"))

    @property
    def constraints(self) -> List[Dict[str, Any]]:
        return _list(self.context.get("constraints"))

    @property
    def objectives(self) -> List[Dict[str, Any]]:
        return _list(self.context.get("objectives"))

    # cognitive state --------------------------------------------------------
    @property
    def cognitive_state(self) -> Dict[str, Any]:
        return _dict(self.data.get("cognitive_state"))

    @property
    def phase(self) -> str:
        return str(self.cognitive_state.get("phase", ""))

    @property
    def confidence(self) -> Optional[float]:
        return self.cognitive_state.get("confidence")

    # reasoning --------------------------------------------------------------
    @property
    def patterns_applied(self) -> List[str]:
        return _list(_dict(self.data.get("reasoning")).get("patterns_applied"))

    @property
    def interventions(self) -> List[Dict[str, Any]]:
        return _list(self.data.get("interventions"))

    @property
    def assumptions(self) -> List[Dict[str, Any]]:
        return _list(self.data.get("assumptions"))

    @property
    def unresolved_tensions(self) -> List[Dict[str, Any]]:
        return _list(self.data.get("unresolved_tensions"))

    # synthesis --------------------------------------------------------------
    @property
    def synthesis(self) -> Optional[Dict[str, Any]]:
        """None for a draft that has not reached synthesis yet."""
        value = self.data.get("synthesis")
        return value if isinstance(value, dict) else None

    @property
    def outcome(self) -> Optional[str]:
        """`synthesis.decision`, or None if there is no synthesis yet."""
        return (self.synthesis or {}).get("decision")

    @property
    def rationale(self) -> Optional[str]:
        return (self.synthesis or {}).get("rationale")

    @property
    def alternatives(self) -> List[Dict[str, Any]]:
        return _list((self.synthesis or {}).get("alternatives"))

    # context validation -----------------------------------------------------
    @property
    def context_validation(self) -> Dict[str, Any]:
        return _dict(self.data.get("context_validation"))

    @property
    def context_refs(self) -> List[Dict[str, Any]]:
        return _list(self.context_validation.get("context_refs"))

    @property
    def context_outputs(self) -> List[Dict[str, Any]]:
        return _list(self.context_validation.get("context_outputs"))

    # meta -------------------------------------------------------------------
    @property
    def meta(self) -> Dict[str, Any]:
        return _dict(self.data.get("meta"))

    @property
    def status(self) -> str:
        return str(self.meta.get("status", ""))

    @property
    def created_at(self) -> Optional[str]:
        return self.meta.get("created_at")

    @property
    def updated_at(self) -> Optional[str]:
        return self.meta.get("updated_at")

    @property
    def decided_at(self) -> Optional[str]:
        return self.meta.get("decided_at")

    @property
    def actors(self) -> List[Dict[str, Any]]:
        return _list(self.meta.get("actors"))

    @property
    def tags(self) -> List[str]:
        return _list(self.meta.get("tags"))


def load_drf(source: Source, *, validate: bool = True) -> DRFDocument:
    """Load one DRF document from a path, a YAML/JSON string, or an open stream.

    Raises `DocumentError` if the input is not YAML, holds no document or more
    than one, or is not a DRF document; `SchemaValidationError` (with
    `.findings`) if it does not validate against the schema, unless
    `validate=False`. Semantic rules are not run: use `validate()` for those.
    """
    loaded = load_kind(source, "drf", validate)
    if len(loaded) != 1:
        raise DocumentError(f"{loaded[0][1] or '<string>'}: expected one DRF document, "
                            f"found {len(loaded)}")
    data, name, _ = loaded[0]
    return DRFDocument(data, source=name)
