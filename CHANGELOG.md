# Changelog

All notable changes to `docexec` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-16

### Added

- Versioned `docexec.toml` configuration for default paths, ignore globs,
  timeout defaults, and the Python interpreter.
- Native execution of `python` code blocks through a selected Python
  interpreter, including the new `--python` CLI override.
- reStructuredText (`.rst`) `code` and `code-block` directive support with
  source line numbers.
- Stable JSON report schema version 1, including `code_start_line` and
  explicit `schema_version`.
- Cross-platform CI coverage for Python 3.11 and 3.12 on Linux, Windows, and
  macOS, plus a native Python example.
- Configuration, migration, JSON report, and exit-code documentation.
- English README with a language switch to the existing Chinese README.
- GitHub Action support for an optional `config` input; leaving `paths` empty
  lets configured default paths apply.

### Changed

- Python fences no longer run through Bash. Use `bash` or `shell` for a shell
  command that invokes `python`.
- Directory discovery now also includes `.rst`, and configured ignore rules
  apply to explicit files as well as directory traversal.

## [0.1.1] - 2026-12-16

### Added

- Long-term roadmap covering the command kernel, standalone programs, CI
  integrations, and stable contracts.
- Issue Forms and triage rules for reproducible bugs, features, and
  documentation drift.
- Documentation drift and native-platform smoke workflows, plus contract tests
  for documented commands, versions, and roadmap targets.

### Fixed

- Terminal and Markdown reports now show stdout and stderr separately, so a
  failure in one stream is not hidden by output from the other.
- Markdown reports now include the diagnostic message for execution errors
  such as an invalid `cwd`, and report the error count in the summary.

## [0.1.0] - 2026-12-15

### Added

- Markdown and MDX command-block extraction with exact source line numbers.
- HTML-comment directives and in-block `# docexec:` annotations.
- Assertions for exit codes, stdout/stderr content, regexes, and executable availability.
- Skip directives, required environment variables, custom working directories, and timeouts.
- Environment allowlisting, credential isolation, output tail truncation, and process-tree cleanup.
- `check`, `list`, and `init` commands with text, JSON, and Markdown reports.
- Composite GitHub Action with Job Summary output, PR comments, and exit-code propagation.
- Synthetic CLI, Python library, and operations-document examples.
- CI coverage on Python 3.11 and 3.12 plus an Action self-test.

### Security

- Host environment is not copied wholesale; only allowlisted runtime variables and explicit
  `require-env` values are passed. `GITHUB_*` / `RUNNER_*` may contain credentials and should be
  treated as sensitive.
- `allow-network` only suppresses the default `NO_PROXY=*` setting; it does not copy proxy values
  from the parent and is not a network-isolation switch.

## 作者与致谢

- **作者**：GitHub：https://github.com/emmy470 ｜ Gitee：https://gitee.com/KingSleyF
