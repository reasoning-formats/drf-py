"""Self-contained tests of the public API (no specification checkout needed)."""

from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import pytest

import reasoning_formats as rf
from reasoning_formats import (
    ADVISORY,
    ERROR,
    CRFDocument,
    DocumentError,
    DRFDocument,
    MissingFormatSupport,
    SchemaValidationError,
    check_schema,
    load_crf,
    load_drf,
    validate,
)
from reasoning_formats import schema as schema_module
from reasoning_formats._yaml import load_all
from reasoning_formats.cli import main
from reasoning_formats.semantics import RULES, ts

DECISION_ID = "0f6c7e52-3a7b-4c1e-9a3e-1b2c3d4e5f60"
ENTITY_ID = "7d1e2f30-4a5b-4c6d-8e9f-0a1b2c3d4e5f"
OTHER_ENTITY_ID = "7d1e2f30-4a5b-4c6d-8e9f-0a1b2c3d4e60"

DRAFT = f"""\
drf_version: "0.4.0"
decision:
  id: "{DECISION_ID}"
  title: "Pick a queue"
  intent: "Choose a message queue for order events"
context:
  constraints: []
  objectives: []
cognitive_state:
  phase: "exploration"
  confidence: 40
reasoning:
  patterns_applied: ["counterfactual"]
context_validation:
  validated_at: "2025-03-01T10:00:00Z"
  context_refs:
    - context_id: "{ENTITY_ID}"
      context_type: "policy"
      context_name: "Message retention"
      validation_status: "satisfied"
meta:
  created_at: "2025-03-01T09:00:00Z"
  status: "draft"
"""

CRF_STREAM = f"""\
crf_version: "0.4.0"
entity:
  id: "{ENTITY_ID}"
  type: "policy"
  name: "Message retention"
  relationships:
    - type: "related_to"
      target_id: "{OTHER_ENTITY_ID}"
  provenance:
    source: "manual"
    created_at: "2025-01-01T00:00:00Z"
---
crf_version: "0.4.0"
entity:
  id: "{OTHER_ENTITY_ID}"
  type: "fact"
  name: "Retention today"
  relationships:
    - type: "related_to"
      target_id: "{ENTITY_ID}"
  provenance:
    source: "manual"
    created_at: "2025-01-01T00:00:00Z"
"""


@pytest.fixture
def files(tmp_path):
    (tmp_path / "decisions").mkdir()
    (tmp_path / "context").mkdir()
    drf = tmp_path / "decisions" / "queue.drf.yaml"
    crf = tmp_path / "context" / "acme.crf.yaml"
    drf.write_text(DRAFT, encoding="utf-8")
    crf.write_text(CRF_STREAM, encoding="utf-8")
    (tmp_path / "decisions" / "notes.yaml").write_text("just: notes\n", encoding="utf-8")
    return drf, crf


def test_version_tracks_the_spec():
    assert rf.__version__.split(".")[:2] == rf.SPEC_VERSION.split(".")[:2] == ["0", "4"]


# -- YAML 1.2 ------------------------------------------------------------------

def test_yaml_is_read_under_the_1_2_core_schema():
    doc = next(iter(load_all("a: yes\nb: on\nc: 2025-01-01T00:00:00Z\nd: true\ne: ~\nf: 0o17\ng: 012\nh: 1_000\n")))
    assert doc == {"a": "yes", "b": "on", "c": "2025-01-01T00:00:00Z", "d": True, "e": None,
                   "f": 15, "g": 12, "h": "1_000"}


def test_unquoted_timestamp_stays_a_string():
    doc = load_drf(DRAFT.replace('"2025-03-01T09:00:00Z"', "2025-03-01T09:00:00Z"))
    assert doc.created_at == "2025-03-01T09:00:00Z"


# -- load_drf -------------------------------------------------------------------

def test_load_drf_from_path_string_and_stream(files):
    drf, _ = files
    for source in (drf, str(drf), DRAFT, io.StringIO(DRAFT), io.BytesIO(DRAFT.encode())):
        doc = load_drf(source)
        assert isinstance(doc, DRFDocument)
        assert (doc.id, doc.title, doc.status, doc.phase, doc.confidence) == (
            DECISION_ID, "Pick a queue", "draft", "exploration", 40)
        assert doc.synthesis is None and doc.outcome is None and doc.alternatives == []
        assert doc.patterns_applied == ["counterfactual"]
        assert doc.context_refs[0]["context_id"] == ENTITY_ID
    assert load_drf(drf).source == str(drf)
    assert load_drf(DRAFT).label == "<string>"


def test_load_drf_accepts_json():
    data = next(iter(load_all(DRAFT)))
    assert load_drf(json.dumps(data)).data == data


def test_load_drf_rejects_schema_errors_with_findings():
    with pytest.raises(SchemaValidationError) as info:
        load_drf(DRAFT.replace('status: "draft"', 'status: "approved"'))
    assert [f.message for f in info.value.findings] == ["<root>: 'synthesis' is a required property"]
    assert all(f.severity == ERROR and f.rule == "schema" for f in info.value.findings)
    assert isinstance(info.value, ValueError)


def test_load_drf_without_validation():
    doc = load_drf(DRAFT.replace("  confidence: 40\n", ""), validate=False)
    assert doc.confidence is None
    assert doc.schema_errors()[0].message == "cognitive_state: 'confidence' is a required property"


@pytest.mark.parametrize("text, message", [
    (CRF_STREAM, "expected a DRF document"),
    (DRAFT + "---\n" + DRAFT, "expected one DRF document"),
    ("a: [\n", "not valid YAML"),
    ("---\n...\n", "contains no document"),
    ("- 1\n- 2\n", "neither DRF nor CRF"),
])
def test_load_drf_document_errors(text, message):
    with pytest.raises(DocumentError, match=message):
        load_drf(text)


def test_load_drf_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_drf(tmp_path / "missing.yaml")


# -- load_crf -------------------------------------------------------------------

def test_load_crf_returns_every_document_in_the_stream(files):
    _, crf = files
    entities = load_crf(crf)
    assert [type(e) for e in entities] == [CRFDocument, CRFDocument]
    assert [(e.type, e.name, e.index) for e in entities] == [
        ("policy", "Message retention", 0), ("fact", "Retention today", 1)]
    assert entities[0].label == f"{crf} [doc 0]"
    assert entities[0].provenance["source"] == "manual"
    assert entities[0].attributes == {} and entities[0].supersedes is None
    assert load_crf(CRF_STREAM.split("---\n")[1])[0].index is None


def test_load_crf_reports_errors_in_every_document():
    with pytest.raises(SchemaValidationError) as info:
        load_crf(CRF_STREAM.replace('source: "manual"', 'source: ""'))
    assert [f.locations[0].document for f in info.value.findings] == [0, 1]


def test_check_schema_directly():
    assert check_schema(next(iter(load_all(DRAFT)))) == []
    assert check_schema({"x": 1})[0].message.startswith("<root>: neither")


# -- validate -------------------------------------------------------------------

def test_validate_paths_with_context(files, tmp_path):
    drf, crf = files
    alone = validate(drf)
    assert alone.ok() and not alone.ok(strict=True)
    assert [f.rule for f in alone.findings] == ["context_ref_resolves"]

    report = validate(tmp_path / "decisions", context=[tmp_path / "context"])
    assert report.ok(strict=True)
    assert (report.documents, report.files, report.skipped_files, report.context_files) == (1, 1, 1, 1)
    assert report.findings == []
    assert validate(drf, context=tmp_path / "context").ok(strict=True)
    assert validate(drf, context=str(crf)).ok(strict=True)


def test_validate_reports_semantic_errors_with_locations(tmp_path):
    path = tmp_path / "pair.yaml"
    path.write_text(DRAFT + "---\n" + DRAFT, encoding="utf-8")
    report = validate(path)
    unique = [f for f in report.findings if f.rule == "unique_decision_id"]
    assert len(unique) == 1 and unique[0].severity == ERROR
    assert [loc.to_dict() for loc in unique[0].locations] == [
        {"file": str(path), "document": 0}, {"file": str(path), "document": 1}]
    assert not report.ok()


def test_validate_documents_and_dicts():
    entities = load_crf(CRF_STREAM)
    report = validate(load_drf(DRAFT), context=entities)
    assert report.ok(strict=True)
    assert validate(next(iter(load_all(DRAFT))), *[e.data for e in entities]).ok(strict=True)


def test_validate_schema_error_and_parse_error(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("a: [\n", encoding="utf-8")
    report = validate(bad, DRAFT.replace("  confidence: 40\n", ""))
    assert {(f.rule, f.severity) for f in report.findings} == {("parse", ERROR), ("schema", ERROR)}


def test_validate_missing_path():
    with pytest.raises(FileNotFoundError):
        validate("does-not-exist.yaml")


def test_severity_overrides():
    data = next(iter(load_all(DRAFT)))
    assert validate(data, overrides={"context_ref_resolves": "OFF"}).findings == []
    assert validate(data, overrides=["context_ref_resolves=advisory"]).findings[0].severity == ADVISORY
    with pytest.raises(ValueError):
        validate(data, overrides=["context_ref_resolves=ERROR"])
    with pytest.raises(ValueError):
        validate(data, overrides={"context_ref_resolves": "LOUD"})


def test_error_rules_cannot_be_lowered(tmp_path):
    report = validate(DRAFT, DRAFT, overrides={"unique_decision_id": "OFF"})
    assert any(f.rule == "unique_decision_id" and f.severity == ERROR for f in report.findings)


def test_context_since_expired_uses_now():
    expiring = CRF_STREAM.replace('  type: "policy"\n', '  type: "policy"\n  validity:\n'
                                  '    valid_until: "2025-06-01T00:00:00Z"\n')
    before = datetime(2025, 5, 1, tzinfo=timezone.utc)
    after = datetime(2025, 7, 1, tzinfo=timezone.utc)
    assert validate(DRAFT, context=[expiring], now=before).findings == []
    assert [f.rule for f in validate(DRAFT, context=[expiring], now=after).findings] == ["context_since_expired"]


def test_rules_table():
    assert len(RULES) == 53 and set(RULES.values()) == {"ERROR", "WARNING", "ADVISORY"}


@pytest.mark.parametrize("value, expected", [
    ("2024-01-15t10:00:00z", datetime(2024, 1, 15, 10, tzinfo=timezone.utc)),
    ("2024-06-30T23:59:60Z", datetime(2024, 6, 30, 23, 59, 59, tzinfo=timezone.utc)),
    ("2024-01-15T10:00:00.1234567+00:00", datetime(2024, 1, 15, 10, 0, 0, 123456, tzinfo=timezone.utc)),
    ("2024-01-15", datetime(2024, 1, 15, tzinfo=timezone.utc)),
    ("2024-02-30T00:00:00Z", None),
    ("soon", None),
])
def test_timestamp_parsing_is_rfc3339_on_every_python(value, expected):
    assert ts(value) == expected


def test_refuses_to_run_without_date_time_support(monkeypatch):
    class NoDateTime(schema_module.FormatChecker):
        def __init__(self):
            super().__init__()
            self.checkers = {k: v for k, v in self.checkers.items() if k != "date-time"}

    monkeypatch.setattr(schema_module, "FormatChecker", NoDateTime)
    schema_module.validator.cache_clear()
    try:
        with pytest.raises(MissingFormatSupport, match="date-time"):
            load_drf(DRAFT)
    finally:
        monkeypatch.undo()
        schema_module.validator.cache_clear()


def test_date_time_is_actually_checked():
    with pytest.raises(SchemaValidationError, match="is not a 'date-time'"):
        load_drf(DRAFT.replace('"2025-03-01T09:00:00Z"', '"yesterday"'))


# -- CLI ------------------------------------------------------------------------

def test_cli_text(files, tmp_path, capsys):
    assert main(["validate", str(tmp_path / "decisions"), "--context", str(tmp_path / "context")]) == 0
    out = capsys.readouterr().out
    assert "Checked 1 document(s) in 1 file(s) against 1 context file(s): 0 error(s)" in out


def test_cli_strict_and_json(files, capsys):
    drf, _ = files
    assert main(["validate", str(drf)]) == 0
    capsys.readouterr()
    assert main(["validate", str(drf), "--strict", "--format", "json"]) == 1
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] is False and result["counts"] == {"error": 0, "warning": 1, "advisory": 0}
    assert result["findings"][0]["rule"] == "context_ref_resolves"
    assert result["findings"][0]["locations"] == [{"file": str(drf), "document": 0}]
    assert main(["validate", str(drf), "--strict", "--severity", "context_ref_resolves=OFF"]) == 0


def test_cli_usage_errors(capsys):
    with pytest.raises(SystemExit) as info:
        main(["validate", "nope.yaml"])
    assert info.value.code == 2
    with pytest.raises(SystemExit) as info:
        main(["validate", ".", "--severity", "x=ERROR"])
    assert info.value.code == 2
    with pytest.raises(SystemExit) as info:
        main(["--version"])
    assert info.value.code == 0
    assert "0.4.0" in capsys.readouterr().out
