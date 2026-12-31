"""``calibration`` command-line interface.

Commands:

* ``calibration validate`` checks manifests, fixtures, and expectations and
  prints line-addressed errors.
* ``calibration convert`` mechanically emits revision-snapshot JSON for the
  frozen snapshot schema. Held-out fixtures are never opened.
* ``calibration check`` runs validate + convert offline under a network guard;
  this is the CI entry point.
* ``calibration counters`` prints the durable per-rule rejection counts and the
  per-operation pre-parse normalization counts. It is read-only and counts only
  (spec §10.1, §10.10).
* ``calibration conformance`` runs the small URL Shortener interviewer
  conformance suite on the real provider and writes a versioned JSON and
  Markdown report. It fails clearly when no provider key is configured and is
  never called from CI (spec §10.11).
* ``calibration judge`` runs a problem's judge calibration suite on the
  real provider (N = 5 runs per fixture by default), computes the §10.11
  metrics, and writes a versioned JSON and Markdown report. It is manual and is
  never called from CI.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from groundwork.cli._common import build_settings_service
from groundwork.config import get_settings
from groundwork.evaluation.judge import JudgeCallStructure
from groundwork.llm_gateway import LiteLLMTransport, get_registry
from groundwork.secrets import SecretStoreError
from groundwork.settings import SettingsError

from .check import CheckResult, check_sets, convert_set, discover_sets, validate_set
from .conformance import (
    ConformanceInputError,
    run_conformance,
    write_report,
)
from .counters import CounterReadError, read_counters
from .errors import ValidationIssue, has_errors, render_issues
from .judge_calibration import (
    DEFAULT_RUNS,
    CalibrationRunError,
    EvidenceSupportInput,
    load_evidence_support,
    run_judge_calibration,
)
from .judge_calibration import (
    write_report as write_judge_report,
)
from .manifest import MANIFEST_FILENAME
from .registry import RegistryError, load_registry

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

    subcommands.add_parser(
        "counters",
        help=(
            "Print durable per-rule rejection counts and per-operation "
            "normalization counts (read-only; counts only)."
        ),
    )

    conformance = subcommands.add_parser(
        "conformance",
        help=(
            "Run the small URL Shortener interviewer conformance suite on the "
            "real provider (manual; never run in CI)."
        ),
    )
    conformance.add_argument(
        "--out",
        type=Path,
        default=Path("calibration/reports"),
        help="report directory (default: calibration/reports)",
    )
    conformance.add_argument(
        "--scenarios",
        type=Path,
        default=None,
        help="scenario JSON file (default: the checked-in URL Shortener set)",
    )
    conformance.add_argument(
        "--labeled",
        type=Path,
        default=None,
        help="labeled tier-2 JSON file (default: the checked-in URL Shortener set)",
    )
    conformance.add_argument(
        "--fixture-root",
        type=Path,
        default=None,
        help="calibration fixture root holding <fixture_id>/fixture.md",
    )
    conformance.add_argument(
        "--reasoning-effort",
        choices=["low", "high", "max"],
        default=None,
        help=(
            "calibration-only reasoning/thinking effort override; omit to use "
            "the product configuration resolved from the model registry"
        ),
    )

    judge = subcommands.add_parser(
        "judge",
        help=(
            "Run a problem's judge calibration suite on the real provider "
            "(manual; never run in CI)."
        ),
    )
    judge.add_argument(
        "--set",
        type=Path,
        default=None,
        help=(
            "calibration set directory holding manifest.md "
            "(default: calibration/fixtures/url_shortener)"
        ),
    )
    judge.add_argument(
        "--out",
        type=Path,
        default=Path("calibration/reports"),
        help="report directory (default: calibration/reports)",
    )
    judge.add_argument(
        "--runs",
        type=int,
        default=DEFAULT_RUNS,
        help=f"runs per fixture (default: {DEFAULT_RUNS})",
    )
    judge.add_argument(
        "--call-structure",
        choices=[structure.value for structure in JudgeCallStructure],
        default=JudgeCallStructure.ONE_CALL.value,
        help=(
            "judge call structure to measure: one call for the whole rubric or "
            "one call per top-level dimension (default: one_call)"
        ),
    )
    judge.add_argument(
        "--held-out-dir",
        type=Path,
        default=None,
        help=(
            "directory holding the board's held-out fixture "
            "(<fixture_id>/fixture.md + expectations.md); never committed"
        ),
    )
    judge.add_argument(
        "--evidence-support",
        type=Path,
        default=None,
        help="JSON file with aggregate human evidence-support counts",
    )
    judge.add_argument(
        "--provider",
        default=None,
        help="registry provider id to use for this run (default: the active one)",
    )
    judge.add_argument(
        "--model",
        default=None,
        help="model id to use for this run (default: the active one)",
    )
    judge.add_argument(
        "--reasoning-effort",
        choices=["low", "high", "max"],
        default=None,
        help=(
            "calibration-only reasoning/thinking effort override; omit to use "
            "the product configuration resolved from the model registry"
        ),
    )
    judge.add_argument(
        "--judge-max-output-tokens",
        type=int,
        default=None,
        help=(
            "calibration-only completion budget override; omit to use the "
            "product configuration resolved from the model registry"
        ),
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
    if args.command == "counters":
        return _counters()
    if args.command == "conformance":
        return _conformance(args)
    if args.command == "judge":
        return _judge(args)
    return _check(args.paths, out=args.out, require_complete=args.require_complete)


def _counters() -> int:
    try:
        snapshot = asyncio.run(read_counters(get_settings()))
    except CounterReadError as exc:
        print(f"counters unavailable: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(snapshot.as_json(), indent=2, sort_keys=True))
    return 0


def _conformance(args: argparse.Namespace) -> int:
    try:
        return asyncio.run(_run_conformance(args))
    except ConformanceInputError as exc:
        print(f"conformance input error: {exc}", file=sys.stderr)
        return 1


async def _run_conformance(args: argparse.Namespace) -> int:
    app_settings = get_settings()
    engine, settings_service = build_settings_service(app_settings)
    try:
        try:
            target = await settings_service.resolve_target()
        except (SettingsError, SecretStoreError) as exc:
            print(f"conformance unavailable: {exc}", file=sys.stderr)
            return 2
        except SQLAlchemyError:
            print(
                "conformance unavailable: the local database is not ready; "
                "run make migrate",
                file=sys.stderr,
            )
            return 2
        report = await run_conformance(
            target=target,
            transport=LiteLLMTransport(),
            registry=get_registry(),
            scenarios_path=args.scenarios,
            labeled_path=args.labeled,
            fixture_root=args.fixture_root,
            mode="live",
            reasoning_effort=args.reasoning_effort,
            progress=lambda line: print(line, file=sys.stderr),
        )
    finally:
        await engine.dispose()

    json_path, markdown_path = write_report(report, args.out)
    print(f"report_json={json_path}")
    print(f"report_markdown={markdown_path}")
    if report.tier2.rejection_rate is None:
        print("tier2_rejection_rate=not measured")
    else:
        print(f"tier2_rejection_rate={report.tier2.rejection_rate:.3f}")
    return 0


def _judge(args: argparse.Namespace) -> int:
    try:
        evidence_support = (
            load_evidence_support(args.evidence_support)
            if args.evidence_support is not None
            else None
        )
    except CalibrationRunError as exc:
        print(f"judge calibration input error: {exc}", file=sys.stderr)
        return 1
    try:
        return asyncio.run(_run_judge(args, evidence_support))
    except CalibrationRunError as exc:
        print(f"judge calibration input error: {exc}", file=sys.stderr)
        return 1


async def _run_judge(
    args: argparse.Namespace, evidence_support: EvidenceSupportInput | None
) -> int:
    app_settings = get_settings()
    engine, settings_service = build_settings_service(app_settings)
    try:
        if (args.provider is None) != (args.model is None):
            print(
                "judge calibration input error: --provider and --model must be "
                "supplied together",
                file=sys.stderr,
            )
            return 1
        try:
            target = await settings_service.resolve_target(
                provider_id=args.provider,
                model=args.model,
            )
        except (SettingsError, SecretStoreError) as exc:
            print(f"judge calibration unavailable: {exc}", file=sys.stderr)
            return 2
        except SQLAlchemyError:
            print(
                "judge calibration unavailable: the local database is not ready; "
                "run make migrate",
                file=sys.stderr,
            )
            return 2
        report = await run_judge_calibration(
            target=target,
            transport=LiteLLMTransport(),
            registry=get_registry(),
            set_dir=args.set,
            runs=args.runs,
            mode="live",
            call_structure=JudgeCallStructure(args.call_structure),
            held_out_dir=args.held_out_dir,
            evidence_support=evidence_support,
            reasoning_effort=args.reasoning_effort,
            judge_max_output_tokens=args.judge_max_output_tokens,
            progress=lambda line: print(line, file=sys.stderr),
        )
    finally:
        await engine.dispose()

    json_path, markdown_path = write_judge_report(report, args.out)
    print(f"report_json={json_path}")
    print(f"report_markdown={markdown_path}")
    print(f"provider={report.provider} model={report.model}")
    print(f"reasoning_effort={report.reasoning_effort or 'provider default'}")
    print(f"verification={report.verification.status}")
    print(f"gates_passed={'yes' if report.gates.overall_passed else 'no'}")
    return 0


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
    if not _registry_ok():
        print("calibration check failed", file=sys.stderr)
        return 1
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


def _registry_ok() -> bool:
    try:
        registry = load_registry()
    except RegistryError as exc:
        print(f"verified-model registry error: {exc}", file=sys.stderr)
        return False
    print(
        f"verified-model registry: {len(registry.entries)} entr"
        f"{'y' if len(registry.entries) == 1 else 'ies'}"
    )
    return True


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
