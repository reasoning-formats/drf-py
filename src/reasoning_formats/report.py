"""Structured validation findings."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

__all__ = [
    "ADVISORY",
    "ERROR",
    "OFF",
    "SEVERITIES",
    "WARNING",
    "Finding",
    "Location",
    "ValidationReport",
]

ERROR, WARNING, ADVISORY, OFF = "ERROR", "WARNING", "ADVISORY", "OFF"
SEVERITIES = (ERROR, WARNING, ADVISORY)
ORDER = {ERROR: 0, WARNING: 1, ADVISORY: 2}


@dataclass(frozen=True)
class Location:
    """Where a finding applies: a file (or label) and a document index in it.

    `document` is the index of the document in its YAML stream (0 for a
    single-document file), or None when the finding is about the file as a
    whole (a parse error), as in the specification's `validate.py`.
    """

    file: str
    document: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {"file": self.file, "document": self.document}


@dataclass(frozen=True)
class Finding:
    """One problem: a schema error, a parse error, or a semantic rule.

    `rule` is `schema`, `parse`, or a rule id from the specification's
    validation-rules.md; `labels` are the human-readable document labels
    (`path` or `path [doc N]`), `locations` the same as structured data.
    """

    severity: str
    rule: str
    message: str
    labels: Tuple[str, ...] = ()
    locations: Tuple[Location, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "severity": self.severity,
            "rule": self.rule,
            "locations": [loc.to_dict() for loc in self.locations],
            "message": self.message,
        }

    def __str__(self) -> str:
        return f"{self.severity:8s} {self.rule:38s} {', '.join(self.labels)}\n         {self.message}"


@dataclass
class ValidationReport:
    """The result of `validate()`.

    `documents` counts the target documents checked; `skipped_files` counts
    files found inside directories that are neither DRF nor CRF.
    """

    findings: List[Finding] = field(default_factory=list)
    documents: int = 0
    files: int = 0
    skipped_files: int = 0
    context_files: int = 0

    def count(self, severity: str) -> int:
        return sum(1 for f in self.findings if f.severity == severity)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == ERROR]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == WARNING]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.severity == ADVISORY]

    def ok(self, strict: bool = False) -> bool:
        """True if there is no ERROR (and, with `strict`, no WARNING)."""
        return not self.errors and not (strict and self.warnings)

    def sorted(self) -> List[Finding]:
        return sorted(self.findings, key=lambda f: (ORDER[f.severity], f.labels, f.rule))

    def to_dict(self, strict: bool = False, quiet: bool = False) -> Dict[str, Any]:
        """The JSON shape printed by `reasoning-formats validate --format json`."""
        findings = [f for f in self.sorted() if not (quiet and f.severity == ADVISORY)]
        return {
            "ok": self.ok(strict),
            "documents": self.documents,
            "skipped_files": self.skipped_files,
            "counts": {
                "error": self.count(ERROR),
                "warning": self.count(WARNING),
                "advisory": self.count(ADVISORY),
            },
            "findings": [f.to_dict() for f in findings],
        }
