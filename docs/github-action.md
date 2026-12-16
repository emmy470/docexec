# GitHub Action

`docexec` ships a composite action for `ubuntu-latest` runners. It installs the
package from the action checkout, runs `docexec check`, writes the Markdown
report to the job summary, and optionally posts or updates a PR comment.

## Usage

```yaml
name: docexec
on: pull_request

permissions:
  contents: read
  pull-requests: write

jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: emmy470/docexec@v0.2.0
        with:
          paths: README.md,docs
          comment: true
          fail_on: fail
```

The workflow needs `pull-requests: write` when `comment` is enabled. On
non-pull-request events the comment step is skipped and the report is still
available in the job summary.

## Inputs

| Input | Default | Description |
| --- | --- | --- |
| `paths` | empty | Comma-separated files, directories, or glob patterns. Leave empty to use `docexec.toml` paths, or `README.md` when no config exists |
| `config` | empty | Optional `docexec.toml` path inside the repository root |
| `comment` | `true` | Post or update a PR comment |
| `fail_on` | `fail` | `fail` returns 1 when a block fails; `never` always returns 0 |
| `python_version` | `3.11` | Python version used to run docexec |

## Outputs

| Output | Description |
| --- | --- |
| `exit_code` | `0` pass, `1` failure, `2` config or parse error |

## Local check

The action runs the same command as:

```shell
# docexec: skip
# docexec: skip-reason "documentation example"
docexec check README.md docs --format markdown
```
