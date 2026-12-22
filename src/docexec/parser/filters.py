"""Discover Markdown documents from files, directories, and glob patterns."""

from __future__ import annotations

import glob
import os
from collections.abc import Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from docexec.models import IgnoredPath

SUFFIXES = {".md", ".mdx", ".rst"}
IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".tox",
    ".nox",
    ".venv",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "build",
    "dist",
    "node_modules",
    "venv",
}


@dataclass(slots=True)
class Discovery:
    """Resolved documents plus configured ignore decisions."""

    documents: list[Path]
    ignored: list[IgnoredPath] = field(default_factory=list)


def _matching_pattern(path: Path, *, root: Path, patterns: Sequence[str]) -> str | None:
    try:
        relative = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    for pattern in patterns:
        normalized = pattern.replace("\\", "/").rstrip("/")
        if fnmatchcase(relative, normalized):
            return pattern
        if normalized.endswith("/**") and relative == normalized[:-3]:
            return pattern
        if relative == normalized or relative.startswith(f"{normalized}/"):
            return pattern
    return None


def _relative_name(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def _record_ignored(
    ignored: list[IgnoredPath],
    seen: set[tuple[str, str, str]],
    path: Path,
    *,
    root: Path,
    kind: str,
    pattern: str,
) -> None:
    relative = _relative_name(path, root)
    key = (relative, kind, pattern)
    if key in seen:
        return
    seen.add(key)
    ignored.append(
        IgnoredPath(
            path=relative,
            kind="directory" if kind == "directory" else "file",
            pattern=pattern,
        )
    )


def _walk(
    directory: Path,
    *,
    root: Path,
    ignore: Sequence[str],
    ignored: list[IgnoredPath],
    ignored_seen: set[tuple[str, str, str]],
) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(directory):
        current = Path(dirpath)
        kept_directories: list[str] = []
        for name in sorted(dirnames):
            if name in IGNORED_DIRS or name.startswith("."):
                continue
            candidate = current / name
            pattern = _matching_pattern(candidate, root=root, patterns=ignore)
            if pattern is not None:
                _record_ignored(
                    ignored,
                    ignored_seen,
                    candidate,
                    root=root,
                    kind="directory",
                    pattern=pattern,
                )
                continue
            kept_directories.append(name)
        dirnames[:] = kept_directories
        for filename in sorted(filenames):
            path = Path(dirpath) / filename
            if path.suffix.lower() not in SUFFIXES:
                continue
            pattern = _matching_pattern(path, root=root, patterns=ignore)
            if pattern is not None:
                _record_ignored(
                    ignored,
                    ignored_seen,
                    path,
                    root=root,
                    kind="file",
                    pattern=pattern,
                )
                continue
            found.append(path)
    return found


def discover_documents_audited(
    paths: Sequence[str], *, root: Path, ignore: Sequence[str] = ()
) -> Discovery:
    """Resolve paths to supported documents, preserving order and deduplicating."""
    selected: list[Path] = []
    ignored: list[IgnoredPath] = []
    ignored_seen: set[tuple[str, str, str]] = set()
    for raw in paths:
        if any(char in raw for char in "*?["):
            pattern = raw if Path(raw).is_absolute() else str(root / raw)
            matches = [Path(match) for match in glob.glob(pattern, recursive=True)]
            if not matches:
                raise ValueError(f"glob pattern matched no files: {raw}")
        else:
            candidate = Path(raw)
            if not candidate.is_absolute():
                candidate = root / candidate
            candidate = candidate.resolve()
            if not candidate.exists():
                raise ValueError(f"path does not exist: {raw}")
            matches = [candidate]

        for match in matches:
            if match.is_dir():
                matched_ignore = _matching_pattern(match, root=root, patterns=ignore)
                if matched_ignore is not None:
                    _record_ignored(
                        ignored,
                        ignored_seen,
                        match,
                        root=root,
                        kind="directory",
                        pattern=matched_ignore,
                    )
                    continue
                selected.extend(
                    _walk(
                        match,
                        root=root,
                        ignore=ignore,
                        ignored=ignored,
                        ignored_seen=ignored_seen,
                    )
                )
            elif match.is_file():
                if match.suffix.lower() not in SUFFIXES:
                    raise ValueError(f"unsupported file type: {match.as_posix()}")
                matched_ignore = _matching_pattern(match, root=root, patterns=ignore)
                if matched_ignore is not None:
                    _record_ignored(
                        ignored,
                        ignored_seen,
                        match,
                        root=root,
                        kind="file",
                        pattern=matched_ignore,
                    )
                    continue
                selected.append(match)

    seen: set[Path] = set()
    documents: list[Path] = []
    for path in selected:
        resolved = path.resolve()
        if resolved not in seen:
            seen.add(resolved)
            documents.append(resolved)
    return Discovery(
        documents=documents,
        ignored=sorted(ignored, key=lambda item: (item.path, item.kind, item.pattern)),
    )


def discover_documents(
    paths: Sequence[str], *, root: Path, ignore: Sequence[str] = ()
) -> list[Path]:
    """Resolve paths to supported documents, preserving order and deduplicating."""
    return discover_documents_audited(paths, root=root, ignore=ignore).documents
