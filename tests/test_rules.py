import datetime
import json
from pathlib import Path

import pytest

from vault_lint import rules
from vault_lint.cli import main
from vault_lint.config import Config, ConfigError, load
from vault_lint.vault import scan

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = datetime.date(2026, 10, 6)


def lint(root: Path, cfg: Config | None = None):
    cfg = cfg or Config()
    return rules.run(scan(root, cfg), TODAY)


def by_rule(findings):
    out: dict[str, list] = {}
    for f in findings:
        out.setdefault(f.rule, []).append(f)
    return out


def make_vault(tmp_path: Path, files: dict[str, str]) -> Path:
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="")
    return tmp_path


def note(name: str, extra: str = "", type_: str = "reference") -> str:
    return f"---\nname: {name}\ndescription: d\nmetadata:\n  type: {type_}\n{extra}---\n\nbody\n"


def test_clean_fixture_has_no_findings():
    assert lint(FIXTURES / "clean") == []


def test_broken_fixture_triggers_every_expected_rule():
    got = by_rule(lint(FIXTURES / "broken"))
    assert set(got) == {
        "frontmatter-missing",
        "frontmatter-name",
        "frontmatter-description",
        "frontmatter-type",
        "frontmatter-status",
        "frontmatter-reviewed",
        "pending-note",
        "status-marker",
        "index-duplicate",
        "index-dangling",
        "unindexed-note",
        "broken-link",
        "link-escapes-vault",
        "broken-wikilink",
    }
    assert len(got["status-marker"]) == 2
    assert len(got["link-escapes-vault"]) == 2
    assert got["pending-note"][0].path == "memory/retomar-old.md"
    assert got["unindexed-note"][0].path == "memory/orphan.md"
    assert got["index-dangling"][0].line == 10


def test_wikilink_suggestion_and_legit_missing():
    msgs = {f.message for f in lint(FIXTURES / "broken") if f.rule == "broken-wikilink"}
    assert any("good-nots" in m and "did you mean [[good-note]]" in m for m in msgs)
    assert any("to-write-later" in m and "still to be written" in m for m in msgs)


def test_severities_and_off():
    cfg = Config()
    cfg.rules["unindexed-note"] = "off"
    cfg.rules["broken-wikilink"] = "error"
    got = by_rule(lint(FIXTURES / "broken", cfg))
    assert "unindexed-note" not in got
    assert all(f.severity == "error" for f in got["broken-wikilink"])


def test_stale_review_threshold(tmp_path):
    root = make_vault(
        tmp_path,
        {
            "memory/MEMORY.md": "- [A](a.md) — x\n- [B](b.md) — x\n- [C](c.md) — x\n",
            "memory/a.md": note("a", "  status: open\n  reviewed: 2026-09-22\n"),  # 14 days: ok
            "memory/b.md": note("b", "  status: open\n  reviewed: 2026-09-21\n"),  # 15 days: stale
            "memory/c.md": note("c", "  status: open\n"),  # no reviewed
        },
    )
    got = lint(root)
    assert {(f.path, f.rule) for f in got} == {
        ("memory/b.md", "stale-review"),
        ("memory/c.md", "stale-review"),
    }
    cfg = Config(stale_days=30)
    assert [f.path for f in lint(root, cfg)] == ["memory/c.md"]


def test_pending_marker_in_index_counts_as_open(tmp_path):
    root = make_vault(
        tmp_path,
        {
            "memory/MEMORY.md": "- ⏳ [A](a.md) — x\n",
            "memory/a.md": note("a", "  reviewed: 2026-01-01\n"),  # no status, marker only
        },
    )
    assert [f.rule for f in lint(root)] == ["stale-review"]


def test_pending_prefix_without_status(tmp_path):
    root = make_vault(
        tmp_path,
        {"memory/MEMORY.md": "- [A](retomar-a.md) — x\n", "memory/retomar-a.md": note("retomar-a")},
    )
    assert [f.rule for f in lint(root)] == ["pending-note"]


def test_index_budget_bytes_and_lines(tmp_path):
    entries = "".join(f"- [N{i}](n{i}.md) — x\n" for i in range(5))
    files = {"memory/MEMORY.md": entries}
    files.update({f"memory/n{i}.md": note(f"n{i}") for i in range(5)})
    root = make_vault(tmp_path, files)
    assert lint(root) == []
    cfg = Config(max_lines=4)
    assert [f.rule for f in lint(root, cfg)] == ["index-budget"]
    cfg = Config(max_bytes=50)
    assert [f.rule for f in lint(root, cfg)] == ["index-budget"]


def test_custom_globs_flat_metadata_and_enums(tmp_path):
    root = make_vault(
        tmp_path,
        {
            "INDEX.md": "- [A](docs/a.md) — x\n",
            "docs/a.md": "---\nname: a\ndescription: d\ntype: guide\n---\n",
        },
    )
    cfg = Config(note_globs=["docs/**/*.md"], index_globs=["INDEX.md"], types=["guide"], flat_metadata=True)
    assert lint(root, cfg) == []
    cfg.flat_metadata = False
    assert [f.rule for f in lint(root, cfg)] == ["frontmatter-type"]


def test_crlf_frontmatter(tmp_path):
    text = note("a").replace("\n", "\r\n")
    root = make_vault(tmp_path, {"memory/MEMORY.md": "- [A](a.md) — x\n", "memory/a.md": text})
    assert lint(root) == []


def test_links_with_anchors_urls_and_encoding(tmp_path):
    body = (
        "---\nname: a\ndescription: d\nmetadata:\n  type: user\n---\n"
        "[x](b.md#section) [y](https://example.com/x.md) [z](<my file.md>) [w](my%20file.md)\n"
    )
    root = make_vault(
        tmp_path,
        {
            "memory/MEMORY.md": "- [A](a.md) — x\n- [B](b.md) — x\n- [M](<my file.md>) — x\n",
            "memory/a.md": body,
            "memory/b.md": note("b"),
            "memory/my file.md": note("my file"),
        },
    )
    assert lint(root) == []


def test_exclude_dirs(tmp_path):
    root = make_vault(
        tmp_path,
        {"memory/MEMORY.md": "", "node_modules/memory/x.md": "no frontmatter"},
    )
    assert lint(root) == []


def test_config_loading(tmp_path):
    p = tmp_path / "vault-lint.toml"
    p.write_text('stale_days = 3\n[index_budget]\nmax_lines = 10\n[rules]\nstale-review = "error"\n')
    cfg = load(p)
    assert (cfg.stale_days, cfg.max_lines, cfg.max_bytes) == (3, 10, 20480)
    assert cfg.severity("stale-review") == "error"


def test_example_config_equals_defaults():
    example = load(Path(__file__).parent.parent / "examples" / "vault-lint.toml")
    assert example == Config()


@pytest.mark.parametrize(
    "content",
    ["bogus = 1", "stale_days = 'x'", '[rules]\nnope = "error"', '[rules]\nstale-review = "fatal"', "= broken"],
)
def test_config_errors(tmp_path, content):
    p = tmp_path / "c.toml"
    p.write_text(content)
    with pytest.raises(ConfigError):
        load(p)


def test_cli_exit_codes_and_formats(capsys):
    assert main([str(FIXTURES / "clean"), "--today", "2026-10-06"]) == 0
    assert main([str(FIXTURES / "broken"), "--today", "2026-10-06"]) == 1
    capsys.readouterr()

    assert main([str(FIXTURES / "broken"), "--format", "json", "--fail-on", "never", "--today", "2026-10-06"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["errors"] > 0 and data["warnings"] > 0
    assert {"rule", "severity", "path", "line", "message"} <= set(data["findings"][0])

    main([str(FIXTURES / "broken"), "--format", "github", "--fail-on", "never", "--today", "2026-10-06"])
    assert "::error file=memory/" in capsys.readouterr().out


def test_cli_fail_on_warning(tmp_path):
    root = make_vault(
        tmp_path,
        {"memory/MEMORY.md": "- [A](a.md) — x\n", "memory/a.md": note("a", "  status: open\n  reviewed: 2020-01-01\n")},
    )
    assert main([str(root), "--today", "2026-10-06"]) == 0  # warning only
    assert main([str(root), "--today", "2026-10-06", "--fail-on", "warning"]) == 1


def test_cli_usage_errors(tmp_path, capsys):
    assert main([str(tmp_path / "nope")]) == 2
    assert main([str(tmp_path), "--today", "yesterday"]) == 2
    bad = tmp_path / "vault-lint.toml"
    bad.write_text("bogus = 1")
    assert main([str(tmp_path)]) == 2
    assert "unknown config key" in capsys.readouterr().err


def test_cli_brief(capsys):
    main([str(FIXTURES / "broken"), "--brief", "--today", "2026-10-06"])
    out = capsys.readouterr().out
    assert out.startswith("vault-lint:")
    assert "[broken-wikilink]" not in out  # warnings hidden in brief
