"""Vault scanning: file discovery, glob matching, text helpers."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from vault_lint import frontmatter
from vault_lint.config import Config


@lru_cache(maxsize=256)
def _glob_regex(pattern: str) -> re.Pattern[str]:
    """Translate a glob (``*``, ``?``, ``**``) over ``/``-separated paths to a regex."""
    out: list[str] = []
    i = 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif c == "*":
            out.append("[^/]*")
            i += 1
        elif c == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(c))
            i += 1
    return re.compile("".join(out) + r"\Z")


def match_any(path: str, globs: list[str]) -> bool:
    return any(_glob_regex(g).match(path) for g in globs)


_FENCE_LINE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)+?\1", re.S)


def blank_code(text: str) -> str:
    """Replace fenced and inline code with spaces, preserving offsets and newlines."""
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines(keepends=True):
        m = _FENCE_LINE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * 3
            out.append(re.sub(r"[^\r\n]", " ", line))
        elif fence is not None:
            if m and m.group(1).startswith(fence):
                fence = None
            out.append(re.sub(r"[^\r\n]", " ", line))
        else:
            out.append(line)
    text = "".join(out)
    return _INLINE_CODE_RE.sub(lambda mo: re.sub(r"[^\r\n]", " ", mo.group(0)), text)


@dataclass
class Doc:
    rel: str  # posix path relative to the vault root
    path: Path
    text: str
    size: int
    is_note: bool
    is_index: bool
    fm_block: str | None = None
    fm: frontmatter.Frontmatter | None = None
    scan_text: str = ""  # text with code blanked, used for link extraction

    @property
    def stem(self) -> str:
        return self.rel.rsplit("/", 1)[-1][:-3]

    def line_of(self, offset: int) -> int:
        return self.text.count("\n", 0, offset) + 1


@dataclass
class Vault:
    root: Path
    cfg: Config
    docs: dict[str, Doc] = field(default_factory=dict)

    @property
    def notes(self) -> list[Doc]:
        return [d for d in self.docs.values() if d.is_note]

    @property
    def indexes(self) -> list[Doc]:
        return [d for d in self.docs.values() if d.is_index]


def scan(root: Path, cfg: Config) -> Vault:
    vault = Vault(root=root, cfg=cfg)
    excluded = set(cfg.exclude)
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in excluded)
        for name in sorted(files):
            if not name.endswith(".md"):
                continue
            full = Path(dirpath) / name
            rel = full.relative_to(root).as_posix()
            data = full.read_bytes()
            text = data.decode("utf-8", errors="replace")
            is_index = match_any(rel, cfg.index_globs)
            is_note = match_any(rel, cfg.note_globs) and not is_index
            doc = Doc(rel=rel, path=full, text=text, size=len(data), is_note=is_note, is_index=is_index)
            block, _body = frontmatter.split(text)
            if block is not None:
                doc.fm_block = block
                doc.fm = frontmatter.parse(block)
            doc.scan_text = blank_code(text)
            vault.docs[rel] = doc
    return vault
