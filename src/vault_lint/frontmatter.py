"""Minimal YAML-subset frontmatter parser (no dependencies).

Supported: top-level ``key: value`` scalars (plain or quoted), block scalars
(``|`` / ``>``), and one level of nested mapping (``metadata:`` + indented
``key: value`` lines). Anything else on a line is ignored for lookup purposes;
only a missing closing fence or an unreadable key line is reported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_FENCE_RE = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_KEY_RE = re.compile(r"^(?P<indent>[ \t]*)(?P<key>[A-Za-z0-9_][\w.\-]*)[ \t]*:(?:[ \t]+(?P<val>.*?))?[ \t]*$")
_BLOCK_MARKERS = {"|", ">", "|-", ">-", "|+", ">+"}


@dataclass
class Frontmatter:
    """Parsed frontmatter: ``top`` holds root keys, ``nested`` maps parent → keys."""

    top: dict[str, str] = field(default_factory=dict)
    nested: dict[str, dict[str, str]] = field(default_factory=dict)

    def get(self, key: str, *, flat: bool = False) -> str | None:
        """Return ``metadata.<key>``; with ``flat`` also accept a root-level ``<key>``."""
        value = self.nested.get("metadata", {}).get(key)
        if value is None and flat:
            value = self.top.get(key)
        return value


def _unquote(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        return raw[1:-1]
    # strip trailing YAML comment on plain scalars
    return re.sub(r"[ \t]+#.*$", "", raw)


def split(text: str) -> tuple[str | None, str]:
    """Return ``(frontmatter_block, body)``; block is ``None`` when absent."""
    match = _FENCE_RE.match(text)
    if not match:
        return None, text
    return match.group(1), text[match.end():]


def parse(block: str) -> Frontmatter:
    fm = Frontmatter()
    lines = block.splitlines()
    parent: str | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _KEY_RE.match(line)
        if not m:
            continue
        indent = len(m.group("indent").expandtabs(2))
        key, val = m.group("key"), m.group("val")
        val = "" if val is None else val
        if val in _BLOCK_MARKERS:
            body: list[str] = []
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
                body.append(lines[i].strip())
                i += 1
            val = " ".join(b for b in body if b)
        else:
            val = _unquote(val)
        if indent == 0:
            parent = key if val == "" else None
            if val == "":
                fm.nested.setdefault(key, {})
            else:
                fm.top[key] = val
        elif parent is not None:
            fm.nested[parent][key] = val
    return fm
