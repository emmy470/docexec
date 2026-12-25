# Changelog

All notable changes to `docexec` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Extend Linux, Windows, and macOS CI and native CLI smoke coverage to Python
  3.13 and 3.14; package classifiers now advertise Python 3.11–3.14 while
  `requires-python` remains `>=3.11`, and standalone programs and the OCI image
  continue to build on Python 3.11.

## [1.0.2] - 2026-12-22

### Changed

- Refresh the GitHub Actions toolchain used by the release, publish,
  container, standalone, smokes, docs-drift, and Action self-test workflows:
  `actions/checkout` v7, `actions/setup-python` v7,
  `actions/upload-artifact` v7, `actions/download-artifact` v8,
  `actions/attest-build-provenance` v4, `docker/setup-qemu-action` v4,
  `docker/setup-buildx-action` v4, `docker/login-action` v4,
  `docker/metadata-action` v6, and `docker/build-push-action` v7.
- Refresh Python dependency ranges from the Dependabot group:
  `markdown-it-py>=3,<5` and `rich>=13,<16`.
- Update the release-asset contract test to track the provenance action major
  version and refresh current release references and maintenance documentation
  to `v1.0.2`; frozen 1.x contracts and existing 1.0.x configuration,
  baselines, and reports remain compatible.

## [1.0.1] - 2026-12-22

### Fixed

- Reject glob patterns that match no files as a path error (exit code `2`)
  instead of silently passing with zero discovered blocks.
- Size Markdown report and GitHub Action diagnostic fences to the captured
  output so embedded backticks cannot close a code block early.
- Ship the PEP 561 `py.typed` marker in the wheel and source distribution so
  type checkers recognize the package's existing inline annotations.

### Changed

- Add weekly Dependabot updates for Python and GitHub Actions dependencies.
- Refresh current release references and maintenance documentation to
  `v1.0.1`; frozen 1.x contracts and existing 1.0.0 configuration, baselines,
  and reports remain compatible.

## [1.0.0] - 2026-12-18

### Added

- A 1.x compatibility policy covering CLI commands and exit codes,
  configuration versions 1 and 2, JSON report/baseline/links schemas,
  directives, environment semantics, and CI integrations, including a 90-day
  and one-minor-release deprecation window.
- Additive optional JSON fields within a schema version are now explicit
  policy; packaged schemas accept unknown optional fields and baseline loading
  ignores unknown optional keys.
- Draft 2020-12 schema validation and golden fixtures for report v2,
  baseline v1, and links v1, including additive-field and invalid-payload
  cases.
- GitHub keyless build provenance attestations for all eight Release assets,
  verified by the release workflow before publication.
- `scripts/verify_release.py`, an end-to-end release verifier covering GitHub
  asset downloads, `SHA256SUMS`, `manifest.json`, embedded schemas, GitHub
  attestations, PyPI PEP 740 provenance and a fresh public-index install, and
  GHCR multi-architecture digests with SLSA provenance and SPDX SBOM
  attestations.
- Local GitLab CI template shell-contract tests covering exit codes, report and
  error artifacts, `--config`, and `--fail-on`; a hosted GitLab pipeline is
  explicitly documented as not executed.
- `.github/SECURITY.md` with private vulnerability reporting guidance.

### Changed

- The default command environment excludes `GITHUB_TOKEN`, `GITHUB_ENV`,
  `GITHUB_OUTPUT`, `GITHUB_PATH`, and `GITHUB_STEP_SUMMARY`; trusted examples
  opt in through `require-env`. Other `GITHUB_*` and `RUNNER_*` runtime
  variables remain allowlisted, and the GitHub Action still withholds the five
  excluded variables from its check subprocess.
- Standard standalone artifacts remain unsigned; documentation and release
  verification now use the GitHub keyless attestation path alongside
  `SHA256SUMS` and `manifest.json`.
- Current CI examples, templates, OCI tags, and release references pin
  `v1.0.0`; package metadata moves to Production/Stable.

### Security

- Reduced default exposure of GitHub workflow state and credentials to
  documented commands, with explicit `require-env` opt-in for trusted blocks.
- Added schema/content checks so wheel and sdist assets must embed the
  packaged JSON schemas, and repeated release channel integrity checks in
  `scripts/verify_release.py`.

## [0.5.1] - 2026-12-17

### Fixed

- Decode subprocess output as UTF-8 first, then with the Windows locale/OEM
  fallback, and normalize CRLF/CR line endings so non-UTF-8 consoles no longer
  produce replacement characters on Windows.
- Request UTF-8 stdio for `python` blocks by default.
- Print failure details, baseline reasons, ignored paths, and listed block
  fields as literal text so bracketed output such as `[/]` cannot crash Rich
  markup parsing.
- Isolate `check-exists` lookups to the block's filtered `PATH`, including
  case-insensitive lookup on Windows, without falling back to the host PATH.
- Report malformed URLs as link failures instead of aborting the whole link
  check, and improve line numbers for percent-encoded targets, reference
  links, HTML entities, and escaped Markdown targets.
- Validate baseline entries and duplicate keys before writing, use a unique
  temporary file with atomic replacement and cleanup, and reject out-of-root
  document paths when capturing baselines.
- Refuse unexpected files in release output without deleting anything, and
  reject boolean manifest `schema_version` and size fields.
- Remove workflow control variables (`GITHUB_ENV`, `GITHUB_OUTPUT`,
  `GITHUB_PATH`, `GITHUB_STEP_SUMMARY`) from the Action's check subprocess and
  enforce the job-summary limit in UTF-8 bytes.

### Changed

- The docs-drift workflow now checks repository links with `docexec links`.
- Current CI examples and release references use `v0.5.1`.

## [0.5.0] - 2026-12-16

### Added

- Explicit failure baselines with stable block/failure fingerprints,
  per-occurrence matching, recorded reasons, and stale-entry detection.
- `docexec baseline --reason` to create or replace a baseline from current
  assertion failures while refusing execution errors.
- `docexec check --baseline` and `--no-baseline`, plus configuration version 2
  support for an optional `baseline` path.
- Visible ignored paths in text, Markdown, and JSON reports, including the
  matched configured pattern and file/directory kind.
- JSON report schema version 2 and packaged JSON Schemas for reports,
  baselines, and link checks, with documented compatibility rules.
- A separate `docexec links` command with local checking by default, explicit
  `--online` remote checks, redirect validation, private-network blocking, and
  JSON output.
- Extension-boundary documentation, v0.4-to-v0.5 migration notes, and a
  deterministic synthetic performance benchmark.

### Changed

- `check` counts `baselined` blocks separately and exits with code `1` for
  stale baseline entries unless `--fail-on never` is used.
- Configuration version 1 remains accepted; only version 2 may set `baseline`.
- CI examples and release references now use `v0.5.0`.

### Security

- The link checker rejects credentials in URLs and non-public network targets
  by default, validates redirects, and documents that this guard is not a
  sandbox.
- Baselines cannot suppress execution errors, configuration errors, or parsing
  errors, and stale entries remain visible to reviewers.

## [0.4.0] - 2026-12-16

### Added

- A Python-backed composite GitHub Action with `report_path` output and
  self-tests on Linux, Windows, and macOS.
- A GitLab CI template that runs the OCI image and uploads the Markdown report
  even when the job fails.
- A `pre-commit` hook manifest for changed Markdown, MDX, and RST files.
- A multi-architecture OCI image for `linux/amd64` and `linux/arm64`, with
  non-root execution, OCI metadata, provenance, and an SBOM.
- Container smoke tests that execute passing Python/RST examples and verify
  that an intentionally broken example is rejected.
- Integration documentation and contract tests for every new CI entry point.

### Changed

- The GitHub Action now uses a cross-platform Python runner instead of Bash
  and the `gh` CLI.
- Pull-request reports are created or updated through the GitHub REST API and
  carry a stable marker. A comment failure warns but does not mask the check
  result.
- CI scripts and documentation now use `v0.4.0` for the GitHub Action and
  release image.

### Security

- The Action uses `pull-requests: write` only when comments are enabled; the
  container publish job receives `packages: write` separately.
- The OCI image runs as UID/GID `10001` and documents that it remains an
  execution environment, not a hardened sandbox for untrusted documents.

## [0.3.0] - 2026-12-16

### Added

- Native one-dir standalone programs for Windows x86_64, Linux x86_64,
  macOS arm64, and macOS x86_64, built on matching GitHub-hosted runners.
- Platform archives with `BUILD-INFO.json`, versioned filenames, SHA256
  checksums, and a merged `manifest.json`.
- A `standalone` workflow that builds and smoke-tests all four targets and
  rejects an incomplete platform manifest.
- Build and release scripts for PyInstaller packaging, archive round-trip
  verification, manifest aggregation, and `SHA256SUMS` generation.
- Standalone installation, integrity, runtime, and unsigned-artifact
  documentation.

### Changed

- The release workflow now publishes the four standalone archives, the Python
  wheel, the source distribution, `manifest.json`, and `SHA256SUMS` together.
- Frozen executables no longer reuse the PyInstaller bootloader as a Python
  interpreter for `python` fences; they select `python3` or `python` from the
  target system's `PATH`.

### Security

- Standalone artifacts are not code-signed or notarized. Windows SmartScreen
  and macOS Gatekeeper may warn about or reject them; users are directed to
  verify the release checksums and are not told that the system trusts the
  binaries.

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
