"""Command-line entry point."""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

from vault_lint import __version__, report, rules
from vault_lint.config import CONFIG_NAME, ConfigError, load
from vault_lint.vault import scan

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="vault-lint",
        description="Lint a Markdown knowledge base shared by AI agents and humans.",
    )
    p.add_argument("path", nargs="?", default=".", help="vault root (default: current directory)")
    p.add_argument("--config", help=f"config file (default: <path>/{CONFIG_NAME} if present)")
    p.add_argument("--format", choices=("human", "json", "github"), default="human")
    p.add_argument(
        "--fail-on",
        choices=("error", "warning", "never"),
        default="error",
        help="lowest severity that makes the exit code 1 (default: error)",
    )
    p.add_argument("--brief", action="store_true", help="totals and the first errors only (for hooks)")
    p.add_argument("--today", help="reference date YYYY-MM-DD for review expiry (default: today)")
    p.add_argument("--version", action="version", version=f"vault-lint {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    root = Path(args.path)
    if not root.is_dir():
        print(f"vault-lint: not a directory: {root}", file=sys.stderr)
        return EXIT_USAGE

    config_path = Path(args.config) if args.config else root / CONFIG_NAME
    try:
        cfg = load(config_path if args.config or config_path.is_file() else None)
        today = datetime.date.fromisoformat(args.today) if args.today else datetime.date.today()
    except ConfigError as exc:
        print(f"vault-lint: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except ValueError:
        print(f"vault-lint: --today must be YYYY-MM-DD, got {args.today!r}", file=sys.stderr)
        return EXIT_USAGE

    vault = scan(root.resolve(), cfg)
    findings = rules.run(vault, today)
    n_notes, n_idx = len(vault.notes), len(vault.indexes)

    if args.format == "json":
        print(report.as_json(findings, n_notes, n_idx))
    elif args.format == "github":
        out = report.github(findings)
        if out:
            print(out)
    else:
        print(report.human(findings, n_notes, n_idx, brief=args.brief))

    failing = {"error": ("error",), "warning": ("error", "warning"), "never": ()}[args.fail_on]
    return EXIT_FINDINGS if any(f.severity in failing for f in findings) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
