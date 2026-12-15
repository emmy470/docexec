"""Data models shared by the parser, runner, and reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Status = Literal["pass", "fail", "skip", "error"]


@dataclass(slots=True)
class Directive:
    """A single parsed docexec directive."""

    name: str
    value: str
    line: int


@dataclass(slots=True)
class DocBlock:
    """An executable code block extracted from a document."""

    file: str
    line: int
    lang: str
    code: str
    code_start_line: int
    directives: list[Directive] = field(default_factory=list)

    @property
    def default(self) -> bool:
        """True when the block carries no explicit annotations."""
        return not self.directives

    def get_all(self, name: str) -> list[Directive]:
        return [directive for directive in self.directives if directive.name == name]

    def first(self, name: str) -> Directive | None:
        for directive in self.directives:
            if directive.name == name:
                return directive
        return None


@dataclass(slots=True)
class BlockResult:
    """The outcome of one documented command block."""

    file: str
    line: int
    status: Status
    exit_code: int | None
    duration_ms: int
    stdout: str = ""
    stderr: str = ""
    failures: list[str] = field(default_factory=list)
    message: str = ""
