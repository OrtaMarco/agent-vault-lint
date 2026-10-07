"""Lint rules. ``run`` returns every finding with its configured severity."""

from __future__ import annotations

import datetime
import difflib
import posixpath
import re
from dataclasses import dataclass
from urllib.parse import unquote

from vault_lint.vault import Doc, Vault

WIKI_RE = re.compile(r"\[\[([^\]|#\\]+)(?:[#|\\][^\]]*)?\]\]")
MDLINK_RE = re.compile(r"\]\((?:<([^>]+\.md)(?:#[^>]*)?>|([^)\s<>]+\.md)(?:#[^)]*)?)\)")
INDEX_ENTRY_RE = re.compile(r"^[ \t]*[-*+][ \t]+.*\]\(")  # list item that contains a link
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.\-]+:|^//")  # 2+ chars: `C:` is a drive, not a scheme
DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    path: str
    message: str
    line: int | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "path": self.path,
            "line": self.line,
            "message": self.message,
        }


class _Collector:
    def __init__(self, vault: Vault) -> None:
        self.vault = vault
        self.findings: list[Finding] = []

    def add(self, rule: str, doc_or_path: Doc | str, message: str, line: int | None = None) -> None:
        sev = self.vault.cfg.severity(rule)
        if sev == "off":
            return
        path = doc_or_path.rel if isinstance(doc_or_path, Doc) else doc_or_path
        self.findings.append(Finding(rule, sev, path, message, line))


def _target(m: re.Match[str]) -> str:
    return m.group(1) or m.group(2)


def _md_links(doc: Doc) -> list[tuple[str, int]]:
    """Return ``(raw target, line)`` for relative ``.md`` links outside code."""
    out = []
    for m in MDLINK_RE.finditer(doc.scan_text):
        target = _target(m)
        if SCHEME_RE.match(target):
            continue
        out.append((target, doc.line_of(m.start())))
    return out


def _resolve(doc: Doc, target: str) -> tuple[str | None, bool]:
    """Resolve a relative link to a vault-relative path.

    Returns ``(path, escapes)``: ``path`` is ``None`` when the link is absolute or
    leaves the vault, in which case ``escapes`` is true.
    """
    target = unquote(target)
    if target.startswith(("/", "\\")) or DRIVE_RE.match(target):
        return None, True
    joined = posixpath.normpath(posixpath.join(posixpath.dirname(doc.rel), target.replace("\\", "/")))
    if joined == ".." or joined.startswith("../"):
        return None, True
    return joined, False


def _parse_date(value: str) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _check_frontmatter(c: _Collector) -> None:
    cfg = c.vault.cfg
    for doc in c.vault.notes:
        if doc.fm is None:
            c.add("frontmatter-missing", doc, "note has no frontmatter block", 1)
            continue
        fm = doc.fm
        name = fm.top.get("name")
        if not name:
            c.add("frontmatter-name", doc, "missing `name`", 1)
        elif name != doc.stem:
            c.add("frontmatter-name", doc, f"`name` ({name}) differs from the file name ({doc.stem})", 1)
        if not fm.top.get("description"):
            c.add("frontmatter-description", doc, "missing or empty `description`", 1)
        type_ = fm.get("type", flat=cfg.flat_metadata)
        if not type_:
            c.add("frontmatter-type", doc, "missing `metadata.type`", 1)
        elif type_ not in cfg.types:
            c.add("frontmatter-type", doc, f"invalid `metadata.type` «{type_}» (allowed: {', '.join(cfg.types)})", 1)
        status = fm.get("status", flat=cfg.flat_metadata)
        if status and status not in cfg.statuses:
            c.add("frontmatter-status", doc, f"invalid `metadata.status` «{status}» (allowed: {', '.join(cfg.statuses)})", 1)
        reviewed = fm.get("reviewed", flat=cfg.flat_metadata)
        if reviewed and _parse_date(reviewed) is None:
            c.add("frontmatter-reviewed", doc, f"`metadata.reviewed` «{reviewed}» is not an ISO date (YYYY-MM-DD)", 1)


def _index_entries(vault: Vault) -> list[tuple[Doc, str, Doc | None, str, int]]:
    """Return ``(index, resolved path, target doc, line text, line number)`` per index link."""
    entries = []
    for idx in vault.indexes:
        for lineno, line in enumerate(idx.scan_text.splitlines(), 1):
            for m in MDLINK_RE.finditer(line):
                target = _target(m)
                if SCHEME_RE.match(target):
                    continue
                resolved, escapes = _resolve(idx, target)
                if escapes:
                    continue  # reported by link-escapes-vault
                entries.append((idx, target, vault.docs.get(resolved), line, lineno))
    return entries


def _check_indexes(c: _Collector) -> dict[str, bool]:
    """Index rules. Returns ``{note path: has a pending marker in some index}``."""
    vault, cfg = c.vault, c.vault.cfg
    pending_marked: dict[str, bool] = {}
    indexed: set[str] = set()
    for idx, target, doc, line, lineno in _index_entries(vault):
        if doc is None:
            c.add("index-dangling", idx, f"entry points to a missing file: {target}", lineno)
            continue
        indexed.add(doc.rel)
        if not INDEX_ENTRY_RE.match(line):
            continue
        head = line.split("—")[0]
        pending, done = cfg.pending_marker in head, cfg.done_marker in head
        if pending:
            pending_marked[doc.rel] = True
        status = doc.fm.get("status", flat=cfg.flat_metadata) if doc.fm else None
        if pending and status == cfg.closed_status:
            c.add("status-marker", idx, f"{cfg.pending_marker} but `status: {status}` in {doc.rel}", lineno)
        if done and status == cfg.open_status:
            c.add("status-marker", idx, f"{cfg.done_marker} but `status: {status}` in {doc.rel}", lineno)

    for note in vault.notes:
        if note.rel not in indexed:
            c.add("unindexed-note", note, "no index (MEMORY.md / INDEX-*.md) links to this note")

    for idx in vault.indexes:
        lines = idx.text.splitlines()
        if idx.size > cfg.max_bytes or len(lines) > cfg.max_lines:
            c.add(
                "index-budget",
                idx,
                f"{idx.size} bytes / {len(lines)} lines exceeds the budget "
                f"({cfg.max_bytes} bytes / {cfg.max_lines} lines)",
            )
        seen: dict[str, int] = {}
        for lineno, line in enumerate(lines, 1):
            if INDEX_ENTRY_RE.match(line):
                if line in seen and seen[line] == 1:
                    c.add("index-duplicate", idx, f"duplicate entry: {line.strip()[:80]}", lineno)
                seen[line] = seen.get(line, 0) + 1
    return pending_marked


def _check_staleness(c: _Collector, pending_marked: dict[str, bool], today: datetime.date) -> None:
    cfg = c.vault.cfg
    for note in c.vault.notes:
        if note.fm is None:
            continue
        status = note.fm.get("status", flat=cfg.flat_metadata)
        is_pending_name = any(note.stem.startswith(p) for p in cfg.pending_prefixes)
        if is_pending_name and not status:
            c.add("pending-note", note, "pending note (name prefix) has no `metadata.status`", 1)
            continue
        is_open = status == cfg.open_status or (pending_marked.get(note.rel) and status != cfg.closed_status)
        if not is_open:
            continue
        rule = "pending-note" if is_pending_name else "stale-review"
        reviewed = note.fm.get("reviewed", flat=cfg.flat_metadata)
        if not reviewed:
            c.add(rule, note, "open note without `metadata.reviewed`", 1)
            continue
        date = _parse_date(reviewed)
        if date is None:
            continue  # frontmatter-reviewed already reports it
        age = (today - date).days
        if age > cfg.stale_days:
            c.add(
                rule,
                note,
                f"open for {age} days without review (limit {cfg.stale_days}): "
                f"close it (`status: {cfg.closed_status}`) or renew `reviewed`",
                1,
            )


def _check_links(c: _Collector) -> None:
    vault = c.vault
    resolvable = {d.stem for d in vault.docs.values()}
    for d in vault.docs.values():
        if d.fm and d.fm.top.get("name"):
            resolvable.add(d.fm.top["name"])

    for doc in vault.docs.values():
        for target, line in _md_links(doc):
            resolved, escapes = _resolve(doc, target)
            if escapes:
                c.add("link-escapes-vault", doc, f"link leaves the vault: {target}", line)
            elif resolved not in vault.docs and not doc.is_index:
                # index entries are covered by index-dangling
                c.add("broken-link", doc, f"link to a missing file: {target}", line)

        reported: set[str] = set()
        for m in WIKI_RE.finditer(doc.scan_text):
            raw = m.group(1).strip()
            t = posixpath.basename(raw)
            t = t[:-3] if t.endswith(".md") else t
            if not t or t in resolvable or t in reported:
                continue
            reported.add(t)
            close = difflib.get_close_matches(t, resolvable, n=1, cutoff=0.75)
            hint = f" — did you mean [[{close[0]}]]?" if close else " — fine if it marks a note still to be written"
            c.add("broken-wikilink", doc, f"[[{t}]] resolves to no note{hint}", doc.line_of(m.start(1)))


def run(vault: Vault, today: datetime.date) -> list[Finding]:
    c = _Collector(vault)
    _check_frontmatter(c)
    pending_marked = _check_indexes(c)
    _check_staleness(c, pending_marked, today)
    _check_links(c)
    return sorted(c.findings, key=lambda f: (f.path, f.line or 0, f.rule, f.message))
