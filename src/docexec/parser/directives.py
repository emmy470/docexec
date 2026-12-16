"""Parse docexec annotations from HTML comments and leading code comments."""

from __future__ import annotations

import re

from docexec.models import Directive, DocBlock
from docexec.parser.markdown import RawBlock

_INLINE = re.compile(r"^\s*#\s*docexec:\s*(?P<body>.*)$")
_NO_VALUE = {"skip", "allow-network"}
_SCALAR = {"assert-exit", "timeout", "cwd", "skip-reason", "require-env"}
_REPEATABLE = {
    "stdout-contains",
    "stdout-regex",
    "stdout-not-contains",
    "stderr-contains",
    "check-exists",
}
_KNOWN = _NO_VALUE | _SCALAR | _REPEATABLE


class DirectiveError(ValueError):
    """A malformed annotation, reported with file and line."""

    def __init__(self, file: str, line: int, message: str) -> None:
        self.file = file
        self.line = line
        super().__init__(f"{file}:{line}: {message}")


def _split_items(body: str, file: str, line: int) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quote: str | None = None
    for char in body:
        if quote is not None:
            current.append(char)
            if char == quote:
                quote = None
        elif char in {'"', "'"}:
            quote = char
            current.append(char)
        elif char == ";":
            item = "".join(current).strip()
            if item:
                parts.append(item)
            current = []
        else:
            current.append(char)
    if quote is not None:
        raise DirectiveError(file, line, "unterminated quoted value")
    item = "".join(current).strip()
    if item:
        parts.append(item)
    return parts


def _unquote(value: str, file: str, line: int) -> str:
    if value[0] in {'"', "'"}:
        if len(value) < 2 or value[-1] != value[0]:
            raise DirectiveError(file, line, "unterminated quoted value")
        return value[1:-1]
    return value


def _validate(name: str, value: str, file: str, line: int) -> str:
    if name == "assert-exit":
        try:
            code = int(value)
        except ValueError as exc:
            raise DirectiveError(file, line, "assert-exit expects an integer") from exc
        if not 0 <= code <= 255:
            raise DirectiveError(file, line, "assert-exit must be between 0 and 255")
        return str(code)
    if name == "timeout":
        try:
            seconds = int(value)
        except ValueError as exc:
            raise DirectiveError(file, line, "timeout expects an integer") from exc
        if seconds <= 0:
            raise DirectiveError(file, line, "timeout must be greater than 0")
        return str(seconds)
    if name == "require-env":
        variables = [part.strip() for part in value.split(",")]
        if not variables or any(not part for part in variables):
            raise DirectiveError(file, line, "require-env expects comma-separated names")
        return ",".join(variables)
    if name == "stdout-regex":
        try:
            re.compile(value)
        except re.error as exc:
            raise DirectiveError(file, line, f"invalid stdout-regex: {exc}") from exc
        return value
    if not value:
        raise DirectiveError(file, line, f"{name} requires a non-empty value")
    return value


def _parse_item(item: str, file: str, line: int) -> Directive:
    parts = item.split(maxsplit=1)
    name = parts[0].lower()
    raw_value = parts[1].strip() if len(parts) > 1 else ""
    if name not in _KNOWN:
        raise DirectiveError(file, line, f"unknown directive '{name}'")
    if name in _NO_VALUE:
        if raw_value:
            raise DirectiveError(file, line, f"{name} takes no value")
        return Directive(name=name, value="", line=line)
    if not raw_value:
        raise DirectiveError(file, line, f"{name} requires a value")
    value = _unquote(raw_value, file, line)
    return Directive(name=name, value=_validate(name, value, file, line), line=line)


def _parse_body(body: str, file: str, line: int) -> list[Directive]:
    return [_parse_item(item, file, line) for item in _split_items(body, file, line)]


def _extract_inline(raw: RawBlock) -> tuple[list[Directive], str, int]:
    lines = raw.code.splitlines(keepends=True)
    directives: list[Directive] = []
    consumed = 0
    for index, line in enumerate(lines):
        match = _INLINE.match(line.rstrip("\r\n"))
        if match is None:
            break
        directives.extend(_parse_body(match.group("body"), raw.file, raw.code_start_line + index))
        consumed += 1
    return directives, "".join(lines[consumed:]), raw.code_start_line + consumed


def _reject_duplicate_scalars(directives: list[Directive], file: str) -> None:
    seen: dict[str, int] = {}
    for directive in directives:
        if directive.name not in _SCALAR:
            continue
        first = seen.get(directive.name)
        if first is not None:
            raise DirectiveError(
                file,
                directive.line,
                f"duplicate directive '{directive.name}' (first defined at line {first})",
            )
        seen[directive.name] = directive.line


def build_block(raw: RawBlock) -> DocBlock:
    """Attach parsed directives to a raw fenced block."""
    directives: list[Directive] = []
    if raw.annotation is not None:
        for offset, line in enumerate(raw.annotation.splitlines()):
            if line.strip():
                directives.extend(
                    _parse_body(
                        line.strip(),
                        raw.file,
                        (raw.annotation_line or raw.line - 1) + offset,
                    )
                )

    inline, code, code_start_line = _extract_inline(raw)
    directives.extend(inline)
    _reject_duplicate_scalars(directives, raw.file)

    return DocBlock(
        file=raw.file,
        line=raw.line,
        lang=raw.lang,
        code=code,
        code_start_line=code_start_line,
        directives=directives,
    )
