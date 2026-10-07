from vault_lint import frontmatter as fm


def test_split_absent_and_present():
    assert fm.split("hello\n") == (None, "hello\n")
    block, body = fm.split("---\nname: a\n---\nbody\n")
    assert block == "name: a" and body == "body\n"


def test_unclosed_fence_is_not_frontmatter():
    assert fm.split("---\nname: a\nbody\n")[0] is None


def test_parse_scalars_quotes_comments_and_nesting():
    parsed = fm.parse(
        'name: a\ndescription: "has: colon"\nother: plain # comment\n'
        "metadata:\n  type: user\n  status: 'open'\n  reviewed: 2026-10-01\n"
    )
    assert parsed.top == {"name": "a", "description": "has: colon", "other": "plain"}
    assert parsed.get("type") == "user"
    assert parsed.get("status") == "open"
    assert parsed.get("reviewed") == "2026-10-01"


def test_block_scalar_and_following_keys():
    parsed = fm.parse("description: >\n  folded text\n  more\nname: a\n")
    assert parsed.top["description"] == "folded text more"
    assert parsed.top["name"] == "a"


def test_flat_fallback():
    parsed = fm.parse("type: user\n")
    assert parsed.get("type") is None
    assert parsed.get("type", flat=True) == "user"


def test_nested_does_not_leak_to_top():
    parsed = fm.parse("metadata:\n  name: inner\n")
    assert "name" not in parsed.top
