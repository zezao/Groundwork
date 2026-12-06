"""``calibration`` command-line interface.

Commands:

* ``calibration validate`` checks manifests, fixtures, and expectations and
  prints line-addressed errors.
* ``calibration convert`` mechanically emits revision-snapshot JSON for the
  frozen snapshot schema. Held-out fixtures are never opened.
* ``calibration check`` runs validate + convert offline under a network guard;
  this is the CI entry point.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .check import CheckResult, check_sets, convert_set, discover_sets, validate_set
from .errors import ValidationIssue, has_errors, render_issues
from .manifest import MANIFEST_FILENAME

DEFAULT_ROOT = Path("calibration/fixtures")
DEFAULT_OUT = Path("calibration/generated")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="calibration",
        description=(
            "Validate human-readable calibration fixtures and convert them to "
            "revision-snapshot JSON. This kit never makes provider calls."
        ),
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    validate = subcommands.add_parser(
        "validate", help="Validate manifests, fixtures, and expectation files."
    )
    validate.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help=f"set directory, fixtures root, or manifest (default: {DEFAULT_ROOT})",
    )
    validate.add_argument(
        "--require-complete",
        action="store_true",
        help="fail when a non-held-out manifest entry has no authored files",
    )

    convert = subcommands.add_parser(
        "convert", help="Emit revision-snapshot JSON for authored fixtures."
    )
    convert.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help=f"set directory or fixtures root (default: {DEFAULT_ROOT})",
    )
    convert.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help=f"output directory (default: {DEFAULT_OUT})",
    )
    convert.add_argument(
        "--fixture",
        action="append",
        default=None,
        help="convert only this fixture id; may be repeated",
    )

    check = subcommands.add_parser(
        "check", help="Validate and convert offline; the CI entry point."
    )
    check.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help=f"set directory or fixtures root (default: {DEFAULT_ROOT})",
    )
    check.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_OUT,
        help=f"output directory (default: {DEFAULT_OUT})",
    )
    check.add_argument(
        "--require-complete",
        action="store_true",
        help="fail when a non-held-out manifest entry has no authored files",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "validate":
        return _validate(args.paths, require_complete=args.require_complete)
    if args.command == "convert":
        return _convert(
            args.paths, out=args.out, only=set(args.fixture) if args.fixture else None
        )
    return _check(args.paths, out=args.out, require_complete=args.require_complete)


def _validate(paths: list[Path], *, require_complete: bool) -> int:
    sets = _resolve_sets(paths)
    if not sets:
        return 1
    issues: list[ValidationIssue] = []
    for set_dir in sets:
        set_issues = validate_set(set_dir, require_complete=require_complete)
        issues.extend(set_issues)
        errors = [issue for issue in set_issues if issue.severity == "error"]
        print(
            f"validated {set_dir} "
            f"({len(errors)} error(s), {len(set_issues) - len(errors)} warning(s))"
        )
    _print_issues(issues)
    return 1 if has_errors(issues) else 0


def _convert(paths: list[Path], *, out: Path, only: set[str] | None) -> int:
    sets = _resolve_sets(paths)
    if not sets:
        return 1
    result = CheckResult()
    for set_dir in sets:
        converted = convert_set(set_dir, out, only=only)
        result.issues.extend(converted.issues)
        result.converted.extend(converted.converted)
    _print_issues(result.issues)
    for path in result.converted:
        print(f"converted {path}")
    if not result.converted and not has_errors(result.issues):
        print("no authored fixtures to convert")
    return 1 if has_errors(result.issues) else 0


def _check(paths: list[Path], *, out: Path, require_complete: bool) -> int:
    sets = _resolve_sets(paths)
    if not sets:
        return 1
    result = CheckResult()
    for set_dir in sets:
        checked = check_sets(set_dir, out, require_complete=require_complete)
        result.issues.extend(checked.issues)
        result.converted.extend(checked.converted)
        result.sets.extend(checked.sets)
    _print_issues(result.issues)
    for path in result.converted:
        print(f"converted {path}")
    if result.ok:
        print(
            f"calibration check passed for {len(result.sets)} set(s) and "
            f"{len(result.converted)} fixture(s); no network calls were made"
        )
        return 0
    print("calibration check failed", file=sys.stderr)
    return 1


def _print_issues(issues: list[ValidationIssue]) -> None:
    if not issues:
        return
    print(render_issues(issues), file=sys.stderr)


def _resolve_sets(paths: list[Path]) -> list[Path]:
    roots = paths or [DEFAULT_ROOT]
    sets: list[Path] = []
    for root in roots:
        if root.is_file() and root.name != MANIFEST_FILENAME:
            print(f"error: {root} is not a manifest file", file=sys.stderr)
            continue
        found = discover_sets(root)
        if not found:
            print(
                f"error: no calibration set (a directory with {MANIFEST_FILENAME}) "
                f"found at {root}",
                file=sys.stderr,
            )
            continue
        for set_dir in found:
            if set_dir not in sets:
                sets.append(set_dir)
    return sets


if __name__ == "__main__":
    sys.exit(main())
