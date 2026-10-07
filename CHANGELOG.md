# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/); versions follow [SemVer](https://semver.org/).

## [Unreleased]

## [0.1.0]

First version (not yet published).

### Added
- 16 rules: frontmatter (`name`, `description`, `metadata.type/status/reviewed`),
  review expiry for open notes, `retomar-*` pending notes, ⏳/✅ index markers vs
  `status`, index byte/line budget, duplicate and dangling index entries, notes no
  index links to, broken relative links, links leaving the vault, broken wikilinks
  (with a "did you mean" suggestion).
- `vault-lint.toml` configuration: globs, allowed types/statuses, thresholds,
  markers, per-rule severity (`error` / `warning` / `off`).
- Output formats `human`, `json`, `github` (workflow annotations); `--brief` for hooks.
- Exit codes `0` / `1` / `2`; `--fail-on error|warning|never`; `--today` for reproducible runs.
- `.pre-commit-hooks.yaml`, plain git hook and GitHub Action examples.

### Changed relative to the script it grew from
- Links and wikilinks inside code blocks and inline code are ignored.
- The exit code reflects errors by default (the original exited 0 unless `--strict`).
