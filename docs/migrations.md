# Migration notes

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
