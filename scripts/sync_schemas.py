#!/usr/bin/env python3
"""Copy the DRF and CRF JSON Schemas from a specification checkout.

The schemas vendored in src/reasoning_formats/schemas/ must be byte-for-byte
copies of the ones in reasoning-formats/reasoning-formats. Run this after
checking out the specification release the library should implement:

    python scripts/sync_schemas.py [SPEC_DIR]          # copy
    python scripts/sync_schemas.py [SPEC_DIR] --check  # exit 1 if they differ

SPEC_DIR defaults to $REASONING_FORMATS_SPEC, then ../reasoning-formats.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDORED = ROOT / "src" / "reasoning_formats" / "schemas"
SOURCES = {
    "drf-schema.json": Path("drf/schema/drf-schema.json"),
    "crf-schema.json": Path("crf/schema/crf-schema.json"),
}


def default_spec_dir() -> Path:
    return Path(os.environ.get("REASONING_FORMATS_SPEC") or ROOT.parent / "reasoning-formats")


def drift(spec_dir: Path) -> list:
    """Return the names of vendored schemas that differ from spec_dir's."""
    return [name for name, rel in SOURCES.items()
            if (spec_dir / rel).read_bytes() != (VENDORED / name).read_bytes()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("spec_dir", nargs="?", type=Path, default=None,
                        help="a checkout of reasoning-formats/reasoning-formats")
    parser.add_argument("--check", action="store_true", help="only report drift; exit 1 if any")
    args = parser.parse_args()
    spec_dir = (args.spec_dir or default_spec_dir()).resolve()
    missing = [str(spec_dir / rel) for rel in SOURCES.values() if not (spec_dir / rel).is_file()]
    if missing:
        parser.error(f"not a specification checkout, missing: {', '.join(missing)}")

    changed = drift(spec_dir)
    if args.check:
        for name in changed:
            print(f"DRIFT {name}: differs from {spec_dir / SOURCES[name]}")
        print("schemas in sync" if not changed else f"{len(changed)} schema(s) out of sync")
        return 1 if changed else 0
    for name in changed:
        shutil.copyfile(spec_dir / SOURCES[name], VENDORED / name)
        print(f"updated {name} from {spec_dir / SOURCES[name]}")
    if not changed:
        print("schemas already in sync")
    return 0


if __name__ == "__main__":
    sys.exit(main())
