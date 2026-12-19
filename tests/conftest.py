"""Shared fixtures.

The conformance tests run against a checkout of the specification repository
(reasoning-formats/reasoning-formats), located by $REASONING_FORMATS_SPEC and
defaulting to ../reasoning-formats next to this repository. If the variable is
set, the checkout must exist; if it is not set and the default is missing, the
conformance tests are skipped and only the self-contained tests run.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_ENV = os.environ.get("REASONING_FORMATS_SPEC")
SPEC_DIR = Path(_ENV).resolve() if _ENV else (ROOT.parent / "reasoning-formats").resolve()
SPEC_PRESENT = (SPEC_DIR / "drf/schema/drf-schema.json").is_file()

if _ENV and not SPEC_PRESENT:
    raise pytest.UsageError(f"REASONING_FORMATS_SPEC={_ENV} is not a reasoning-formats checkout")

EXAMPLE_DIRS = ("drf/examples", "crf/examples", "integration/examples")


def spec_files(*patterns: str) -> list:
    """Files in the spec checkout matching the patterns (empty if it is absent)."""
    if not SPEC_PRESENT:
        return []
    return sorted(p for pattern in patterns for p in SPEC_DIR.glob(pattern))


def file_id(path: Path) -> str:
    return str(path.relative_to(SPEC_DIR))


@pytest.fixture(scope="session")
def spec_dir() -> Path:
    if not SPEC_PRESENT:
        pytest.skip(f"no specification checkout at {SPEC_DIR} (set REASONING_FORMATS_SPEC)")
    return SPEC_DIR


@pytest.fixture(scope="session")
def example_dirs(spec_dir: Path) -> list:
    return [spec_dir / d for d in EXAMPLE_DIRS]
