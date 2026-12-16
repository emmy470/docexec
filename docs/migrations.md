# Migration notes

## From 0.3.x to 0.4.0

The configuration, annotation, CLI, exit-code, and JSON report contracts are
unchanged. Version 0.4 adds CI entry points and changes how the GitHub Action
publishes a pull-request report.

### GitHub Action inputs remain compatible

The `paths`, `config`, `comment`, `fail_on`, and `python_version` inputs keep
their names and defaults. `exit_code` remains available, and the Action adds a
`report_path` output. The implementation no longer requires Bash or `gh`.

### Comment failures no longer replace the check result

The Action creates or updates its report through the GitHub REST API. Existing
report comments with the Action marker are updated instead of duplicated. A
missing token, read-only fork token, or API failure now produces a warning;
the documentation check still determines the step result.

### New CI entry points use the same check contract

The GitLab template, pre-commit hook, and OCI image call `docexec check` and
use the same exit codes and report schema. The GitLab template pins the `v0.4.0`
image and the hook pins the release through pre-commit's `rev`. The image is a
Linux delivery environment, not a sandbox or a replacement for the runner's
security controls.

## From 0.2.x to 0.3.0

The configuration, annotation, CLI, exit-code, and JSON report contracts are
unchanged. Version 0.3 adds standalone archives and keeps PyPI as the primary
distribution channel.

### Standalone `python` fences use an external interpreter

The standalone program bundles the Python runtime needed to run docexec itself,
but it does not treat that embedded runtime as a user-facing Python
interpreter. A `python` fence is executed with `python3` or `python` from the
target system's `PATH`. A missing interpreter produces a skip with a reason.
Install Python or select one explicitly with `--python` when a document needs
Python examples.

### Standalone archives are unsigned

Windows Authenticode, Apple Developer ID, and notarization are not applied to
the v0.3 archives. Verify `SHA256SUMS` and `manifest.json`, and do not assume
that the operating system trusts the executable. The execution boundary is
unchanged: documented commands are not sandboxed.

## From 0.1.x to 0.2.0

The annotation syntax and the `check`, `list`, and `init` command names remain
compatible. The following behavior changes matter when upgrading.

### `python` blocks now run their code directly

Before 0.2, a `python` fence was treated as a Bash command block. A block such
as this only worked because Bash happened to execute `python -c ...`:

```python
print("hello")
```

In 0.2, the block is executed by the selected Python interpreter. This is the
intended behavior for Python examples. If a block contains a shell command that
invokes Python, tag it explicitly as `bash` or `shell`:

```bash
python -m unittest discover -s tests -q
```

### `.rst` is now discovered

Directory checks now include `.rst` files. RST discovery only considers
`code` and `code-block` directives. Existing Markdown and MDX behavior is
unchanged.

### Configuration is optional but versioned

If `docexec.toml` exists, it must contain `version = 1`. Without the file,
docexec keeps the previous `README.md` default. Use `--config` to select a
different file inside the repository root.

### JSON reports have a schema marker and an extra position field

Existing JSON fields are preserved. New consumers can use
`schema_version: 1` and `blocks[].code_start_line`; do not infer the code
position from the fence line alone. See [JSON report](json-report.md).

### Cross-platform checks

Version 0.2 runs tests on Python 3.11 and 3.12 on Linux, Windows, and macOS.
The documentation still describes platform-specific interpreter availability
rather than promising that Bash exists everywhere.
