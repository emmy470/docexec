"""Extract executable code blocks from reStructuredText documents."""

from __future__ import annotations

import re
import textwrap
from pathlib import Path

from docexec.parser.markdown import RawBlock

_CODE_DIRECTIVE = re.compile(
    r"^(?P<indent>[ \t]*)\.\.\s+(?:code-block|code)::\s*(?P<lang>\S+)?\s*$"
)
_DOCEXEC_COMMENT = re.compile(r"^(?P<indent>[ \t]*)\.\.\s+docexec:\s*(?P<body>.*)$")
_OPTION = re.compile(r"^[ \t]+:[^:]+:")


def _indent_width(line: str) -> int:
    expanded = line.expandtabs(8)
    return len(expanded) - len(expanded.lstrip(" "))


def _strip_indent(line: str, width: int) -> str:
    consumed = 0
    index = 0
    while index < len(line) and consumed < width and line[index] in " \t":
        consumed += 8 if line[index] == "\t" else 1
        index += 1
    return line[index:]


def _annotation_body(lines: list[str]) -> str:
    return "\n".join(line.strip() for line in lines if line.strip())


def parse_rst(text: str, *, file: str = "<memory>") -> list[RawBlock]:
    """Return code blocks from RST ``code`` and ``code-block`` directives."""
    lines = text.splitlines(keepends=True)
    blocks: list[RawBlock] = []
    pending_annotation: list[str] | None = None
    pending_line: int | None = None

    for index, line in enumerate(lines):
        stripped = line.rstrip("\r\n")
        comment = _DOCEXEC_COMMENT.match(stripped)
        if comment is not None:
            if pending_annotation is None:
                pending_annotation = []
                pending_line = index + 1
            pending_annotation.append(comment.group("body"))
            continue

        if not stripped.strip():
            continue

        if pending_annotation is not None and _indent_width(stripped) > 0:
            pending_annotation.append(stripped)
            continue

        code = _CODE_DIRECTIVE.match(stripped)
        if code is None:
            pending_annotation = None
            pending_line = None
            continue

        directive_indent = _indent_width(code.group("indent"))
        cursor = index + 1
        saw_blank = False
        code_start = cursor
        while cursor < len(lines):
            candidate = lines[cursor].rstrip("\r\n")
            if not candidate.strip():
                saw_blank = True
                cursor += 1
                continue
            if (
                not saw_blank
                and _OPTION.match(candidate)
                and _indent_width(candidate) > directive_indent
            ):
                cursor += 1
                continue
            code_start = cursor
            break

        while cursor < len(lines):
            candidate = lines[cursor].rstrip("\r\n")
            if candidate.strip() and _indent_width(candidate) <= directive_indent:
                break
            cursor += 1

        code_lines = lines[code_start:cursor]
        nonblank = [line for line in code_lines if line.strip()]
        base_indent = min((_indent_width(line) for line in nonblank), default=0)
        normalized = [
            _strip_indent(line.rstrip("\r\n"), base_indent) if line.strip() else ""
            for line in code_lines
        ]
        code_text = "\n".join(normalized)
        if code_text:
            code_text = textwrap.dedent(code_text).rstrip("\n") + "\n"

        blocks.append(
            RawBlock(
                file=file,
                line=index + 1,
                code_start_line=code_start + 1,
                lang=(code.group("lang") or "").lower(),
                code=code_text,
                annotation=_annotation_body(pending_annotation)
                if pending_annotation is not None
                else None,
                annotation_line=pending_line,
            )
        )
        pending_annotation = None
        pending_line = None

    return blocks


def _relative_name(path: Path, root: Path | None) -> str:
    if root is None:
        return path.as_posix()
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def parse_rst_file(path: Path, *, root: Path | None = None) -> list[RawBlock]:
    """Read an RST file and return its executable code blocks."""
    return parse_rst(path.read_text(encoding="utf-8"), file=_relative_name(path, root))
