"""Load, create, and apply explicit failure baselines."""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections import Counter
from collections.abc import Sequence
from contextlib import suppress
from pathlib import Path, PureWindowsPath
from typing import Any

from docexec.models import BaselineEntry, BaselineMatch, BlockResult, DocBlock

BASELINE_VERSION = 1
DEFAULT_BASELINE_NAME = "docexec-baseline.json"
_FINGERPRINT_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


class BaselineError(ValueError):
    """A baseline file or operation does not match the public contract."""


def _normalize_file(value: str) -> str:
    normalized = value.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized


def _entry_file(value: object, *, context: str) -> str:
    if not isinstance(value, str) or not value:
        raise BaselineError(f"{context}.file must be a non-empty relative path")
    normalized = _normalize_file(value)
    if not normalized or normalized == ".":
        raise BaselineError(f"{context}.file must be a non-empty relative path")
    if (
        normalized.startswith("/")
        or PureWindowsPath(normalized).drive
        or ".." in normalized.split("/")
    ):
        raise BaselineError(f"{context}.file must stay inside the repository root")
    return normalized


def _unknown_keys(value: dict[str, Any], allowed: set[str], *, context: str) -> None:
    unknown = sorted(set(value) - allowed)
    if unknown:
        raise BaselineError(f"unknown {context} key(s): {', '.join(unknown)}")


def _validate_entry(entry: BaselineEntry, *, context: str) -> BaselineEntry:
    file = _entry_file(entry.file, context=context)
    if not isinstance(entry.lang, str):
        raise BaselineError(f"{context}.lang must be a string")
    if not isinstance(entry.fingerprint, str) or not _FINGERPRINT_RE.fullmatch(entry.fingerprint):
        raise BaselineError(f"{context}.fingerprint must be sha256:<64 lowercase hex>")
    if (
        isinstance(entry.occurrence, bool)
        or not isinstance(entry.occurrence, int)
        or entry.occurrence <= 0
    ):
        raise BaselineError(f"{context}.occurrence must be an integer greater than 0")
    if not isinstance(entry.reason, str) or not entry.reason.strip():
        raise BaselineError(f"{context}.reason must be a non-empty string")
    return BaselineEntry(
        file=file,
        lang=entry.lang,
        fingerprint=entry.fingerprint,
        occurrence=entry.occurrence,
        reason=entry.reason.strip(),
    )


def resolve_baseline_path(raw_path: str, root: Path) -> Path:
    """Resolve a baseline path and require it to stay inside the repository."""
    resolved_root = root.resolve()
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = resolved_root / candidate
    candidate = candidate.resolve()
    if not candidate.is_relative_to(resolved_root):
        raise BaselineError("baseline path must stay inside the repository root")
    return candidate


def failure_fingerprint(block: DocBlock, result: BlockResult) -> str:
    """Return a stable fingerprint for the block and its assertion failure."""
    if result.status != "fail":
        raise BaselineError("only fail results can be fingerprinted for a baseline")
    payload = {
        "file": _normalize_file(block.file),
        "lang": block.lang,
        "code": block.code.replace("\r\n", "\n").replace("\r", "\n"),
        "directives": [
            {"name": directive.name, "value": directive.value} for directive in block.directives
        ],
        "exit_code": result.exit_code,
        "failures": list(result.failures),
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"sha256:{digest}"


def load_baseline(raw_path: str, root: Path) -> tuple[Path, list[BaselineEntry]]:
    """Load and validate a versioned baseline file."""
    path = resolve_baseline_path(raw_path, root)
    if not path.exists():
        raise BaselineError(f"baseline does not exist: {raw_path}")
    if not path.is_file():
        raise BaselineError(f"baseline is not a file: {raw_path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise BaselineError(f"cannot read baseline {raw_path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise BaselineError("baseline must be a JSON object")
    _unknown_keys(payload, {"version", "entries"}, context="baseline")

    version = payload.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version != BASELINE_VERSION:
        raise BaselineError(f"baseline version must be {BASELINE_VERSION}")

    raw_entries = payload.get("entries")
    if not isinstance(raw_entries, list):
        raise BaselineError("baseline entries must be an array")

    entries: list[BaselineEntry] = []
    seen: set[tuple[str, str, int]] = set()
    for index, raw_entry in enumerate(raw_entries):
        context = f"baseline entries[{index}]"
        if not isinstance(raw_entry, dict):
            raise BaselineError(f"{context} must be an object")
        _unknown_keys(
            raw_entry,
            {"file", "lang", "fingerprint", "occurrence", "reason"},
            context=context,
        )
        file = _entry_file(raw_entry.get("file"), context=context)
        lang = raw_entry.get("lang")
        if not isinstance(lang, str):
            raise BaselineError(f"{context}.lang must be a string")
        fingerprint = raw_entry.get("fingerprint")
        if not isinstance(fingerprint, str) or not _FINGERPRINT_RE.fullmatch(fingerprint):
            raise BaselineError(f"{context}.fingerprint must be sha256:<64 lowercase hex>")
        occurrence = raw_entry.get("occurrence")
        if isinstance(occurrence, bool) or not isinstance(occurrence, int) or occurrence <= 0:
            raise BaselineError(f"{context}.occurrence must be an integer greater than 0")
        reason = raw_entry.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise BaselineError(f"{context}.reason must be a non-empty string")

        key = (file, fingerprint, occurrence)
        if key in seen:
            raise BaselineError(f"{context} duplicates an existing baseline entry")
        seen.add(key)
        entries.append(
            BaselineEntry(
                file=file,
                lang=lang,
                fingerprint=fingerprint,
                occurrence=occurrence,
                reason=reason.strip(),
            )
        )
    return path, entries


def write_baseline(
    raw_path: str,
    entries: Sequence[BaselineEntry],
    *,
    root: Path,
) -> Path:
    """Write a deterministic baseline file inside the repository."""
    path = resolve_baseline_path(raw_path, root)
    normalized_entries = [
        _validate_entry(entry, context=f"entries[{index}]") for index, entry in enumerate(entries)
    ]
    seen: set[tuple[str, str, int]] = set()
    for entry in normalized_entries:
        key = (entry.file, entry.fingerprint, entry.occurrence)
        if key in seen:
            raise BaselineError("entries contain a duplicate file/fingerprint/occurrence")
        seen.add(key)
    payload = {
        "version": BASELINE_VERSION,
        "entries": [
            {
                "file": entry.file,
                "lang": entry.lang,
                "fingerprint": entry.fingerprint,
                "occurrence": entry.occurrence,
                "reason": entry.reason,
            }
            for entry in sorted(
                normalized_entries,
                key=lambda item: (item.file, item.fingerprint, item.occurrence),
            )
        ],
    }
    payload_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(
            payload_text,
            encoding="utf-8",
            newline="\n",
        )
        os.replace(temporary, path)
    except OSError as exc:
        with suppress(OSError):
            temporary.unlink()
        raise BaselineError(f"cannot write baseline {raw_path}: {exc}") from exc
    return path


def build_baseline_entries(
    blocks: Sequence[DocBlock],
    results: Sequence[BlockResult],
    *,
    reason: str,
) -> list[BaselineEntry]:
    """Capture every current assertion failure that has not been baselined yet."""
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise BaselineError("baseline reason must not be blank")
    if len(blocks) != len(results):
        raise BaselineError("blocks and results must have the same length")

    occurrences: Counter[tuple[str, str]] = Counter()
    entries: list[BaselineEntry] = []
    for block, result in zip(blocks, results, strict=True):
        if result.status != "fail":
            continue
        file = _entry_file(block.file, context=f"{block.file}:{block.line}")
        fingerprint = failure_fingerprint(block, result)
        key = (file, fingerprint)
        occurrences[key] += 1
        entries.append(
            BaselineEntry(
                file=file,
                lang=block.lang,
                fingerprint=fingerprint,
                occurrence=occurrences[key],
                reason=cleaned_reason,
            )
        )
    return entries


def apply_baseline(
    blocks: Sequence[DocBlock],
    results: Sequence[BlockResult],
    entries: Sequence[BaselineEntry],
) -> list[BaselineEntry]:
    """Accept matching fail results and return baseline entries that went unused."""
    if len(blocks) != len(results):
        raise BaselineError("blocks and results must have the same length")

    indexed = {(entry.file, entry.fingerprint, entry.occurrence): entry for entry in entries}
    occurrences: Counter[tuple[str, str]] = Counter()
    used: set[tuple[str, str, int]] = set()
    for block, result in zip(blocks, results, strict=True):
        if result.status != "fail":
            continue
        file = _normalize_file(block.file)
        fingerprint = failure_fingerprint(block, result)
        key = (file, fingerprint)
        occurrences[key] += 1
        lookup = (file, fingerprint, occurrences[key])
        entry = indexed.get(lookup)
        if entry is None:
            continue
        result.status = "baselined"
        result.baseline = BaselineMatch(fingerprint=entry.fingerprint, reason=entry.reason)
        used.add(lookup)

    return [
        entry for entry in entries if (entry.file, entry.fingerprint, entry.occurrence) not in used
    ]
