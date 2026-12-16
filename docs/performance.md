# Performance baseline

The repository includes a deterministic synthetic benchmark for the core
paths that scale with documentation size: parsing, discovery, JSON reporting,
baseline application, and link extraction.

## Run

From a source checkout with development dependencies installed:

```text
python scripts/benchmark.py
```

The script defaults to 200 documents, 10 blocks per document (2,000 blocks),
and three repetitions, reporting the median in milliseconds. Smaller local
smoke runs can use `--documents 20 --blocks 5 --repeat 1`.

## Reference observation

Observed on 2026-12-16 with Python 3.11.16 on
`Windows-10-10.0.26100-SP0`, 2,000 blocks, median of 3 runs:

| Operation | Time |
| --- | --- |
| Parse documents | 40.8 ms |
| Discover 200 documents plus one ignored directory | 132.4 ms |
| Render JSON report | 20.5 ms |
| Build and apply baseline for 2,000 failed blocks | 25.3 ms |
| Extract links from 200 documents | 158.7 ms |

The numbers are a reference for detecting large regressions, not a portable
SLA or a CI timing gate. Filesystem caching, operating system, Python version,
and storage latency affect discovery and link extraction more than parsing and
report rendering. Use the same machine and command when comparing changes.

The benchmark does not execute document commands, so it measures the parser
and reporting kernel rather than subprocess runtime. CI correctness remains
covered by the functional test suite and platform workflows.
