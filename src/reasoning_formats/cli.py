"""The `reasoning-formats` command line.

    reasoning-formats validate PATH [PATH ...] [--context PATH ...]
                               [--format text|json] [--strict] [--quiet]
                               [--severity RULE=LEVEL ...]

`validate` mirrors `scripts/validate.py` in the specification repository:
schema plus every semantic rule over files or directories.

Exit status: 0 if nothing failed, 1 if any document is invalid (a schema error
or an ERROR rule) or, with --strict, if any WARNING was reported; 2 on a usage
error.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import SPEC_VERSION, __version__
from .errors import MissingFormatSupport
from .report import ADVISORY
from .validation import validate

VALIDATE_EPILOG = """\
Each PATH may be a file or a directory (searched recursively for *.yaml, *.yml,
and *.json); every document in a multi-document stream is checked. Documents
are told apart by their drf_version / crf_version field, not by their file
name. Inside a directory, files that are neither DRF nor CRF are skipped; a
file named explicitly must be a DRF or CRF document.

--context names further files or directories that are loaded only so that
references can be resolved - typically the CRF graph your decisions validate
against. Problems inside context documents are not reported.

Exit status: 0 if nothing failed, 1 if any document is invalid (a schema
error or an ERROR rule) or, with --strict, if any WARNING was reported;
2 on a usage error.

Examples:
    reasoning-formats validate decisions/ --context context/
    reasoning-formats validate my-decision.drf.yaml --format json
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reasoning-formats",
        description=f"Tools for DRF and CRF documents (specification v{SPEC_VERSION}).")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__} (DRF/CRF {SPEC_VERSION})")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True
    v = sub.add_parser(
        "validate", help="validate DRF and CRF documents: the schema, then every semantic rule",
        description="Validate DRF and CRF documents: the schema, then every semantic rule.",
        epilog=VALIDATE_EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    v.add_argument("paths", nargs="+", metavar="PATH", help="files or directories to validate")
    v.add_argument("--context", action="append", default=[], metavar="PATH",
                   help="documents to resolve references against, not reported on (repeatable)")
    v.add_argument("--format", choices=("text", "json"), default="text")
    v.add_argument("--strict", action="store_true", help="fail on WARNING findings too")
    v.add_argument("--quiet", action="store_true", help="omit ADVISORY findings")
    v.add_argument("--severity", action="append", default=[], metavar="RULE=LEVEL",
                   help="change a non-ERROR rule's severity: WARNING, ADVISORY, or OFF (repeatable)")
    return parser


def _validate(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    try:
        report = validate(*args.paths, context=args.context, overrides=args.severity)
    except ValueError as exc:
        parser.error(str(exc))
    except FileNotFoundError as exc:
        parser.error(f"no such file or directory: {exc}")

    if args.format == "json":
        json.dump(report.to_dict(strict=args.strict, quiet=args.quiet), sys.stdout, indent=2)
        print()
    else:
        for finding in report.sorted():
            if args.quiet and finding.severity == ADVISORY:
                continue
            print(finding)
        errors, warnings, advisories = (len(report.errors), len(report.warnings),
                                        len(report.advisories))
        against = f" against {report.context_files} context file(s)" if report.context_files else ""
        print(f"\nChecked {report.documents} document(s) in {report.files} file(s){against}: "
              f"{errors} error(s), {warnings} warning(s), {advisories} advisory item(s)")
    return 0 if report.ok(strict=args.strict) else 1


def main(argv: Optional[List[str]] = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            return _validate(args, parser)
    except MissingFormatSupport as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    parser.error(f"unknown command {args.command!r}")
    return 2  # pragma: no cover


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
