"""Per-provider key-store CLI (spec §11).

Keys are written only to ``<secrets_dir>/providers/<provider_id>.json`` through
:class:`groundwork.secrets.SecretStore`. The key is read from a hidden prompt or
standard input, never from a command-line argument (which would be visible in
the process list), and it is never echoed back.

Examples::

    python -m groundwork.cli.keys set deepseek
    printf '%s' "$KEY" | python -m groundwork.cli.keys set deepseek --stdin
    python -m groundwork.cli.keys status
    python -m groundwork.cli.keys delete deepseek
"""

from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Sequence

from groundwork.config import AppSettings, get_settings
from groundwork.llm_gateway import get_registry
from groundwork.secrets import SecretStore, SecretStoreError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m groundwork.cli.keys",
        description="Manage per-provider API keys in the local secret files.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    set_parser = subcommands.add_parser("set", help="Save or replace a provider key.")
    set_parser.add_argument("provider", help="Registry provider id, for example deepseek.")
    set_parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read the key from standard input instead of a hidden prompt.",
    )

    delete_parser = subcommands.add_parser("delete", help="Delete a provider key.")
    delete_parser.add_argument("provider", help="Registry provider id.")

    subcommands.add_parser("status", help="Show configured / not-configured status.")
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    app_settings: AppSettings | None = None,
) -> int:
    args = _parser().parse_args(argv)
    settings = app_settings or get_settings()
    store = SecretStore(settings.secrets_dir)

    try:
        if args.command == "set":
            return _set_key(store, args.provider, use_stdin=args.stdin)
        if args.command == "delete":
            return _delete_key(store, args.provider)
        return _status(store)
    except SecretStoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _set_key(store: SecretStore, provider_id: str, *, use_stdin: bool) -> int:
    provider = get_registry().find(provider_id)
    if provider is None or not provider.enabled:
        print(f"error: unknown or disabled provider {provider_id!r}", file=sys.stderr)
        return 1
    key = (
        sys.stdin.readline()
        if use_stdin
        else getpass.getpass(f"API key for {provider_id}: ")
    )
    key = key.strip()
    if not key:
        print("error: no key entered", file=sys.stderr)
        return 1
    store.save_api_key(provider_id, key)
    print(f"saved key for provider {provider_id!r} (configured)")
    return 0


def _delete_key(store: SecretStore, provider_id: str) -> int:
    deleted = store.delete_api_key(provider_id)
    if deleted:
        print(f"deleted key for provider {provider_id!r} (not configured)")
    else:
        print(f"no stored key for provider {provider_id!r}")
    return 0


def _status(store: SecretStore) -> int:
    registry = get_registry()
    for provider in registry.providers:
        if not provider.enabled:
            continue
        state = "configured" if store.is_configured(provider.provider_id) else "not configured"
        print(f"{provider.provider_id:<12} {provider.display_name:<40} {state}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
