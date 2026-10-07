# DESIGN — vault-lint

> Working name was `agent-vault-lint`. The PyPI distribution and the command are
> both **`vault-lint`** (checked free on PyPI on 2026-10-06; the GitHub repo stays
> `OrtaMarco/agent-vault-lint`). One name for `pip install`, `uvx` and the CLI beats
> a distribution/command mismatch.

## Problem

Several AI agents (Claude Code, Codex, Hermes…) and humans write to one shared
folder of Markdown notes. Nobody reviews it note by note, so it rots in ways that
are invisible while writing:

- notes without the frontmatter agents rely on to find them;
- an index file (`MEMORY.md`) that silently grows past what the agent loads
  (Claude Code reads only the first 200 lines / 25 KB — the rest is lost without a
  warning);
- notes no index mentions (the agent never finds them);
- pending items (`status: open`) nobody has re-checked in weeks;
- wikilinks to renamed notes, links that point outside the vault.

Generic Markdown linters check prose style or link syntax. None of them knows
what an *agent memory index* is.

## User

Someone who keeps a Git-versioned Markdown knowledge base shared between agents
and/or people, and wants a fast, dependency-free check in pre-commit and CI.

## Competitors (searched 2026-10-06)

| Tool | What it does | Gap vs. this project |
|---|---|---|
| [mdlint](https://github.com/sidequery/mdlint) (Rust, MIT) | links, wikilinks, anchors, required frontmatter *fields*, orphans | no frontmatter value validation, no staleness, no index budget |
| [Cairn Vault Linter](https://community.obsidian.md/plugins/cairn-vault-linter) | Obsidian plugin: broken links, headings, aliases | Obsidian-only (no CLI/CI), no frontmatter/staleness/budget |
| [rumdl](https://community.obsidian.md/plugins/rumdl) | 50+ Markdown style rules | style, not knowledge-base semantics |
| `wiki-lint` agent skills (claude-obsidian et al.) | LLM-driven audits of an Obsidian wiki | skills, not a deterministic CLI for hooks/CI |
| `memory_lint` in ai-memory | stale pages, dangling links | tied to that tool's SQLite index and schema |

Nothing found covers the combination that matters here: **index byte/line budget,
review-date expiry for pending notes, "note not in any index", ⏳/✅ vs `status`
consistency**, as a configurable CLI with exit codes. That combination is the
differentiator; plain link checking is table stakes and is kept small.
(Search was not exhaustive — see the report.)

## Language: Python

- The input linter is already Python, standard library only.
- `uvx vault-lint` / `pipx run vault-lint` run it with zero setup; publishable on PyPI.
- Python ≥ 3.11 gives `tomllib` in the stdlib, so config needs **no dependencies**.
- A linter that runs in a git hook must start fast; a stdlib script does (no
  imports beyond the standard library, no YAML library).

Frontmatter is parsed with a deliberately small YAML subset (scalars, one nested
mapping level such as `metadata:`, quoted strings, block scalars for text) rather
than adding PyYAML. Anything outside that subset is reported as a frontmatter
error instead of guessed.

## Scope of v0.1.0

Rules (each has an id, a default severity, and can be set to `error|warning|off`):

| id | default | checks |
|---|---|---|
| `frontmatter-missing` | error | note has no `---` frontmatter block |
| `frontmatter-name` | error | `name` missing or ≠ file name |
| `frontmatter-description` | error | `description` missing/empty |
| `frontmatter-type` | error | `metadata.type` missing or not in the allowed set |
| `frontmatter-status` | error | `metadata.status` not in the allowed set |
| `frontmatter-reviewed` | error | `metadata.reviewed` not an ISO date |
| `stale-review` | warning | `status: open` note whose `reviewed` is older than N days (or missing) |
| `pending-note` | warning | `retomar-*` note without `status`, or open and unreviewed > N days |
| `status-marker` | error | index line marker (⏳/✅) contradicts the note's `status` |
| `index-budget` | error | index over its byte/line budget |
| `index-duplicate` | error | duplicated entry line in an index (a `merge=union` artefact) |
| `index-dangling` | error | index entry points to a file that does not exist |
| `unindexed-note` | error | note that no index links to |
| `broken-link` | error | relative `.md` link to a file that does not exist |
| `link-escapes-vault` | error | relative link that leaves the vault, or an absolute path |
| `broken-wikilink` | warning | `[[target]]` resolves to no file/`name`; suggests a close match |

Wikilinks are a warning by design: in this convention a link to a note that does
not exist yet marks something worth writing.

Other deliverables: `vault-lint.toml` config, human / JSON / GitHub-annotation
output, `.pre-commit-hooks.yaml` + plain git hook, GitHub Action example, a
synthetic fixture vault, tests.

### Configuration (`vault-lint.toml`, or `--config`)

Defaults reproduce the conventions of the original vault, so zero config works
for that layout; everything is overridable:

```toml
note_globs  = ["**/memory/**/*.md"]      # what is a "note"
index_globs = ["**/MEMORY.md", "**/INDEX-*.md"]
exclude     = [".git", ".obsidian", "node_modules"]   # directory names

types    = ["user", "feedback", "project", "reference"]
statuses = ["open", "closed", "superseded", "accepted", "proposed", "rejected"]

stale_days   = 14
pending_prefixes = ["retomar-"]
pending_marker = "⏳"
done_marker    = "✅"

[index_budget]
max_bytes = 20480        # warn before the agent's 25 KB cut-off
max_lines = 180

[rules]
stale-review = "warning" # "error" | "warning" | "off"
```

### CLI

```
vault-lint [PATH]                      # lint PATH (default .)
  --config FILE                        # default: PATH/vault-lint.toml if present
  --format human|json|github
  --fail-on error|warning|never        # default: error
  --brief                              # totals + first errors (for hooks)
  --today YYYY-MM-DD                   # reproducible staleness (tests, CI)
  --version
```

Exit codes: `0` clean (per `--fail-on`), `1` findings at/above the threshold,
`2` usage or config error.

## Non-goals

- Prose/Markdown style (use rumdl, markdownlint).
- Auto-fixing. v0.1 reports only.
- Full YAML, heading anchors, images, code-aware semantic checks.
- Checking external URLs.
- Replacing a search index or database.

## Differences from the seed script

- Configurable (globs, enums, thresholds, per-rule severity) instead of constants.
- Exit code is meaningful by default; the seed always exited 0 unless `--strict`.
- Links and wikilinks inside code fences / inline code are ignored.
- Vault root is the argument, not "the parent of the script".
- No hard-coded personal paths or Windows quirks; paths are normalised to `/`.
- JSON and GitHub annotation output; real tests.
