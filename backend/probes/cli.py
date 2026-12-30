"""Explicit offline/live CLI. No secrets in command-line arguments or stdout."""

import argparse
import getpass
import sys
import warnings
from pathlib import Path

from app.config import ConfigError, load_config
from app.dashboard import write_dashboard
from app.demo import write_demo_dashboard
from app.fx import fetch_public_fx_rates, write_fx_rates
from app.models import ProbeError
from app.report import write_report
from app.secrets import CredentialError, Credentials, MacOSKeychain

from probes.runner import ProbeRunner

# Installed wheels have no checkout root; defaults are explicitly relative to the user's cwd.
ROOT = Path.cwd()


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Phase-0 local read-only exchange coverage probe")
    result.add_argument("--version", action="version", version="exchange-probe 0.1.0")
    commands = result.add_subparsers(dest="command", required=True)
    for name in ("plan", "probe", "credentials", "dashboard"):
        command = commands.add_parser(name)
        command.add_argument("--config", type=Path, default=ROOT / "accounts.yaml")
        command.add_argument(
            "--account", action="append", default=[], help="Account ID; repeat to select"
        )
        if name != "credentials":
            command.add_argument("--output", type=Path, default=ROOT / "reports")
        if name == "probe":
            command.add_argument(
                "--live", action="store_true", help="Allow read-only exchange requests"
            )
            command.add_argument(
                "--allow-unverified-earn-readonly",
                action="store_true",
                help="Permit catalogued GET queries if only Earn-write verification is unknown",
            )
            command.add_argument(
                "--allow-write-key-readonly",
                action="store_true",
                help="Permit catalogued GET queries on non-withdrawal Bitget UTA write-typed keys",
            )
        if name == "credentials":
            command.add_argument("--confirm-read-only", action="store_true")
            command.add_argument(
                "--replace", action="store_true", help="Explicitly replace existing record"
            )
    demo_cmd = commands.add_parser(
        "demo", help="Generate an offline showcase dashboard using 100% synthetic data"
    )
    demo_cmd.add_argument("--output", type=Path, default=ROOT / "reports" / "demo-dashboard.html")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.command == "demo":
        try:
            path = write_demo_dashboard(args.output)
            print(f"Demo dashboard (100% synthetic data): {path}")
            return 0
        except (OSError, ValueError):
            print("Blocked: demo output operation failed", file=sys.stderr)
            return 2
    if args.command == "probe" and (not args.live or not args.account):
        print(
            "Live probing requires --live and explicit --account selections; use plan offline.",
            file=sys.stderr,
        )
        return 2
    if args.command == "credentials" and (
        len(args.account) != 1 or not args.confirm_read_only or not sys.stdin.isatty()
    ):
        print(
            "Keychain setup requires a local TTY, one --account and --confirm-read-only.",
            file=sys.stderr,
        )
        return 2
    try:
        config = load_config(args.config)
        if len(set(args.account)) != len(args.account):
            raise ConfigError("Do not select an account more than once")
        if set(args.account) - {item.id for item in config.accounts}:
            raise ConfigError("Selected account is not in the configuration")
        accounts = tuple(
            item for item in config.accounts if not args.account or item.id in args.account
        )
        if args.command == "dashboard":
            path = write_dashboard(accounts, args.output, dust_threshold=config.dust_threshold_usd)
            print(f"Dashboard: {path}")
            return 0
        if args.command == "credentials":
            account = accounts[0]
            print(
                "Use a dedicated read-only API Key. Do not enable trading/withdrawal/Earn writes."
            )
            with warnings.catch_warnings():
                # Never accept getpass's fallback to echoed input when terminal setup fails.
                warnings.simplefilter("error", getpass.GetPassWarning)
                if account.exchange == "ibkr":
                    credentials = Credentials(
                        getpass.getpass("IBKR Flex Token (hidden): "),
                        getpass.getpass("IBKR Activity Flex Query ID (hidden): "),
                    )
                else:
                    credentials = Credentials(
                        getpass.getpass("API Key (hidden): "),
                        getpass.getpass("API Secret (hidden): "),
                        getpass.getpass("Passphrase (hidden): ")
                        if account.exchange == "bitget"
                        else None,
                    )
            MacOSKeychain().set(account, credentials, replace=args.replace)
            print("Keychain record saved and read back. No exchange request was made.")
            return 0
        report = ProbeRunner(
            MacOSKeychain(),
            allow_unverified_earn_readonly=getattr(args, "allow_unverified_earn_readonly", False),
            allow_write_key_readonly=getattr(args, "allow_write_key_readonly", False),
        ).run(accounts, live=args.command == "probe")
        directory = write_report(report, args.output)
        if args.command == "probe":
            try:
                fx_payload = fetch_public_fx_rates()
                if fx_payload is not None:
                    write_fx_rates(args.output, fx_payload)
            except Exception:
                print(
                    "Note: public FX reference rate refresh skipped.",
                    file=sys.stderr,
                )
        print(f"Report: {directory / 'report.md'}")
        print("Gate 1: pending manual coverage reconciliation and user confirmation.")
        if report.live and any(item.status == "blocked" for item in report.accounts):
            return 3
        if report.live and any(item.status == "partial" for item in report.accounts):
            return 4
        return 0
    except (ConfigError, CredentialError, ProbeError, OSError, ValueError) as exc:
        # Controlled error codes only; never echo third-party or filesystem diagnostics.
        if isinstance(exc, (ConfigError, CredentialError, ProbeError)):
            print(f"Blocked: {exc}", file=sys.stderr)
        else:
            print("Blocked: local report or configuration operation failed", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted; no retry or exchange write was attempted.", file=sys.stderr)
        return 130
    except Exception:
        # Never expose request URLs/signatures via a traceback from third-party clients.
        print(
            "Blocked: unexpected error; raw diagnostics suppressed to protect credentials.",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
