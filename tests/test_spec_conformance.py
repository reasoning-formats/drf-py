"""The library against the specification repository's own corpus and fixtures.

These mirror the spec repository's CI scripts: validate-examples.py,
test-schemas.py, validate-semantics.py, and test-semantics.py.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import ROOT, file_id, spec_files
from reasoning_formats import (
    ERROR,
    WARNING,
    CRFDocument,
    DRFDocument,
    SchemaValidationError,
    load_crf,
    load_drf,
    validate,
)
from reasoning_formats import semantics as sem
from reasoning_formats._yaml import load_all
from reasoning_formats.schema import load_schema, pick_kind

EXAMPLES = spec_files("drf/examples/*.yaml", "crf/examples/*.yaml", "integration/examples/*.yaml")
VALID = spec_files("tests/valid/*.yaml", "tests/valid/*.json")
INVALID = spec_files("tests/invalid/*.yaml")
SEMANTIC = spec_files("tests/semantic/*.yaml")


def _kinds(path: Path) -> set:
    with open(path, encoding="utf-8") as f:
        return {pick_kind(d) for d in load_all(f) if d is not None}


def _load(path: Path) -> list:
    """Load a file with the typed loaders, whichever kind it holds."""
    kinds = _kinds(path)
    if kinds == {"drf"}:
        return [load_drf(path)]
    if kinds == {"crf"}:
        return load_crf(path)
    pytest.fail(f"{path}: expected one kind of document, got {kinds}")


def _touch_every_property(doc) -> None:
    """The wrappers must read any schema-valid document without raising."""
    for name in dir(type(doc)):
        if isinstance(getattr(type(doc), name, None), property):
            getattr(doc, name)
    assert doc.to_dict() == doc.data
    assert json.loads(doc.to_json()) == doc.data
    assert next(iter(load_all(doc.to_yaml()))) == doc.data


# -- schemas -----------------------------------------------------------------

def test_vendored_schemas_match_the_spec(spec_dir):
    for kind in ("drf", "crf"):
        published = json.loads((spec_dir / f"{kind}/schema/{kind}-schema.json").read_text(encoding="utf-8"))
        assert load_schema(kind) == published, f"{kind} schema drifted; run scripts/sync_schemas.py"
    result = subprocess.run([sys.executable, str(ROOT / "scripts/sync_schemas.py"), str(spec_dir), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_shared_vocabularies_in_sync():
    """The semantic port's relationship tables match the vendored schemas (test-schemas.py)."""
    drf, crf = load_schema("drf"), load_schema("crf")
    cv = drf["properties"]["context_validation"]["properties"]
    reference = set(crf["properties"]["entity"]["properties"]["type"]["enum"])
    assert set(cv["context_refs"]["items"]["properties"]["context_type"]["enum"]) == reference
    assert set(cv["context_outputs"]["items"]["properties"]["entity_type"]["enum"]) == reference
    crf_rel = crf["properties"]["entity"]["properties"]["relationships"]["items"]["properties"]["type"]["enum"]
    assert set(crf_rel) == set(sem.INVERSE)
    drf_rel = drf["properties"]["decision"]["properties"]["related_decisions"]["items"]["properties"]
    assert set(drf_rel["relationship"]["enum"]) == set(sem.DECISION_EDGES) | {"related_to", "conflicts_with"}


def test_every_semantic_rule_is_ported(spec_dir):
    text = (spec_dir / "drf/spec/validation-rules.md").read_text(encoding="utf-8")
    documented = set(re.findall(r"^RULE: ([a-z_]+) +\(semantic\)", text, re.M))
    assert documented, "no (semantic) rules found in validation-rules.md"
    assert documented == set(sem.RULES), (
        f"not ported: {sorted(documented - set(sem.RULES))}; "
        f"not in the spec: {sorted(set(sem.RULES) - documented)}")


# -- examples and valid fixtures ------------------------------------------------

@pytest.mark.parametrize("path", EXAMPLES + VALID, ids=file_id)
def test_document_loads_and_validates(path):
    docs = _load(path)
    assert docs
    for doc in docs:
        assert isinstance(doc, (DRFDocument, CRFDocument))
        assert doc.version.startswith("0.4.")
        assert doc.id and doc.schema_errors() == []
        _touch_every_property(doc)


def test_example_corpus_is_clean(example_dirs):
    """validate-semantics.py --strict / validate.py ... --strict over the examples."""
    report = validate(*example_dirs)
    assert report.documents == 22
    assert report.ok(strict=True), "\n".join(str(f) for f in report.findings if f.severity != "ADVISORY")


@pytest.mark.parametrize("path", VALID, ids=file_id)
def test_valid_fixture_has_no_error_or_warning(path, example_dirs):
    report = validate(path, context=example_dirs)
    serious = [str(f) for f in report.findings if f.severity in (ERROR, WARNING)]
    assert not serious, "\n".join(serious)


# -- invalid fixtures -----------------------------------------------------------

@pytest.mark.parametrize("path", INVALID, ids=file_id)
def test_invalid_fixture_is_rejected(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# expect:") and lines[1].startswith("# path:")
    expected, expected_path = lines[0][len("# expect:"):].strip(), lines[1][len("# path:"):].strip()

    report = validate(path, semantics=False)
    assert not report.ok()
    got = [f.message.split(": ", 1) for f in report.findings if f.rule == "schema"]
    assert any(p == expected_path and expected in m for p, m in got), got

    loader = load_drf if "drf_version" in path.read_text(encoding="utf-8") else load_crf
    with pytest.raises(SchemaValidationError) as info:
        loader(path)
    assert info.value.findings


# -- semantic fixtures --------------------------------------------------------

def _expected_rules(path: Path) -> list:
    marker = "# expect-rule:"
    return [tuple(line[len(marker):].split()) for line in path.read_text(encoding="utf-8").splitlines()
            if line.startswith(marker)]


@pytest.mark.parametrize("path", SEMANTIC, ids=file_id)
def test_semantic_fixture_produces_its_findings(path, example_dirs):
    expected = _expected_rules(path)
    assert expected, f"{path} has no '# expect-rule:' line"
    for rule, severity in expected:
        assert sem.RULES.get(rule) == severity, f"{rule}: default severity is {sem.RULES.get(rule)}"

    report = validate(path, context=example_dirs)
    assert not [f for f in report.findings if f.rule in ("schema", "parse")], "fixture must be schema-valid"
    found = {(f.rule, f.severity) for f in report.findings}
    missing = [e for e in expected if e not in found]
    assert not missing, f"missing {missing}; got {sorted(found)}"


# -- parity with the reference validator -----------------------------------------

PARITY_RUNS = {
    "examples": (["drf/examples", "crf/examples", "integration/examples"], []),
    "semantic": (["tests/semantic"], ["--context", "drf/examples", "--context", "crf/examples"]),
    "valid": (["tests/valid", "drf/examples", "crf/examples", "integration/examples"], []),
    "invalid": (["tests/invalid"], []),
}


@pytest.mark.skipif(sys.version_info < (3, 10), reason="the spec's scripts need Python 3.10+")
@pytest.mark.parametrize("name", sorted(PARITY_RUNS))
def test_same_findings_as_the_reference_validator(name, spec_dir):
    """scripts/validate.py --format json and this library agree, message for message."""
    paths, extra = PARITY_RUNS[name]
    args = [*paths, *extra, "--format", "json"]
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"}
    reference = subprocess.run([sys.executable, "scripts/validate.py", *args], cwd=spec_dir,
                               capture_output=True, text=True, env=env)
    ours = subprocess.run([sys.executable, "-m", "reasoning_formats.cli", "validate", *args], cwd=spec_dir,
                          capture_output=True, text=True, env=env)
    assert reference.stderr == "" and ours.stderr == "", reference.stderr + ours.stderr
    expected, actual = json.loads(reference.stdout), json.loads(ours.stdout)
    for key in ("ok", "documents", "skipped_files", "counts"):
        assert actual[key] == expected[key], key

    def key(f):
        return json.dumps(f, sort_keys=True)

    assert sorted(map(key, actual["findings"])) == sorted(map(key, expected["findings"]))
