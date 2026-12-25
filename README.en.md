<p align="right">
  <a href="https://github.com/emmy470/docexec/blob/main/README.md">简体中文</a> |
  <a href="https://github.com/emmy470/docexec/blob/main/README.en.md">English</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/emmy470/docexec/main/assets/logo.svg" width="104" alt="docexec logo">
</p>

# docexec · executable documentation guard

**Turn command blocks in READMEs and docs into CI tests. Every pull request runs them for real, and failures point to the exact source line.**

[![CI](https://github.com/emmy470/docexec/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/emmy470/docexec/actions/workflows/ci.yml?query=branch%3Amain)
[![PyPI](https://img.shields.io/pypi/v/docexec.svg)](https://pypi.org/project/docexec/)
[![Standalone releases](https://img.shields.io/github/v/release/emmy470/docexec?label=standalone)](https://github.com/emmy470/docexec/releases/latest)
[![Container](https://img.shields.io/badge/ghcr.io-docexec-2496ED.svg?logo=docker&logoColor=white)](https://github.com/emmy470/docexec/pkgs/container/docexec)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![License MIT](https://img.shields.io/badge/License-MIT-20765C.svg)](https://github.com/emmy470/docexec/blob/main/LICENSE)

[![docexec catches a broken README flag in a pull request, then passes after the fix.](https://raw.githubusercontent.com/emmy470/docexec/main/assets/docexec-demo.gif)](https://github.com/emmy470/docexec/tree/main/examples)

The demo uses synthetic projects: a flag changes from `--help` to `--hlep`, CI points to the file and line and blocks the merge, then the check passes after the fix. The fixture script is [`scripts/generate_demo_gif.py`](scripts/generate_demo_gif.py).

> The most expensive line in documentation is “copy and paste this.”
> `docexec` gives documentation commands the same treatment as code: a broken command, stale output, or renamed flag fails in the pull request.

## Install

Requires Python 3.11 or newer. CI covers Python 3.11–3.14 on Linux, Windows,
and macOS. See the [PyPI project](https://pypi.org/project/docexec/) and the
[pipx installation guide](https://pipx.pypa.io/stable/installation/).

```shell
pipx install docexec
docexec --version
```

You can also install it with uv. See the [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/).

```shell
uv tool install docexec
```

The current release also ships standalone programs that do not require a separate
Python installation to launch:

- Windows x86_64
- Linux x86_64
- macOS arm64
- macOS x86_64

Download the matching one-dir archive from
[GitHub Releases](https://github.com/emmy470/docexec/releases/latest). The
artifacts are unsigned, so verify `SHA256SUMS` and `manifest.json` before
running them. Python fences still require a `python3` or `python` interpreter
on `PATH`. See [Standalone programs](docs/standalone.md) for details.

## Quick start

Add expectations to a command block in `README.md`:

```bash
# docexec: assert-exit 0
# docexec: stdout-contains "Usage:"
mytool --help
```

Run the check:

```shell
docexec check README.md
```

Exit codes: `0` all blocks passed, matched a baseline, or were skipped; `1` a
block failed, an execution error occurred, or a baseline entry is stale; `2` a
configuration or parsing error occurred.

List the command blocks and parsed annotations without executing them:

```shell
docexec list README.md docs/
```

Generate suggested annotations for existing commands. `init` prints suggestions
and never edits files:

```shell
docexec init README.md
```

## Why it exists

| Situation | Without docexec | With docexec |
| --- | --- | --- |
| Install command breaks | New users copy it, get an error, and guess | The pull request fails at the exact file and line |
| CLI flag is renamed | Code changes, documentation does not | The assertion fails and blocks the merge |
| Example output goes stale | Nobody notices | `stdout-contains` fails and shows the actual output |

## Core commands

| Command | Purpose |
| --- | --- |
| `docexec check [PATHS...]` | Extract, execute, and assert documented command blocks. Supports `--format`, `--jobs`, `--fail-on`, `--config`, and `--python` |
| `docexec baseline [PATHS...]` | Create an explicit baseline from current assertion failures with a required `--reason`; stale entries fail the check |
| `docexec links [PATHS...]` | Separate link checker. Local links are checked by default; remote links require explicit `--online` |
| `docexec init [PATHS...]` | Scan documents and print suggested annotations without editing files |
| `docexec list [PATHS...]` | List command blocks, languages, line numbers, and parsed annotations |
| `docexec --help` | Show commands and options |

## Configuration

The current release supports a versioned `docexec.toml` at the repository root
for default paths, ignore rules, baselines, timeout defaults, and the Python
interpreter (existing `version = 1` files remain compatible):

```toml
version = 2
paths = ["README.md", "docs"]
ignore = ["docs/generated/**"]
# baseline = "docexec-baseline.json"

[defaults]
timeout = 60
python = "python3"
```

If the file is absent, the defaults are `README.md`, a 60-second timeout, and
the Python interpreter running `docexec`. A block-level `timeout` still wins.
Use `--python` to override the configured interpreter for one invocation. See
[the configuration contract](docs/configuration.md) for validation rules and
examples. Configured ignore decisions appear in `ignored_paths` rather than
being silently dropped. A baseline accepts only matching assertion failures,
never execution errors; see [Failure baselines](docs/baseline.md). Link
checking is separate and does not change the `check` execution guarantee; see
[Link checking](docs/links.md).

## Syntax

Annotations can be written as leading comments inside a code block:

```bash
# docexec: assert-exit 0
# docexec: stdout-contains "Usage:"
mytool --help
```

They can also be placed in an HTML comment before the block, with semicolons
between directives:

````markdown
<!-- docexec: assert-exit 0; stdout-contains "Usage:" -->
```bash
mytool --help
```
````

| Directive | Meaning |
| --- | --- |
| `assert-exit <code>` | Assert the exit code; the default is `0` |
| `stdout-contains <text>` | Standard output must contain the text |
| `stdout-regex <pattern>` | Standard output must match the regular expression |
| `stdout-not-contains <text>` | Standard output must not contain the text |
| `stderr-contains <text>` | Standard error must contain the text |
| `skip` / `skip-reason <text>` | Skip the block and record the reason |
| `require-env VAR1,VAR2` | Skip when a required environment variable is absent |
| `timeout <seconds>` | Override the default 60-second timeout |
| `cwd <dir>` | Set a working directory inside the repository root |
| `allow-network` | Declare a network dependency; this suppresses the default `NO_PROXY=*` setting but does not isolate or enable a network |
| `check-exists <cmd>` | Only check that a command is available on `PATH` |

Supported documentation formats are Markdown (`.md`), MDX (`.mdx`), and
reStructuredText (`.rst`). Supported block languages are `bash`, `sh`, `shell`,
`console`, `python`, `powershell`, `pwsh`, `cmd`, and `bat`.

In RST, use `code` or `code-block` directives:

```rst
.. docexec: stdout-contains "hello"

.. code-block:: python

   print("hello")
```

Python blocks run through the selected Python interpreter. If the example is
actually a shell command that invokes Python, tag the block as `bash` or
`shell`.

## CI integration

Save this workflow as `.github/workflows/docexec.yml` to check README and
`docs/` command blocks in pull requests:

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
      - uses: emmy470/docexec@v1.0.2
        with:
          paths: README.md,docs
          comment: true
          fail_on: fail
```

The Action is implemented in Python and does not require Bash or `gh`; its
self-test covers Linux, Windows, and macOS. `comment: true` creates or updates
one report comment through the GitHub REST API. A comment failure is reported
as a warning and does not replace the documentation-check result. Remove
`pull-requests: write` and set `comment: false` if you do not need comments.
See [the Action guide](docs/github-action.md).

The same check is available through other CI entry points:

| Entry point | Purpose | Guide |
| --- | --- | --- |
| GitHub Actions | Job summary, PR report comment, and exit-code propagation | [GitHub Action](docs/github-action.md) |
| GitLab CI | Merge-request/default-branch checks and a Markdown artifact | [GitLab CI](docs/gitlab-ci.md) |
| pre-commit | Check changed Markdown/MDX/RST files before committing | [pre-commit](docs/pre-commit.md) |
| OCI image | Reproducible Linux `amd64`/`arm64` execution environment | [OCI image](docs/container.md) |

The host environment is not copied wholesale. Only allowlisted variables and
variables explicitly named by `require-env` reach the child process.
`GITHUB_TOKEN`, `GITHUB_ENV`, `GITHUB_OUTPUT`, `GITHUB_PATH`, and
`GITHUB_STEP_SUMMARY` are excluded by default and require an explicit
`require-env` declaration when a trusted example needs one. A block that needs
a network can declare `allow-network`; this only suppresses the default
`NO_PROXY=*` behavior and does not copy parent proxy variables. The runner is
not a network or filesystem sandbox: ordinary blocks can still use the network
and read or write files with the current user's permissions.

## Who uses it

- **docexec itself (dogfooding):** the synthetic examples and Action self-test
  run real command blocks on every change.

## Compared with other tools

| Tool | Focus | Difference from docexec |
| --- | --- | --- |
| [endocode/shelldoc](https://github.com/endocode/shelldoc) | Generate shell scripts from Markdown or the reverse | It generates docs; docexec executes and asserts them |
| [ondraulehla/readme-ci](https://github.com/ondraulehla/readme-ci) | README checks | Narrower README-focused scope |
| [maypress/RunDoc](https://github.com/maypress/RunDoc) | Execute documentation code | Similar direction; smaller ecosystem |
| [realazthat/snipinator](https://github.com/realazthat/snipinator) | Extract code snippets | Extraction rather than execution and assertions |
| Hand-written CI smoke scripts | Flexible | The docs and scripts become two sources of truth |

## FAQ

1. **Will this create false positives?** Use `skip`, `skip-reason`, and
   `require-env` when an example needs an external environment. Use an explicit
   baseline to accept a known assertion failure temporarily; stale entries fail
   the check. Unannotated supported blocks use the permissive default
   expectation of exit code `0`.
2. **Does it run Windows commands?** Yes. Use `powershell` or `cmd` blocks.
   If Bash is unavailable on Windows, a Bash block is skipped with a reason.
3. **Can it run dangerous commands?** It executes the commands in your docs.
   It is not a sandbox. It reduces the environment and handles proxy settings
   by default, but it cannot restrict file access, network sockets, or
   subprocess permissions. Run it only on trusted repositories and disposable
   CI runners.
4. **How is this different from doctest?** doctest checks interactive Python
   examples. docexec covers README, deployment, and multi-language command
   examples.
5. **Which files are supported?** The current version supports `.md`, `.mdx`, and
   `.rst`. Python blocks execute through the selected Python interpreter; use
   `bash` or `shell` for a shell command that invokes `python`.
6. **Do standalone programs need Python?** No Python installation is needed to
   launch the program or run shell blocks. Python fences still look for
   `python3` or `python` on `PATH`. The artifacts are not code-signed, so your
   OS may show a security warning; verify against `SHA256SUMS` on the release
   page before running them.

See [Standalone programs](docs/standalone.md), [Security](docs/security.md),
[FAQ](docs/faq.md), and the
[JSON report contract](docs/json-report.md) for details. The
[extension boundaries](docs/extensions.md) describe the stable integration
surface.

## Roadmap

The full roadmap, platform matrix, and release gates are in
[docs/roadmap.md](docs/roadmap.md).

- v0.1: Markdown/MDX execution, assertions, GitHub Action, and pull-request comments
- v0.2: Stable configuration contract, native Python blocks, `.rst`, stable JSON fields, and three-platform CLI smoke
- v0.3: Four native standalone targets, checksum manifests, and native-runner smoke
- v0.4: GitLab CI, pre-commit, multi-architecture OCI image, and cross-platform Action hardening
- v0.5: Explicit baselines, visible ignore policies, JSON schema v2, separate link checking, and extension boundaries
- v1.0: Stable configuration/report schemas, 1.x compatibility guarantees, keyless provenance, and end-to-end release verification
- v1.0.1: Unmatched glob errors, output-sized report fences, the PEP 561 typing marker, and Dependabot dependency maintenance
- v1.0.2: Dependency and GitHub Actions version updates without changing the frozen 1.0 contract

## License, contribution, and docs

- License: [MIT](https://github.com/emmy470/docexec/blob/main/LICENSE)
- Issues and ideas: [GitHub Issues](https://github.com/emmy470/docexec/issues)
- Contribution guide: [CONTRIBUTING.md](CONTRIBUTING.md)
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Chinese README: [README.md](README.md)

### Author and acknowledgements

- **Author**: GitHub: https://github.com/emmy470 | Gitee: https://gitee.com/KingSleyF
