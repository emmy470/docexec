# Changelog

All notable changes to `docexec` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Long-term roadmap covering the command kernel, standalone programs, CI
  integrations, and stable contracts.
- Issue Forms and triage rules for reproducible bugs, features, and
  documentation drift.
- Documentation drift and native-platform smoke workflows, plus contract tests
  for documented commands, versions, and roadmap targets.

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
