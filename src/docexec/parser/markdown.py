"""Extract fenced code blocks from Markdown documents."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token

_DOCEXEC_COMMENT = re.compile(r"^\s*<!--\s*docexec:(?P<body>.*?)-->\s*$", re.DOTALL)


@dataclass(slots=True)
class RawBlock:
    """A fenced code block before directive parsing."""

    file: str
    line: int
    code_start_line: int
    lang: str
    code: str
    annotation: str | None = None
    annotation_line: int | None = None


def _language(info: str) -> str:
    stripped = info.strip()
    if not stripped:
        return ""
    return stripped.split(maxsplit=1)[0].lower()


def _adjacent_comment(previous: Token | None, start: int) -> tuple[str, int] | None:
    if previous is None or previous.type != "html_block" or previous.map is None:
        return None
    if previous.map[1] != start:
        return None
    match = _DOCEXEC_COMMENT.match(previous.content.strip())
    if match is None:
        return None
    return match.group("body").strip(), previous.map[0] + 1


def parse_markdown(text: str, *, file: str = "<memory>") -> list[RawBlock]:
    """Return every fenced code block, including its 1-based line numbers."""
    tokens = MarkdownIt("commonmark").parse(text)
    blocks: list[RawBlock] = []
    previous: Token | None = None
    for token in tokens:
        if token.type == "fence" and token.map is not None:
            start = token.map[0]
            annotation = _adjacent_comment(previous, start)
            blocks.append(
                RawBlock(
                    file=file,
                    line=start + 1,
                    code_start_line=start + 2,
                    lang=_language(token.info),
                    code=token.content,
                    annotation=annotation[0] if annotation is not None else None,
                    annotation_line=annotation[1] if annotation is not None else None,
                )
            )
        previous = token
    return blocks


def parse_markdown_file(path: Path, *, root: Path | None = None) -> list[RawBlock]:
    """Read a Markdown file and return its fenced code blocks."""
    text = path.read_text(encoding="utf-8")
    if root is None:
        name = path.as_posix()
    else:
        try:
            name = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            name = path.as_posix()
    return parse_markdown(text, file=name)
