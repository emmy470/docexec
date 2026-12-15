from pathlib import Path

import pytest

from docexec.parser.markdown import parse_markdown, parse_markdown_file


@pytest.mark.parametrize(
    ("text", "expected_lines"),
    [
        ("```bash\necho hi\n```\n", [1]),
        ("# Title\n\n```bash\necho hi\n```\n", [3]),
        ("text\n\n```sh\na\n```\n\n```python\nb\n```\n", [3, 7]),
        ("~~~bash\necho hi\n~~~\n", [1]),
        ("````markdown\n```bash\necho hi\n```\n````\n", [1]),
        ("> ```sh\n> echo hi\n> ```\n", [1]),
        ("- item\n\n  ```bash\n  echo hi\n  ```\n", [3]),
        ("```bash\n```\n", [1]),
        ('```bash title="install"\necho hi\n```\n', [1]),
        ("```python\na\n\nb\n```\n", [1]),
        ("```bash\necho hi\n```", [1]),
        ("start\n\n```console\n$ docexec --help\n```\n\nend\n", [3]),
    ],
)
def test_fenced_block_line_numbers(text: str, expected_lines: list[int]) -> None:
    blocks = parse_markdown(text, file="README.md")
    assert [block.line for block in blocks] == expected_lines


def test_language_and_content_are_preserved() -> None:
    blocks = parse_markdown('```bash title="install"\necho hi\n````\n')
    assert blocks[0].lang == "bash"
    assert blocks[0].code == "echo hi\n"
    assert blocks[0].code_start_line == 2


def test_four_backtick_fence_keeps_inner_fence() -> None:
    blocks = parse_markdown("````markdown\n```bash\necho hi\n```\n````\n")
    assert len(blocks) == 1
    assert blocks[0].code == "```bash\necho hi\n```\n"


def test_indented_code_block_is_ignored() -> None:
    assert parse_markdown("    echo hi\n") == []


def test_parse_markdown_file_uses_relative_path() -> None:
    root = Path(__file__).parent / "fixtures"
    path = root / "docs" / "guide.md"

    blocks = parse_markdown_file(path, root=root)

    assert blocks[0].file == "docs/guide.md"
    assert blocks[0].line == 3
