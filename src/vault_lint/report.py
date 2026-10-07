"""Output formatters: human, json, github."""

from __future__ import annotations

import json

from vault_lint.rules import Finding

BRIEF_LIMIT = 8


def summary(findings: list[Finding], notes: int, indexes: int) -> str:
    errors = sum(f.severity == "error" for f in findings)
    warnings = sum(f.severity == "warning" for f in findings)
    return f"vault-lint: {notes} notes, {indexes} indexes — {errors} error(s), {warnings} warning(s)"


def human(findings: list[Finding], notes: int, indexes: int, brief: bool = False) -> str:
    lines = [summary(findings, notes, indexes)]
    shown = [f for f in findings if f.severity == "error"][:BRIEF_LIMIT] if brief else findings
    for f in shown:
        mark = "✗" if f.severity == "error" else "·"
        loc = f"{f.path}:{f.line}" if f.line else f.path
        lines.append(f"  {mark} {loc}  {f.message}  [{f.rule}]")
    if brief:
        hidden = sum(f.severity == "error" for f in findings) - len(shown)
        if hidden > 0:
            lines.append(f"  … and {hidden} more (run `vault-lint` without --brief)")
    return "\n".join(lines)


def as_json(findings: list[Finding], notes: int, indexes: int) -> str:
    payload = {
        "notes": notes,
        "indexes": indexes,
        "errors": sum(f.severity == "error" for f in findings),
        "warnings": sum(f.severity == "warning" for f in findings),
        "findings": [f.as_dict() for f in findings],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _escape(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def github(findings: list[Finding]) -> str:
    out = []
    for f in findings:
        pos = f",line={f.line}" if f.line else ""
        out.append(f"::{f.severity} file={_escape(f.path)}{pos},title={f.rule}::{_escape(f.message)}")
    return "\n".join(out)
