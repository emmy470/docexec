# Failure baselines

A baseline records known assertion failures that have been explicitly accepted.
It is opt-in: without a configured or supplied baseline file, every failing
block keeps the normal exit-code behavior.

Baselines suppress only `fail` results. They never suppress execution
`error` results such as a timeout or an invalid `cwd`, configuration errors, or
document parsing errors.

## Enable a baseline

With configuration version 2, set a repository-relative baseline path:

```toml
version = 2
paths = ["README.md", "docs"]
baseline = "docexec-baseline.json"
```

The single-run options are:

- `--baseline PATH` selects a baseline file and overrides configuration.
- `--no-baseline` ignores a configured baseline for that invocation.
- Configuration version 1 remains valid, but `baseline` requires version 2.

The same configured baseline participates in `docexec check`, including CI
entry points that invoke `check`, such as the GitHub Action, GitLab template,
and pre-commit hook.

## Create or replace a baseline

Run the explicit command against the current failures and provide a reason:

```shell
docexec baseline README.md docs --reason "tracked in issue #123"
```

The command runs the documented blocks, refuses to write a baseline when any
block ends with an execution `error`, and writes entries for current assertion
`fail` blocks. `--output PATH` changes the destination. Running the command
again replaces the previous baseline file; review the diff like any other
allowlist change.

## File format

`docexec-baseline.json` uses baseline format version 1:

```json
{
  "version": 1,
  "entries": [
    {
      "file": "examples/ops-docs/README.md",
      "lang": "bash",
      "fingerprint": "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
      "occurrence": 1,
      "reason": "tracked in issue #123"
    }
  ]
}
```

Each fingerprint covers:

- repository-relative file, language, and code text;
- directive names and values;
- the failed exit code and assertion failure messages.

Line numbers are intentionally excluded, so moving a block without changing
its meaning keeps the entry valid. Changing the code, its assertions, or the
failure signature produces a new fingerprint and cannot be hidden by the old
entry.

`occurrence` distinguishes identical failing blocks in the same file. One
entry accepts only its numbered occurrence; adding another copy remains
visible as a failure.

## Stale entries and reports

An entry that matches no current `fail` result is stale. Stale entries can
occur after fixing a command, changing its code, or replacing an assertion
failure with an execution error. They are always listed in text, Markdown, and
JSON reports, and make `check` exit with code `1` unless `--fail-on never` is
used.

The report distinguishes `baselined` blocks and supplies the original failure
details plus the accepted reason. Ignored discovery paths remain separately
visible under `ignored_paths`.

## Security and review

A baseline is an allowlist for known assertion failures. It is not a
sandbox, a skip directive, or permission to ignore configuration errors.
Review baseline changes with the same care as executable documentation
changes.

See the [JSON report contract](json-report.md) and
[migration notes](migrations.md) for schema details.
