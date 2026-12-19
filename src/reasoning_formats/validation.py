"""Validate DRF and CRF documents: the schema, then every semantic rule.

A port of `scripts/validate.py` from the specification repository. Each source
may be a file or a directory (searched recursively for *.yaml, *.yml, and
*.json, skipping hidden paths); every document in a multi-document stream is
checked. Documents are told apart by their `drf_version` / `crf_version`
field, not by their file name. Inside a directory, files that are neither DRF
nor CRF are skipped; a file named explicitly must be a DRF or CRF document.

`context` names further sources that are loaded only so that references can be
resolved - typically the CRF graph your decisions validate against. Problems
inside context documents are not reported.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set, Tuple, Union

import yaml

from . import semantics as _semantics
from ._documents import Document, check_schema, read_source
from ._yaml import load_all
from .report import ADVISORY, ERROR, OFF, WARNING, Finding, Location, ValidationReport
from .schema import pick_kind, validator

__all__ = ["SUFFIXES", "expand", "validate"]

SUFFIXES = {".yaml", ".yml", ".json"}

PathLike = Union[str, "os.PathLike[str]"]
ValidationSource = Union[PathLike, Dict[str, Any], Document]
Overrides = Union[Mapping[str, str], Sequence[str], None]


def expand(paths: Iterable[PathLike]) -> Iterator[Tuple[Path, bool]]:
    """Yield (file, named_explicitly) for every candidate file, in a stable order."""
    seen: Set[Path] = set()
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files = [(p, False) for p in sorted(path.rglob("*"))
                     if p.is_file() and p.suffix in SUFFIXES
                     and not any(part.startswith(".") for part in p.relative_to(path).parts)]
        elif path.is_file():
            files = [(path, True)]
        else:
            raise FileNotFoundError(str(raw))
        for f, explicit in files:
            key = f.resolve()
            if key not in seen:
                seen.add(key)
                yield f, explicit


def _normalise_overrides(overrides: Overrides) -> Dict[str, str]:
    if overrides is None:
        return {}
    if isinstance(overrides, Mapping):
        result = {}
        for rule, level in overrides.items():
            level = str(level).strip().upper()
            if level not in (WARNING, ADVISORY, OFF):
                raise ValueError(f"severity override for {rule!r} must be WARNING, ADVISORY, or OFF, "
                                 f"got {level!r}")
            result[str(rule)] = level
        return result
    return dict(_semantics.parse_overrides(list(overrides)))


class _Run:
    def __init__(self) -> None:
        self.findings: List[Tuple[str, str, List[str], str]] = []
        self.locations: Dict[str, Location] = {}
        self.targets: Set[str] = set()
        self.skipped = 0
        self.drf: List[Tuple[str, Dict[str, Any]]] = []
        self.crf: List[Tuple[str, Dict[str, Any]]] = []
        self._anonymous = 0

    # -- sources ------------------------------------------------------------
    def load_sources(self, sources: Iterable[ValidationSource], is_target: bool) -> int:
        """Load every source; return how many files the path sources expanded to."""
        paths: List[PathLike] = []
        for source in sources:
            if isinstance(source, Document):
                self._anonymous += 1
                name = source.source or f"<document {self._anonymous}>"
                self.add_documents(name, [(source.index or 0, source.data)], explicit=True,
                                   is_target=is_target, single=source.index is None)
            elif isinstance(source, dict):
                self._anonymous += 1
                self.add_documents(f"<document {self._anonymous}>", [(0, source)], explicit=True,
                                   is_target=is_target)
            elif isinstance(source, str) and ("\n" in source or source.lstrip().startswith("{")):
                self._anonymous += 1
                self.load_text(f"<string {self._anonymous}>", read_source(source)[0], True, is_target)
            else:
                paths.append(source)
        files = list(expand(paths))
        for path, explicit in files:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                self.parse_error(str(path), explicit, is_target, str(exc))
                continue
            self.load_text(str(path), text, explicit, is_target)
        return len(files)

    def parse_error(self, name: str, explicit: bool, is_target: bool, message: str) -> None:
        if not explicit:
            self.skipped += 1
        elif is_target:
            self.locations[name] = Location(name)
            self.targets.add(name)
            self.findings.append((ERROR, "parse", [name], message.splitlines()[0]))

    def load_text(self, name: str, text: str, explicit: bool, is_target: bool) -> None:
        try:
            docs = list(load_all(text))
        except yaml.YAMLError as exc:
            self.parse_error(name, explicit, is_target, str(exc))
            return
        present = [(i, d) for i, d in enumerate(docs) if d is not None]
        if not explicit and not any(pick_kind(d) for _, d in present):
            self.skipped += 1
            return
        self.add_documents(name, present, explicit, is_target, single=len(present) == 1)

    def add_documents(self, name: str, present: List[Tuple[int, Any]], explicit: bool,
                      is_target: bool, single: bool = True) -> None:
        for index, doc in present:
            label = name if single else f"{name} [doc {index}]"
            if label in self.locations:
                continue
            self.locations[label] = Location(name, index)
            if is_target:
                self.targets.add(label)
            kind = pick_kind(doc)
            if kind is None:
                if is_target:
                    self.findings.append((ERROR, "schema", [label],
                                          "<root>: neither 'drf_version' nor 'crf_version' is present"))
                continue
            errors = check_schema(doc, label=label, kind=kind)
            if errors:
                if is_target:
                    self.findings.extend((ERROR, "schema", [label], e.message) for e in errors)
                continue
            (self.drf if kind == "drf" else self.crf).append((label, doc))

    # -- semantics ----------------------------------------------------------
    def semantics(self, overrides: Dict[str, str], now: Optional[datetime]) -> None:
        rep = _semantics.run(self.drf, self.crf, validator("crf"), now=now, overrides=overrides)
        for severity, rule, where, message in rep.findings:
            if self.targets & set(where) or where == ("corpus",):
                self.findings.append((severity, rule, list(where), message))

    def report(self, files: int, context_files: int) -> ValidationReport:
        findings = [
            Finding(severity, rule, message, tuple(where),
                    tuple(self.locations.get(w, Location(w)) for w in where))
            for severity, rule, where, message in self.findings
        ]
        return ValidationReport(findings=findings, documents=len(self.targets), files=files - self.skipped,
                                skipped_files=self.skipped, context_files=context_files)


def validate(
    *sources: ValidationSource,
    context: Iterable[ValidationSource] = (),
    overrides: Overrides = None,
    semantics: bool = True,
    now: Optional[datetime] = None,
) -> ValidationReport:
    """Validate documents against the schemas and the semantic rules.

    Each source may be a file or directory path, a YAML/JSON string (any `str`
    containing a newline or starting with `{`), a parsed document `dict`, or
    a `DRFDocument` / `CRFDocument`. `context` takes the same kinds of source;
    its documents are used to resolve references but are not reported on.

    `overrides` changes the severity of non-ERROR rules: a mapping
    `{"rule": "WARNING" | "ADVISORY" | "OFF"}`, or a list of `"rule=LEVEL"`
    strings as the CLI's `--severity` takes. ERROR rules cannot be lowered.
    `now` (an aware datetime) is used only by the forward-looking
    `context_since_expired` advisory; it defaults to the current time.

    Raises FileNotFoundError for a path that does not exist and ValueError
    for a malformed override. Returns a `ValidationReport`; call
    `.ok(strict=...)` for the pass/fail verdict.
    """
    levels = _normalise_overrides(overrides)
    if isinstance(context, (str, os.PathLike, dict, Document)):
        context = [context]  # a single source, not an iterable of them
    run = _Run()
    files = run.load_sources(sources, is_target=True)
    skipped = run.skipped
    context_files = run.load_sources(context, is_target=False)
    run.skipped = skipped
    if semantics:
        run.semantics(levels, now)
    return run.report(files, context_files)
