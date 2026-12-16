"""Run a deterministic synthetic performance baseline for docexec."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from docexec.baseline import apply_baseline, build_baseline_entries
from docexec.links import extract_links
from docexec.models import BlockResult, DocBlock, Report, ReportItem
from docexec.parser import parse_text
from docexec.parser.filters import discover_documents_audited
from docexec.report.json import render_json


def _measure_ms(operation: Callable[[], None], *, repeat: int) -> float:
    samples: list[float] = []
    for _ in range(repeat):
        started = time.perf_counter()
        operation()
        samples.append((time.perf_counter() - started) * 1000)
    return round(statistics.median(samples), 3)


def _document(index: int, blocks: int) -> str:
    lines = [f"# Benchmark document {index}", "", f"[next](doc-{(index + 1) % 200}.md)", ""]
    for block_index in range(blocks):
        lines.extend(
            [
                "```bash",
                f"echo block-{index}-{block_index}",
                "```",
                "",
            ]
        )
    return "\n".join(lines)


def _fail_result(block: DocBlock) -> BlockResult:
    return BlockResult(
        file=block.file,
        line=block.line,
        status="fail",
        exit_code=1,
        duration_ms=0,
        failures=["expected exit code 0, got 1"],
    )


def run_benchmark(*, documents: int = 200, blocks: int = 10, repeat: int = 3) -> dict[str, object]:
    """Measure parse, discovery, JSON rendering, baseline, and link extraction."""
    if documents < 1 or blocks < 1 or repeat < 1:
        raise ValueError("documents, blocks, and repeat must be greater than 0")

    texts = [_document(index, blocks) for index in range(documents)]

    def parse_all() -> list[list[DocBlock]]:
        return [parse_text(text, file=f"docs/doc-{index}.md") for index, text in enumerate(texts)]

    parsed_documents = parse_all()
    all_blocks = [block for blocks_ in parsed_documents for block in blocks_]
    report = Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file=block.file,
                    line=block.line,
                    status="pass",
                    exit_code=0,
                    duration_ms=0,
                ),
            )
            for block in all_blocks
        ],
        duration_ms=0,
    )

    parse_ms = _measure_ms(lambda: parse_all(), repeat=repeat)
    report_ms = _measure_ms(lambda: render_json(report), repeat=repeat)

    def baseline_round_trip() -> None:
        results = [_fail_result(block) for block in all_blocks]
        entries = build_baseline_entries(all_blocks, results, reason="benchmark")
        apply_baseline(all_blocks, results, entries)

    baseline_ms = _measure_ms(baseline_round_trip, repeat=repeat)

    with tempfile.TemporaryDirectory(prefix="docexec-benchmark-") as raw_root:
        root = Path(raw_root)
        docs = root / "docs"
        generated = docs / "generated"
        generated.mkdir(parents=True)
        for index, text in enumerate(texts):
            (docs / f"doc-{index}.md").write_text(text, encoding="utf-8")
        (generated / "ignored.md").write_text("# Ignored\n", encoding="utf-8")
        document_paths = [docs / f"doc-{index}.md" for index in range(documents)]

        discover_ms = _measure_ms(
            lambda: discover_documents_audited(
                ["docs"],
                root=root,
                ignore=("docs/generated/**",),
            ),
            repeat=repeat,
        )

        def extract_all() -> None:
            for document in document_paths:
                extract_links(document, root=root)

        link_ms = _measure_ms(extract_all, repeat=repeat)

    return {
        "schema_version": 1,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "documents": documents,
        "blocks": len(all_blocks),
        "repeat": repeat,
        "metrics_ms": {
            "parse": parse_ms,
            "discover": discover_ms,
            "render_json": report_ms,
            "baseline_round_trip": baseline_ms,
            "extract_links": link_ms,
        },
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--documents", type=int, default=200)
    parser.add_argument("--blocks", type=int, default=10)
    parser.add_argument("--repeat", type=int, default=3)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    payload = run_benchmark(
        documents=args.documents,
        blocks=args.blocks,
        repeat=args.repeat,
    )
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
