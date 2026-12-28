# vault-lint

[![ci](https://github.com/OrtaMarco/agent-vault-lint/actions/workflows/ci.yml/badge.svg)](https://github.com/OrtaMarco/agent-vault-lint/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Linter for Markdown knowledge bases that several AI agents (Claude Code, Codex, …) and
humans write to. It checks what nobody notices while writing a note: missing
frontmatter, **pending notes nobody has reviewed in weeks**, **index files that grew
past what the agent will load**, notes no index mentions, and broken links.

Zero dependencies, Python ≥ 3.11, fast enough for a pre-commit hook.
Español: [README.es.md](README.es.md).

## Why

An agent memory is usually a folder of notes plus an index (`MEMORY.md`) that the agent
reads first. Claude Code, for one, loads only the first 200 lines / 25 KB of that file —
anything past the limit is dropped **silently**. Meanwhile notes drift: nobody indexes
them, pending items rot, links point to renamed files. Generic Markdown linters check
prose style; link checkers don't know about indexes or review dates. `vault-lint` does.

|  | vault-lint | [mdlint](https://github.com/sidequery/mdlint) | Obsidian link plugins |
|---|:-:|:-:|:-:|
| Runs as CLI / in CI | ✓ | ✓ | ✗ |
| Frontmatter values (enum, ISO date, name = file) | ✓ | fields only | ✗ |
| Review expiry for open notes | ✓ | ✗ | ✗ |
| Index byte/line budget | ✓ | ✗ | ✗ |
| Notes missing from every index | ✓ | orphans | ✗ |
| Broken links / wikilinks | ✓ | ✓ | ✓ |

(Comparison based on each project's documentation; see [DESIGN.md](DESIGN.md).)

## Install and run

```bash
uvx vault-lint path/to/vault        # no install (uv)
pipx run vault-lint path/to/vault   # or pipx
pip install vault-lint              # or into an environment
```

The PyPI package and the command are both `vault-lint`; the repository is `agent-vault-lint`.
To run it from source instead:

```bash
uvx --from . vault-lint path/to/vault   # from a local clone, no install
pip install .                           # from a local clone, into an environment
uvx --from git+https://github.com/OrtaMarco/agent-vault-lint vault-lint path/to/vault   # no clone
```

```text
$ vault-lint tests/fixtures/broken
vault-lint: 7 notes, 1 indexes — 14 error(s), 3 warning(s)
  ✗ memory/MEMORY.md:4  duplicate entry: - [Good note](good-note.md) — fine  [index-duplicate]
  ✗ memory/MEMORY.md:6  ⏳ but `status: closed` in memory/closed-but-pending.md  [status-marker]
  ✗ memory/MEMORY.md:10  entry points to a missing file: ghost.md  [index-dangling]
  ✗ memory/bad-name.md:1  `name` (something-else) differs from the file name (bad-name)  [frontmatter-name]
  · memory/good-note.md:8  [[good-nots]] resolves to no note — did you mean [[good-note]]?  [broken-wikilink]
  ✗ memory/orphan.md  no index (MEMORY.md / INDEX-*.md) links to this note  [unindexed-note]
  · memory/retomar-old.md:1  open for 66 days without review (limit 14): close it …  [pending-note]
  …
```

Exit code: `0` clean, `1` findings at or above `--fail-on` (default `error`), `2` usage/config error.

```text
vault-lint [PATH]
  --config FILE                   default: PATH/vault-lint.toml if it exists
  --format human|json|github      github = workflow annotations
  --fail-on error|warning|never
  --brief                         totals + first errors (for hooks)
  --today YYYY-MM-DD              reference date for expiry (reproducible runs)
```

## The convention it checks (all configurable)

```markdown
---
name: rotate-cache-keys          # = file name
description: Rotate the cache keys quarterly
metadata:
  type: project                  # user | feedback | project | reference
  status: open                   # open | closed | superseded | …
  reviewed: 2026-10-01           # last time someone verified it is still true
---
```

and an index with one line per note:

```markdown
- ⏳ [Rotate the cache keys](rotate-cache-keys.md) — open, reviewed recently
- ✅ [Migrate the queue](retomar-migrate-queue.md) — finished
```

| Rule | Default | Meaning |
|---|---|---|
| `frontmatter-missing` | error | no frontmatter block |
| `frontmatter-name` | error | `name` missing or ≠ file name |
| `frontmatter-description` | error | `description` missing |
| `frontmatter-type` | error | `metadata.type` missing or not allowed |
| `frontmatter-status` | error | `metadata.status` not allowed |
| `frontmatter-reviewed` | error | `metadata.reviewed` is not `YYYY-MM-DD` |
| `stale-review` | warning | open note not reviewed for more than `stale_days` (or never) |
| `pending-note` | warning | `retomar-*` note without status, or open and stale |
| `status-marker` | error | ⏳ on a closed note, or ✅ on an open one |
| `index-budget` | error | index over its byte/line budget |
| `index-duplicate` | error | same entry twice (typical `merge=union` artefact) |
| `index-dangling` | error | index entry to a missing file |
| `unindexed-note` | error | note no index links to |
| `broken-link` | error | relative `.md` link to a missing file |
| `link-escapes-vault` | error | relative link leaving the vault, or an absolute path |
| `broken-wikilink` | warning | `[[x]]` matches no file or `name` (suggests a close match) |

Wikilinks are a warning on purpose: a link to a note that does not exist yet marks
something still to be written. Links inside code blocks are ignored.

## Configuration

Drop a `vault-lint.toml` at the vault root (or pass `--config`). Defaults reproduce the
convention above; [`examples/vault-lint.toml`](examples/vault-lint.toml) documents every key:

```toml
note_globs  = ["docs/**/*.md"]
index_globs = ["docs/README.md"]
types       = ["guide", "reference"]
stale_days  = 30
flat_metadata = true              # accept `type:` at the root, not only under `metadata:`

[index_budget]
max_lines = 150

[rules]
broken-wikilink = "off"
stale-review = "error"
```

## pre-commit and CI

With [pre-commit](https://pre-commit.com):

```yaml
repos:
  - repo: https://github.com/OrtaMarco/agent-vault-lint
    rev: v0.1.0
    hooks:
      - id: vault-lint
```

Or a plain git hook: [`examples/git-hook-pre-commit`](examples/git-hook-pre-commit).
GitHub Action with inline annotations: [`examples/github-action.yml`](examples/github-action.yml).

## Limits (v0.1)

- Frontmatter is a small YAML subset (scalars, one `metadata:` level, block scalars) —
  no PyYAML on purpose. Lists and deeper nesting are ignored, not validated.
- Reports only; no auto-fix. No external URL checking. No heading-anchor checks.
- The default `note_globs` assume notes live under a `memory/` directory.

## Development

```bash
uv run pytest            # tests (synthetic fixture vaults in tests/fixtures)
uv build                 # sdist + wheel
```

## License

MIT © Marco Orta
