"""Machine-readable JSON report."""

from __future__ import annotations

import json

from docexec.models import Report


def render_json(report: Report) -> str:
    """Serialize a report with stable keys for CI consumers."""
    payload = {
        "summary": {**report.counts(), "duration_ms": report.duration_ms},
        "blocks": [
            {
                "file": item.block.file,
                "line": item.block.line,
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
            }
            for item in report.items
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
