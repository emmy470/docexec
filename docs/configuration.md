# Configuration contract

`docexec` reads an optional `docexec.toml` from the repository root. The file
is versioned so a future format change cannot silently change the meaning of a
configuration.

The contract is deliberately small: default document paths, ignore rules, and
execution defaults. Per-block directives still take precedence over defaults.

## Example

```toml
version = 1
paths = ["README.md", "docs"]
ignore = ["docs/generated/**", "vendor/**"]

[defaults]
timeout = 60
python = "python3"
```

## Fields

| Field | Type | Default | Meaning |
| --- | --- | --- | --- |
| `version` | integer | required when the file exists | Contract version. The only supported value is `1` |
| `paths` | array of relative paths or globs | `["README.md"]` | Default paths used when the CLI receives no positional paths |
| `ignore` | array of relative glob patterns | `[]` | Paths excluded from directory and explicit-file discovery |
| `defaults.timeout` | positive integer | `60` | Timeout for blocks without a `timeout` directive |
| `defaults.python` | string | current interpreter | Python executable or command for `python` blocks |

`--config PATH` selects a different file. It must resolve inside the repository
root. `--python EXECUTABLE` overrides `defaults.python` for a `check`
invocation.

## Paths and ignore rules

- Paths and ignore patterns are relative to the repository root.
- Absolute paths, `..` segments, and empty entries are rejected.
- `paths` are resolved in order and duplicate files are removed.
- Directories are traversed for `.md`, `.mdx`, and `.rst` files.
- `ignore` applies to both directory traversal and files passed explicitly.
- Patterns use shell-style matching (`*`, `?`, `[]`, and `**`) against
  repository-relative POSIX paths. A pattern such as `vendor/**` excludes
  files below `vendor/`; `vendor` excludes the directory itself.
- The standard VCS, virtual-environment, cache, build, `dist`, and
  `node_modules` directories remain excluded by the built-in discovery rules.

Ignoring a file is silent. If a path is expected to be checked, assert its
content or add a separate check rather than relying on a missing report.

## Python interpreter selection

`python` fences are passed to the interpreter selected by `--python`, then
`defaults.python`, then the interpreter running `docexec`. If the selected
interpreter cannot be found, the block is skipped with a visible reason.

The interpreter receives the same reduced environment and working-directory
constraints as other blocks. It is not a Python virtual-environment manager and
does not install packages.

## Validation and exit code

Configuration errors are CLI errors and exit with code `2`. They do not execute
any blocks. Unknown keys, a wrong `version`, malformed arrays, an empty `paths`
array, an invalid timeout, and path traversal are rejected rather than ignored.
