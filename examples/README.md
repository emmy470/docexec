# Examples

Three synthetic projects used to demonstrate docexec:

- `cli-tool/` — a small CLI with passing commands.
- `python-lib/` — a library with a passing test suite and one-liner.
- `ops-docs/` — deployment docs with one stale flag, one missing tool, and one skipped command.

From the repository root:

```shell
# docexec: skip
# docexec: skip-reason "documentation example"
docexec check examples/cli-tool/README.md examples/python-lib/README.md
```

```shell
# docexec: skip
# docexec: skip-reason "documentation example"
docexec check examples/ops-docs/README.md
```

The second command is expected to exit with code `1`.
