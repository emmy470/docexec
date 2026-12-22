# Configuration contract

`docexec` reads an optional `docexec.toml` from the repository root. The file
is versioned so a future format change cannot silently change the meaning of a
configuration.

The contract is deliberately small: default document paths, ignore rules,
optional baseline selection, and execution defaults. Per-block directives
still take precedence over defaults.

## Example

```toml
version = 2
paths = ["README.md", "docs"]
ignore = ["docs/generated/**", "vendor/**"]

[defaults]
timeout = 60
python = "python3"
```

Configuration version 1 remains accepted for existing repositories. The
new optional `baseline` field requires version 2:

```toml
version = 2
baseline = "docexec-baseline.json"
```

See [Failure baselines](baseline.md) for creating and reviewing that file.

## Fields

| Field | Type | Default | Meaning |
| --- | --- | --- | --- |
| `version` | integer | required when the file exists | Contract version: `1` or `2`. Version 2 adds `baseline` |
| `paths` | array of relative paths or globs | `["README.md"]` | Default paths used when the CLI receives no positional paths |
| `ignore` | array of relative glob patterns | `[]` | Paths excluded from directory and explicit-file discovery |
| `baseline` | relative file path | disabled | Version 2 only. Baseline paired with `check`; cannot contain glob characters |
| `defaults.timeout` | positive integer | `60` | Timeout for blocks without a `timeout` directive |
| `defaults.python` | string | current interpreter | Python executable or command for `python` blocks |

`--config PATH` selects a different file. It must resolve inside the repository
root. `--python EXECUTABLE` overrides `defaults.python` for a `check`
invocation.

## Paths and ignore rules

- Paths and ignore patterns are relative to the repository root.
- Absolute paths, `..` segments, and empty entries are rejected.
- `paths` are resolved in order and duplicate files are removed.
- A glob in `paths` that matches no files is rejected as a path error and
  exits with code `2` instead of silently passing with zero blocks.
- Directories are traversed for `.md`, `.mdx`, and `.rst` files.
- `ignore` applies to both directory traversal and files passed explicitly.
- Patterns use shell-style matching (`*`, `?`, `[]`, and `**`) against
  repository-relative POSIX paths. A pattern such as `vendor/**` excludes
  files below `vendor/`; `vendor` excludes the directory itself.
- The standard VCS, virtual-environment, cache, build, `dist`, and
  `node_modules` directories remain excluded by the built-in discovery rules.

Ignored matches are not silent. Every path excluded by a configured `ignore`
pattern is listed under `ignored_paths` in JSON, text, and Markdown reports
(with the matched pattern and whether it was a file or directory), and counted
in `summary.ignored_paths`. Built-in directory exclusions remain standard
discovery behavior and are not listed individually. Ignored documents are not
executed; do not use `ignore` to hide a known failing document without
reviewing the visible ignore entry.

## Python interpreter selection

`python` fences are passed to the interpreter selected by `--python`, then
`defaults.python`, then the interpreter running `docexec`. If the selected
interpreter cannot be found, the block is skipped with a visible reason.

The interpreter receives the same reduced environment and working-directory
constraints as other blocks. It is not a Python virtual-environment manager and
does not install packages.

## Validation and exit code

Configuration errors are CLI errors and exit with code `2`. They do not execute
any blocks. Unknown keys, an unsupported `version`, `baseline` in version 1,
malformed arrays, an empty `paths` array, an invalid timeout, and path
traversal are rejected rather than ignored. Configuration tables remain closed
to catch typos; adding a configuration key requires a new `version` value. See
[Compatibility policy](compatibility.md) for the 1.x guarantees.
