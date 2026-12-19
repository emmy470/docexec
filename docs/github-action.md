# GitHub Action

`docexec` ships a Python-backed composite action. It installs the package from
the action checkout, runs `docexec check`, writes a Markdown report to the job
summary, optionally updates a pull-request comment through the GitHub REST API,
and finally returns the check exit code. The Action does not depend on Bash or
the `gh` CLI.

The self-test runs the Action on GitHub-hosted Linux, Windows, and macOS
runners. The checked documents still need an interpreter for their fenced
language; the Action does not add Bash, PowerShell, or project tools to the
runner.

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
      - id: docexec
        uses: emmy470/docexec@v1.0.0
        with:
          paths: README.md,docs
          comment: true
          fail_on: fail
```

The workflow needs `pull-requests: write` only when `comment` is enabled.
Remove that permission and set `comment: false` if the job summary is enough.

## Inputs

| Input | Default | Description |
| --- | --- | --- |
| `paths` | empty | Comma-separated files, directories, or glob patterns. Leave empty to use `docexec.toml` paths, or `README.md` when no config exists |
| `config` | empty | Optional `docexec.toml` path inside the repository root |
| `comment` | `true` | Create or update one PR report comment |
| `fail_on` | `fail` | `fail` returns 1 for a failure, error, or stale baseline; `never` returns 0 for those results |
| `python_version` | `3.11` | Python version used to run docexec |

## Outputs

| Output | Description |
| --- | --- |
| `exit_code` | `0` pass/baselined/skip, `1` failure/error/stale baseline, `2` config or parse error |
| `report_path` | Absolute path to the Markdown report in `RUNNER_TEMP` |

The report can be kept as a workflow artifact even when the check fails:

```yaml
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: docexec-report
          path: ${{ steps.docexec.outputs.report_path }}
```

## Pull-request comments

On a `pull_request` event with `comment: true`, the Action looks for its marker
in comments authored by `github-actions[bot]` and updates that comment. If no
matching comment exists, it creates one. This avoids a new report comment on
every push.

Comment failures, including read-only tokens used by fork pull requests, print
a warning but do not replace the documentation-check exit code. The runner
still writes the job summary and report file. Never switch to
`pull_request_target` just to obtain comment permission for untrusted code.

The core command runner excludes `GITHUB_TOKEN`, `GITHUB_ENV`, `GITHUB_OUTPUT`,
`GITHUB_PATH`, and `GITHUB_STEP_SUMMARY` by default. The Action additionally
removes those variables before starting the check subprocess, so the comment
token is never part of the documentation-check environment and `require-env`
cannot re-enable it inside the Action. The token is used only for the API
request in the Action process. If a trusted direct-CLI example needs one of
these variables, run `docexec check` in a separate step with `require-env`. A
report comment is visible to repository and pull-request readers, so keep
secrets out of commands and captured output; log masking is not a redaction
guarantee.

## Local check

The Action runs the same command as:

```shell
# docexec: skip
# docexec: skip-reason "documentation example"
docexec check README.md docs --format markdown
```

The Action is a command runner integration, not a security sandbox. See
[Security boundary](security.md).
