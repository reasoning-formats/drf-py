"""reasoning-formats: load and validate DRF and CRF documents.

DRF (Decision Reasoning Format) records a decision with its reasoning; CRF
(Context Reasoning Format) records the organisational context decisions are
validated against. The specifications live at
https://github.com/reasoning-formats/reasoning-formats.

    >>> from reasoning_formats import load_drf, load_crf, validate
    >>> decision = load_drf("decisions/database-selection.drf.yaml")
    >>> entities = load_crf("context/organization-acme.crf.yaml")
    >>> report = validate("decisions/", context=["context/"])
    >>> report.ok(strict=True)

The package version tracks the specification's major.minor: 0.4.x
implements DRF/CRF 0.4.
"""

__version__ = "0.4.0"
SPEC_VERSION = "0.4.0"

from ._documents import check_schema  # noqa: E402
from .crf import CRFDocument, load_crf  # noqa: E402
from .drf import DRFDocument, load_drf  # noqa: E402
from .errors import (  # noqa: E402
    DocumentError,
    MissingFormatSupport,
    ReasoningFormatsError,
    SchemaValidationError,
)
from .report import (  # noqa: E402
    ADVISORY,
    ERROR,
    OFF,
    SEVERITIES,
    WARNING,
    Finding,
    Location,
    ValidationReport,
)
from .schema import load_schema  # noqa: E402
from .validation import validate  # noqa: E402

__all__ = [
    "ADVISORY",
    "ERROR",
    "OFF",
    "SEVERITIES",
    "SPEC_VERSION",
    "WARNING",
    "CRFDocument",
    "DRFDocument",
    "DocumentError",
    "Finding",
    "Location",
    "MissingFormatSupport",
    "ReasoningFormatsError",
    "SchemaValidationError",
    "ValidationReport",
    "__version__",
    "check_schema",
    "load_crf",
    "load_drf",
    "load_schema",
    "validate",
]
