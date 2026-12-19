"""Document wrappers and loaders shared by the drf and crf subpackages.

A wrapper is a thin, typed view over the validated `dict` a document parses
to. It never re-validates and never rejects anything: the JSON Schema is the
single source of truth, and every property reads with `.get()` so that any
schema-valid document can be wrapped. The full document is always available
as `.data`.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import IO, Any, Dict, List, Optional, Tuple, Union

import yaml

from ._yaml import load_all
from .errors import DocumentError, SchemaValidationError
from .report import ERROR, Finding, Location
from .schema import pick_kind, validator

Source = Union[str, "os.PathLike[str]", IO[str], IO[bytes]]


class Document:
    """Common base of `DRFDocument` and `CRFDocument`."""

    kind: str = ""
    version_field: str = ""

    def __init__(self, data: Dict[str, Any], source: Optional[str] = None,
                 index: Optional[int] = None) -> None:
        self.data: Dict[str, Any] = data
        self.source = source
        self.index = index

    @property
    def version(self) -> str:
        """The document's `drf_version` / `crf_version`."""
        return str(self.data.get(self.version_field, ""))

    @property
    def label(self) -> str:
        """`file` or `file [doc N]`, the form findings use."""
        base = self.source or "<string>"
        return base if self.index is None else f"{base} [doc {self.index}]"

    def schema_errors(self) -> List[Finding]:
        """Validate `.data` against the vendored schema; [] if valid."""
        return check_schema(self.data, label=self.label, kind=self.kind)

    def to_dict(self) -> Dict[str, Any]:
        """A deep copy of the underlying data."""
        return copy.deepcopy(self.data)

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("indent", 2)
        kwargs.setdefault("ensure_ascii", False)
        return json.dumps(self.data, **kwargs)

    def to_yaml(self) -> str:
        """Serialise as YAML. Strings that YAML 1.1 would mistype are quoted."""
        return str(yaml.safe_dump(self.data, sort_keys=False, allow_unicode=True, width=100))

    def __eq__(self, other: object) -> bool:
        return type(other) is type(self) and other.data == self.data  # type: ignore[attr-defined]

    def __hash__(self) -> int:  # documents are mutable views
        return id(self)

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.label}>"


def check_schema(data: Any, label: str = "<document>", kind: Optional[str] = None,
                 location: Optional[Location] = None) -> List[Finding]:
    """Validate one parsed document against its schema.

    The kind is taken from `drf_version` / `crf_version` unless given. Returns
    a list of ERROR findings with rule `schema` (empty when valid), with the
    same messages as the specification repository's `validate.py`.
    """
    where = location or Location(label)
    kind = kind or pick_kind(data)
    if kind is None:
        return [Finding(ERROR, "schema", "<root>: neither 'drf_version' nor 'crf_version' is present",
                        (label,), (where,))]
    errors = sorted(validator(kind).iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path])
    return [
        Finding(ERROR, "schema", f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}",
                (label,), (where,))
        for e in errors
    ]


def read_source(source: Source) -> Tuple[str, Optional[str]]:
    """Return (text, file label or None) for a path, a YAML/JSON string, or a stream.

    A `str` is read as document text if it contains a newline or starts with
    `{`; otherwise it is a file path.
    """
    if hasattr(source, "read"):
        raw = source.read()  # type: ignore[union-attr]
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        return text, getattr(source, "name", None)
    if isinstance(source, str) and ("\n" in source or source.lstrip().startswith("{")):
        return source, None
    path = Path(source)  # type: ignore[arg-type]
    return path.read_text(encoding="utf-8"), str(path)


def parse_documents(source: Source) -> Tuple[List[Tuple[int, Any]], Optional[str]]:
    """Parse a stream; return ([(index, doc)] for non-empty documents, file label)."""
    text, name = read_source(source)
    try:
        docs = list(load_all(text))
    except yaml.YAMLError as exc:
        raise DocumentError(f"{name or '<string>'}: not valid YAML: {str(exc).splitlines()[0]}") from exc
    return [(i, d) for i, d in enumerate(docs) if d is not None], name


def load_kind(source: Source, kind: str, validate: bool) -> List[Tuple[Dict[str, Any], Optional[str],
                                                                          Optional[int]]]:
    docs, name = parse_documents(source)
    if not docs:
        raise DocumentError(f"{name or '<string>'}: contains no document")
    several = len(docs) > 1
    findings: List[Finding] = []
    result = []
    for index, doc in docs:
        label = f"{name or '<string>'} [doc {index}]" if several else (name or "<string>")
        found = pick_kind(doc)
        if found != kind:
            what = f"a {found.upper()} document" if found else "neither DRF nor CRF"
            raise DocumentError(f"{label}: expected a {kind.upper()} document, found {what}")
        if validate:
            findings += check_schema(doc, label=label, kind=kind,
                                     location=Location(name or "<string>", index if several else None))
        result.append((doc, name, index if several else None))
    if findings:
        detail = "\n".join(f"  {f.labels[0]}: {f.message}" for f in findings[:10])
        more = f"\n  ... and {len(findings) - 10} more" if len(findings) > 10 else ""
        raise SchemaValidationError(
            f"{len(findings)} schema error(s):\n{detail}{more}", findings)
    return result
