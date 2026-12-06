"""Settings CLI for the active provider/model and related non-secret choices.

The Settings screen arrives in Milestone 4; until then this CLI is how the
running application is pointed at a provider and model (spec §11, §16). It
stores only non-secret values in SQLite and derives configured status from the
credential files.

Examples::

    python -m groundwork.cli.settings show
    python -m groundwork.cli.settings set-active deepseek deepseek-chat
    python -m groundwork.cli.settings set-evaluation-override --model deepseek-reasoner
    python -m groundwork.cli.settings set-base-url deepseek https://api.deepseek.com
    python -m groundwork.cli.settings set-base-url deepseek --clear
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

from groundwork.cli._common import build_settings_service
from groundwork.config import AppSettings, get_settings
from groundwork.settings import SettingsError, SettingsService


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m groundwork.cli.settings",
        description="Show or change non-secret LLM settings.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("show", help="Show the active selection and providers.")

    active = subcommands.add_parser("set-active", help="Set the active provider and model.")
    active.add_argument("provider", help="Registry provider id.")
    active.add_argument("model", help="Model id (bare, or with the provider prefix).")

    evaluation = subcommands.add_parser(
        "set-evaluation-override",
        help="Send the judge to a different model than the interviewer.",
    )
    evaluation.add_argument(
        "--provider",
        default=None,
        help="Provider id for the override; defaults to the active provider.",
    )
    evaluation.add_argument("--model", default=None, help="Override model id.")
    evaluation.add_argument(
        "--clear", action="store_true", help="Remove the evaluation override."
    )

    base_url = subcommands.add_parser(
        "set-base-url", help="Set or clear a provider base URL."
    )
    base_url.add_argument("provider", help="Registry provider id.")
    base_url.add_argument(
        "url", nargs="?", default=None, help="Absolute http(s) URL; omit to clear."
    )
    base_url.add_argument(
        "--clear", action="store_true", help="Remove the stored base URL."
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    app_settings: AppSettings | None = None,
) -> int:
    args = _parser().parse_args(argv)
    settings = app_settings or get_settings()
    try:
        return asyncio.run(_run(args, settings))
    except SettingsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


async def _run(args: argparse.Namespace, app_settings: AppSettings) -> int:
    engine, service = build_settings_service(app_settings)
    try:
        if args.command == "show":
            return await _show(service)
        if args.command == "set-active":
            await service.set_active(args.provider, args.model)
            print(f"active: {args.provider}/{args.model}")
            return 0
        if args.command == "set-evaluation-override":
            return await _set_evaluation(service, args)
        if args.command == "set-base-url":
            return await _set_base_url(service, args)
        raise AssertionError(f"unhandled command {args.command!r}")
    finally:
        await engine.dispose()


async def _show(service: SettingsService) -> int:
    settings = await service.get()
    if settings.has_active_selection:
        print(f"active: {settings.active_provider_id}/{settings.active_model}")
    else:
        print("active: (none)")
    if settings.has_evaluation_override:
        provider = settings.evaluation_provider_id or settings.active_provider_id
        print(f"evaluation override: {provider}/{settings.evaluation_model}")
    else:
        print("evaluation override: (none)")

    print("providers:")
    for status in await service.status():
        state = "configured" if status.configured else "not configured"
        endpoint = status.base_url or "(provider default)"
        print(f"  {status.provider_id:<12} {state:<15} {endpoint}")
    return 0


async def _set_evaluation(service: SettingsService, args: argparse.Namespace) -> int:
    if args.clear:
        if args.model or args.provider:
            print(
                "error: --clear cannot be combined with --provider or --model",
                file=sys.stderr,
            )
            return 1
        await service.set_evaluation_override(None, None)
        print("evaluation override: cleared")
        return 0
    if not args.model:
        print("error: --model is required unless --clear is used", file=sys.stderr)
        return 1
    await service.set_evaluation_override(args.provider, args.model)
    provider = args.provider or "(active provider)"
    print(f"evaluation override: {provider}/{args.model}")
    return 0


async def _set_base_url(service: SettingsService, args: argparse.Namespace) -> int:
    if args.clear:
        if args.url:
            print(
                "error: --clear cannot be combined with a URL",
                file=sys.stderr,
            )
            return 1
        await service.set_base_url(args.provider, None)
        print(f"base URL for {args.provider!r}: cleared")
        return 0
    if args.url is None:
        await service.set_base_url(args.provider, None)
        print(f"base URL for {args.provider!r}: cleared")
        return 0
    await service.set_base_url(args.provider, args.url)
    print(f"base URL for {args.provider!r}: {args.url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
