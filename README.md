# reasoning-formats (Python)

Load and validate **DRF** (Decision Reasoning Format) and **CRF** (Context
Reasoning Format) documents in Python.

- **Specification:** [reasoning-formats/reasoning-formats](https://github.com/reasoning-formats/reasoning-formats)
- **This library:** [reasoning-formats/drf-py](https://github.com/reasoning-formats/drf-py)
- **Implements:** DRF/CRF **v0.4.0**

## Versioning

The package version tracks the specification's **major.minor**:
`reasoning-formats 0.4.x` implements DRF/CRF 0.4 and validates documents whose
`drf_version` / `crf_version` is `0.4.x`. Patch releases of the library are bug
fixes; a new specification minor (0.5) gets a new library minor (0.5.0).

## Install

```bash
pip install reasoning-formats
```

Requires Python 3.10 or later. Dependencies are `jsonschema`, `PyYAML`, and
`rfc3339-validator`. The last one is required: without it, `jsonschema`
silently skips every `date-time` check. If it is missing, the library refuses to
validate (`MissingFormatSupport`) rather than report a success that means nothing.

## Command line

```bash
reasoning-formats validate decisions/ --context context/
reasoning-formats validate my-decision.drf.yaml --format json
reasoning-formats validate drf/ crf/ --strict --quiet --severity context_ref_resolves=ADVISORY
```

`reasoning-formats validate` mirrors the specification's `scripts/validate.py`
and reports the same findings:

- Each path is a file or a directory, searched recursively for `*.yaml`,
  `*.yml` and `*.json`. Every document in a multi-document stream is checked.
- Documents are told apart by their `drf_version` / `crf_version` field.
- `--context PATH` loads documents only to resolve references, typically the
  CRF graph your decisions validate against. Problems in them are not reported.
- `--format json` gives machine-readable findings.
- `--strict` fails on WARNINGs too.
- `--quiet` hides ADVISORY findings.
- `--severity RULE=WARNING|ADVISORY|OFF` changes a non-ERROR rule's severity.
- Exit status: `0` if nothing failed, `1` if any document is invalid (or, with
  `--strict`, if there is a warning), and `2` on a usage error.

## Python API

```python
from reasoning_formats import load_drf, load_crf, validate

# One DRF document, from a path, a YAML/JSON string, or an open stream.
# It is validated against the schema on load (pass validate=False to skip).
decision = load_drf("decisions/database-selection.drf.yaml")
decision.title, decision.status, decision.phase, decision.confidence
decision.outcome            # synthesis.decision, or None for an early draft
decision.context_refs       # list of dicts
decision.data               # the whole document as plain JSON data

# CRF files are multi-document YAML streams: load_crf returns a list.
for entity in load_crf("context/organization-acme.crf.yaml"):
    print(entity.type, entity.name, entity.id)

# Schema plus every semantic rule, across documents.
report = validate("decisions/", context=["context/"])
report.ok()                 # no ERROR
report.ok(strict=True)      # no ERROR and no WARNING
for finding in report.findings:
    print(finding.severity, finding.rule, finding.locations, finding.message)
report.to_dict()            # the same JSON as `--format json`
```

`validate(*sources, context=(), overrides=None, semantics=True, now=None)`
accepts paths (files or directories), YAML/JSON strings, parsed `dict`s, and
loaded `DRFDocument` / `CRFDocument` objects, in any mix. Each `Finding` has:

- `severity`: `ERROR`, `WARNING` or `ADVISORY`.
- `rule`: `schema`, `parse`, or a rule id from the specification's
  [validation-rules.md](https://github.com/reasoning-formats/reasoning-formats/blob/main/drf/spec/validation-rules.md).
- `locations`: (`file`, `document`) pairs.
- `message`.

Errors raised by the loaders:

- `DocumentError`, a `ValueError`: the input is not YAML, is empty, is the
  wrong kind of document, or (for `load_drf`) holds more than one document.
- `SchemaValidationError`, a subclass of `DocumentError`: a schema violation.
  Its `.findings` lists every error.

Other helpers:

- `check_schema(data)` validates one parsed document and returns findings.
- `load_schema("drf" | "crf")` returns the bundled JSON Schema.

### The schema is the source of truth

The library bundles the specification's `drf-schema.json` and `crf-schema.json`
unchanged, and validates with `jsonschema` (draft-07) plus a format checker.
`DRFDocument` and `CRFDocument` are thin typed views over the validated data.
They never validate or reject anything themselves, so any document the schema
accepts can be loaded and read.

YAML is read under YAML 1.2 core-schema semantics, as in the specification's
tooling: an unquoted `yes` is the string `"yes"`, and an unquoted timestamp
stays a string.

## Semantic rules

The rules in `reasoning_formats.semantics` are a port of the specification's
`scripts/_semantics.py`. They have the same rule ids, default severities and
messages. **All 53 `(semantic)` rules of validation-rules.md v0.4.0 are
ported**, and none are left out. The test suite checks this list against the
specification and compares the library's findings with the reference
validator's, message for message.

The `(schema)` rules are enforced by the bundled JSON Schemas. The
`(stateful)` and `(interpretive)` rules need history or judgement that a
document validator does not have, so neither this library nor the reference
tooling checks them.

## Development

```bash
git clone https://github.com/reasoning-formats/drf-py
git clone https://github.com/reasoning-formats/reasoning-formats   # alongside it
cd drf-py
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check .
pytest
```

The conformance tests run the library against the specification repository's
examples and fixtures:

- every example and every `tests/valid` document must load and validate;
- every `tests/invalid` document must be rejected, with the declared message
  at the declared path;
- every `tests/semantic` fixture must produce its `# expect-rule:` findings.

They find the specification checkout through `$REASONING_FORMATS_SPEC`, which
defaults to `../reasoning-formats`. If neither exists, they are skipped. CI
checks out the specification at the release tag this version implements.

To move to a new specification release, check it out and then run:

```bash
python scripts/sync_schemas.py ../reasoning-formats          # copy the schemas
python scripts/sync_schemas.py ../reasoning-formats --check  # CI: fail on drift
```

After that, port any changes to `scripts/_semantics.py`.

### Releasing

Pushing a `v*` tag runs `.github/workflows/publish.yml`. It builds the package
and publishes it to PyPI through Trusted Publishing, in the `pypi` environment.
The tag must match the version in `pyproject.toml`.

## Upgrading from 0.1.0

0.1.0 was never published. It shipped the top-level packages `drf` and `crf`,
which clash with Django REST Framework and conditional-random-field libraries,
and its hand-written pydantic models were out of date with the specification.
Import from `reasoning_formats`, `reasoning_formats.drf` and
`reasoning_formats.crf` instead. The pydantic models and builders are gone, so
documents are plain data validated by the schema.

## License

Apache 2.0
