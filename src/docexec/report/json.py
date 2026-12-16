"""Machine-readable JSON report."""

from __future__ import annotations

import json

from docexec.models import BaselineEntry, Report

JSON_SCHEMA_VERSION = 2


def _entry_payload(entry: BaselineEntry) -> dict[str, object]:
    return {
        "file": entry.file,
        "lang": entry.lang,
        "fingerprint": entry.fingerprint,
        "occurrence": entry.occurrence,
        "reason": entry.reason,
    }


def render_json(report: Report) -> str:
    """Serialize a report with stable keys for CI consumers."""
    counts = report.counts()
    payload = {
        "schema_version": JSON_SCHEMA_VERSION,
        "summary": {
            "pass": counts["pass"],
            "fail": counts["fail"],
            "skip": counts["skip"],
            "error": counts["error"],
            "duration_ms": report.duration_ms,
            "baselined": counts["baselined"],
            "ignored_paths": len(report.ignored_paths),
            "stale_baseline": len(report.baseline.stale),
        },
        "baseline": {
            "path": report.baseline.path or None,
            "loaded": report.baseline.loaded,
            "entries": report.baseline.entries,
            "matched": counts["baselined"],
            "stale": [_entry_payload(entry) for entry in report.baseline.stale],
        },
        "ignored_paths": [
            {"path": ignored.path, "kind": ignored.kind, "pattern": ignored.pattern}
            for ignored in report.ignored_paths
        ],
        "blocks": [
            {
                "file": item.block.file,
                "line": item.block.line,
                "code_start_line": item.block.code_start_line,
                "lang": item.block.lang,
                "code": item.block.code,
                "directives": [
                    {"name": directive.name, "value": directive.value, "line": directive.line}
                    for directive in item.block.directives
                ],
                "status": item.result.status,
                "exit_code": item.result.exit_code,
                "duration_ms": item.result.duration_ms,
                "stdout": item.result.stdout,
                "stderr": item.result.stderr,
                "failures": item.result.failures,
                "message": item.result.message,
                "baseline": (
                    {
                        "fingerprint": item.result.baseline.fingerprint,
                        "reason": item.result.baseline.reason,
                    }
                    if item.result.baseline is not None
                    else None
                ),
            }
            for item in report.items
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
