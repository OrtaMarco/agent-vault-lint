"""Configuration: defaults reproduce the original vault conventions; all overridable."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

SEVERITIES = ("error", "warning", "off")

RULE_DEFAULTS: dict[str, str] = {
    "frontmatter-missing": "error",
    "frontmatter-name": "error",
    "frontmatter-description": "error",
    "frontmatter-type": "error",
    "frontmatter-status": "error",
    "frontmatter-reviewed": "error",
    "stale-review": "warning",
    "pending-note": "warning",
    "status-marker": "error",
    "index-budget": "error",
    "index-duplicate": "error",
    "index-dangling": "error",
    "unindexed-note": "error",
    "broken-link": "error",
    "link-escapes-vault": "error",
    "broken-wikilink": "warning",
}

CONFIG_NAME = "vault-lint.toml"


class ConfigError(Exception):
    pass


@dataclass
class Config:
    note_globs: list[str] = field(default_factory=lambda: ["**/memory/**/*.md"])
    index_globs: list[str] = field(default_factory=lambda: ["**/MEMORY.md", "**/INDEX-*.md"])
    exclude: list[str] = field(
        default_factory=lambda: [".git", ".obsidian", "__pycache__", "node_modules", ".venv"]
    )
    types: list[str] = field(default_factory=lambda: ["user", "feedback", "project", "reference"])
    statuses: list[str] = field(
        default_factory=lambda: ["open", "closed", "superseded", "accepted", "proposed", "rejected"]
    )
    open_status: str = "open"
    closed_status: str = "closed"
    stale_days: int = 14
    pending_prefixes: list[str] = field(default_factory=lambda: ["retomar-"])
    pending_marker: str = "⏳"
    done_marker: str = "✅"
    flat_metadata: bool = False
    max_bytes: int = 20480
    max_lines: int = 180
    rules: dict[str, str] = field(default_factory=lambda: dict(RULE_DEFAULTS))

    def severity(self, rule: str) -> str:
        return self.rules[rule]


_LISTS = {"note_globs", "index_globs", "exclude", "types", "statuses", "pending_prefixes"}
_STRS = {"open_status", "closed_status", "pending_marker", "done_marker"}
_INTS = {"stale_days"}
_BOOLS = {"flat_metadata"}


def load(path: Path | None) -> Config:
    cfg = Config()
    if path is None:
        return cfg
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid TOML in {path}: {exc}") from exc

    budget = data.pop("index_budget", {})
    rules = data.pop("rules", {})
    for key, value in data.items():
        if key in _LISTS:
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ConfigError(f"{key} must be a list of strings")
        elif key in _STRS:
            if not isinstance(value, str):
                raise ConfigError(f"{key} must be a string")
        elif key in _INTS:
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise ConfigError(f"{key} must be a non-negative integer")
        elif key in _BOOLS:
            if not isinstance(value, bool):
                raise ConfigError(f"{key} must be true or false")
        else:
            raise ConfigError(f"unknown config key: {key}")
        setattr(cfg, key, value)

    for key, value in budget.items():
        if key not in ("max_bytes", "max_lines"):
            raise ConfigError(f"unknown key in [index_budget]: {key}")
        if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
            raise ConfigError(f"index_budget.{key} must be a positive integer")
        setattr(cfg, key, value)

    for rule, sev in rules.items():
        if rule not in RULE_DEFAULTS:
            raise ConfigError(f"unknown rule in [rules]: {rule}")
        if sev not in SEVERITIES:
            raise ConfigError(f"rule {rule}: severity must be one of {', '.join(SEVERITIES)}")
        cfg.rules[rule] = sev
    return cfg
