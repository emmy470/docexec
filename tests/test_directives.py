import pytest

from docexec.parser import parse_text
from docexec.parser.directives import DirectiveError


def test_inline_directives_are_parsed_and_stripped() -> None:
    text = (
        "```bash\n"
        "# docexec: assert-exit 0\n"
        '# docexec: stdout-contains "Usage:"\n'
        "mytool --help\n"
        "```\n"
    )

    block = parse_text(text, file="README.md")[0]

    assert block.line == 1
    assert block.code == "mytool --help\n"
    assert block.code_start_line == 4
    assert block.default is False
    assert [(d.name, d.value, d.line) for d in block.directives] == [
        ("assert-exit", "0", 2),
        ("stdout-contains", "Usage:", 3),
    ]


def test_html_comment_directives() -> None:
    text = (
        '<!-- docexec: assert-exit 0; stdout-contains "Usage:" -->\n```bash\nmytool --help\n```\n'
    )

    block = parse_text(text, file="README.md")[0]

    assert block.code == "mytool --help\n"
    assert [(d.name, d.value, d.line) for d in block.directives] == [
        ("assert-exit", "0", 1),
        ("stdout-contains", "Usage:", 1),
    ]


def test_both_carriers_are_combined() -> None:
    text = "<!-- docexec: timeout 10 -->\n```bash\n# docexec: skip\nmytool --help\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert [(d.name, d.line) for d in block.directives] == [("timeout", 1), ("skip", 3)]
    assert block.code == "mytool --help\n"


def test_quoted_semicolon_is_not_a_separator() -> None:
    text = '<!-- docexec: stdout-contains "a; b" -->\n```bash\necho "a; b"\n```\n'

    block = parse_text(text, file="README.md")[0]

    directive = block.first("stdout-contains")
    assert directive is not None
    assert directive.value == "a; b"


def test_extra_semicolons_and_whitespace_are_ignored() -> None:
    text = "<!-- docexec: ;;  assert-exit 0 ;;  -->\n```bash\necho hi\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert [(d.name, d.value) for d in block.directives] == [("assert-exit", "0")]


def test_unknown_directive_reports_file_and_line() -> None:
    text = "<!-- docexec: nope -->\n```bash\necho hi\n```\n"

    with pytest.raises(DirectiveError, match=r"README\.md:1: unknown directive 'nope'"):
        parse_text(text, file="README.md")


def test_missing_value_reports_line() -> None:
    text = "```bash\n# docexec: assert-exit\necho hi\n```\n"

    with pytest.raises(DirectiveError, match=r"README\.md:2: assert-exit requires a value"):
        parse_text(text, file="README.md")


def test_invalid_integer_reports_line() -> None:
    text = "```bash\n# docexec: timeout soon\necho hi\n```\n"

    with pytest.raises(DirectiveError, match=r"README\.md:2: timeout expects an integer"):
        parse_text(text, file="README.md")


def test_invalid_regex_reports_line() -> None:
    text = '```bash\n# docexec: stdout-regex "["\necho hi\n```\n'

    with pytest.raises(DirectiveError, match=r"README\.md:2: invalid stdout-regex"):
        parse_text(text, file="README.md")


def test_duplicate_scalar_reports_second_line() -> None:
    text = "```bash\n# docexec: timeout 10\n# docexec: timeout 20\necho hi\n```\n"

    with pytest.raises(
        DirectiveError,
        match=r"README\.md:3: duplicate directive 'timeout' \(first defined at line 2\)",
    ):
        parse_text(text, file="README.md")


def test_names_are_case_insensitive() -> None:
    text = "```bash\n# docexec: SKIP\nmytool\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert block.first("skip") is not None
    assert block.code == "mytool\n"


def test_no_value_directive_rejects_value() -> None:
    text = "```bash\n# docexec: skip because\nmytool\n```\n"

    with pytest.raises(DirectiveError, match=r"README\.md:2: skip takes no value"):
        parse_text(text, file="README.md")


def test_directive_after_code_is_not_parsed() -> None:
    text = "```bash\necho hi\n# docexec: skip\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert block.default is True
    assert block.code == "echo hi\n# docexec: skip\n"


def test_require_env_is_normalized() -> None:
    text = "<!-- docexec: require-env TOKEN, REGION -->\n```bash\necho hi\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert block.first("require-env") is not None
    assert block.first("require-env").value == "TOKEN,REGION"


def test_html_comment_must_be_adjacent() -> None:
    text = "<!-- docexec: skip -->\n\n```bash\necho hi\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert block.default is True


def test_block_without_directives_uses_default() -> None:
    text = "```bash\necho hi\n```\n"

    block = parse_text(text, file="README.md")[0]

    assert block.default is True
    assert block.directives == []
