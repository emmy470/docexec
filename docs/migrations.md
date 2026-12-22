# Migration notes

## From 1.0.1 to 1.0.2

No configuration, annotation, report-schema, baseline-format, CLI-option, or
exit-code changes are required. Version 1.0.2 is a dependency and continuous
integration maintenance patch:

- Python dependency ranges move to `markdown-it-py>=3,<5` and
  `rich>=13,<16`.
- Repository workflows and the composite Action move to the current GitHub
  Actions and Docker action majors (`actions/checkout@v7`,
  `actions/setup-python@v7`, `actions/upload-artifact@v7`,
  `actions/download-artifact@v8`, `actions/attest-build-provenance@v4`,
  `docker/setup-qemu-action@v4`, `docker/setup-buildx-action@v4`,
  `docker/login-action@v4`, `docker/metadata-action@v6`, and
  `docker/build-push-action@v7`).
- Current repository pins move to `v1.0.2`; 1.0.x configuration, baselines,
  and report data remain valid, and standalone artifacts remain unsigned with
  keyless provenance attestations.

## From 1.0.0 to 1.0.1

No configuration, annotation, report-schema, baseline-format, CLI-option, or
exit-code changes are required. Version 1.0.1 is a maintenance patch:

- Glob patterns that match no files now produce a path error (exit code `2`)
  instead of silently passing with zero blocks. Update CI path lists or globs
  that relied on an empty match.
- Markdown reports and Action diagnostic reports size output fences to the
  captured text, so output containing backticks cannot break the report
  layout.
- The wheel and source distribution now include the PEP 561 `py.typed` marker.
- Dependabot tracks Python and GitHub Actions dependency updates weekly.

Current repository pins move to `v1.0.1`; 1.0.0 configuration, baselines, and
report data remain valid.

## From 0.5.x to 1.0.0

Version 1.0.0 freezes the public contract without removing v0.5 commands or
report fields. Most repositories only need to update pinned tags. Review the
following changes.

### Configuration and reports remain compatible

- `docexec.toml` versions 1 and 2 keep working with the same fields and
  defaults. Configuration tables remain closed and reject unknown keys.
- JSON reports remain `schema_version: 2`, baselines remain `version: 1`, and
  link reports remain `schema_version: 1`.
- Additive optional fields within a schema version are now explicit policy.
  The packaged JSON Schemas accept unknown optional fields, and baseline
  loading ignores unknown optional keys. Consumers must ignore fields they do
  not recognize; required fields, meanings, and enum values remain frozen.
  See [Compatibility policy](compatibility.md).

### GitHub runner variables are no longer inherited by default

The command runner now omits `GITHUB_TOKEN`, `GITHUB_ENV`, `GITHUB_OUTPUT`,
`GITHUB_PATH`, and `GITHUB_STEP_SUMMARY` from the environment passed to fenced
commands, including when docexec runs outside the GitHub Action. Other
`GITHUB_*` and `RUNNER_*` runtime variables remain in the allowlist.

If a trusted example needs one of the excluded variables, add an explicit
`require-env` directive (for example
`# docexec: require-env GITHUB_TOKEN`) and keep the value out of command text
and assertions. Prefer a synthetic fixture when a real credential is not
required.

### Standalone artifacts remain unsigned and gain keyless provenance

No Windows Authenticode, Apple Developer ID, or notarization credentials are
configured, so standalone programs remain unsigned and SmartScreen or
Gatekeeper warnings still apply. Each of the eight GitHub Release assets now
has a GitHub keyless build provenance attestation, in addition to `SHA256SUMS`
and `manifest.json`. PyPI publishes PEP 740 provenance through trusted
publishing, and the OCI image keeps SLSA provenance and SPDX SBOM attestations.

Verify a downloaded asset with `gh attestation verify <file> --repo
emmy470/docexec`, or run `python scripts/verify_release.py --version 1.0.0`.

### GitLab CI template

The template pins `v1.0.0`. Its YAML and shell behavior are covered by local
contract tests, including exit-code and artifact simulation. A real GitLab
pipeline is not executed by this repository's CI; run one merge-request
pipeline when first connecting a GitLab project. See [GitLab CI](gitlab-ci.md).

### Pins updated to v1.0.0

GitHub Action, GitLab CI, pre-commit, container, and standalone examples in
this repository now pin `v1.0.0`. Existing `v0.5.x` tags, baselines, and
configuration files remain valid.

## From 0.5.0 to 0.5.1

No configuration, annotation, report-schema, or baseline-format changes are
required. Version 0.5.1 contains bug fixes only:

- Windows subprocess output now decodes non-UTF-8 console encodings instead of
  replacing characters and normalizes line endings to LF; `python` blocks
  request UTF-8 stdio by default.
- `check-exists` checks only the filtered `PATH` of the block. If the block
  environment has no `PATH`, the check fails instead of consulting the host
  environment.
- Baseline capture validates entries before writing and replaces the target
  file atomically. Malformed remote URLs are reported as link failures rather
  than aborting the link check.
- GitHub Action checks no longer inherit workflow control files such as
  `GITHUB_ENV` or `GITHUB_STEP_SUMMARY`; job summaries are capped by UTF-8
  byte length.

CI examples in this repository now pin `v0.5.1`. Existing `v0.5.0` tags and
baseline files remain valid.

## From 0.4.x to 0.5.0

### Configuration version 1 remains valid

Existing `version = 1` files keep their paths, ignore rules, and defaults. The
new optional `baseline` field requires `version = 2`:

```toml
version = 2
paths = ["README.md", "docs"]
ignore = ["docs/generated/**"]
baseline = "docexec-baseline.json"

[defaults]
timeout = 60
python = "python3"
```

Without a configured or explicit baseline, `check` preserves the previous
execution behavior and exit codes.

### JSON reports move from schema version 1 to version 2

All version 1 fields remain available and keep their meaning. Version 2 adds:

- `summary.baselined`, `summary.ignored_paths`, and
  `summary.stale_baseline`;
- top-level `baseline` metadata and `ignored_paths`;
- `blocks[].baseline`, which is `null` or contains the matched fingerprint
  and accepted reason;
- the `baselined` block status, used only for explicitly accepted assertion
  failures.

Consumers that read only `summary.pass`, `fail`, `skip`, or `error` continue
to see accurate counts. Consumers with exhaustive status switches should
update to schema version 2 and treat unknown future statuses conservatively.
See [JSON report](json-report.md).

### Ignore decisions are visible

Configured ignore rules still exclude the same files and directories from
discovery. Reports now list ignored paths with the matched pattern, so a file
can no longer disappear silently from a report. Built-in VCS, cache, build,
and dependency directory exclusions remain standard discovery behavior.

### Baseline and links are explicit commands

`docexec baseline --reason "..."` creates a reviewed baseline of current
assertion failures. `docexec links` is a separate link checker; remote checks
require `--online` and are not part of the `check` execution contract. CI
entry points continue to call `docexec check` and pin their examples to
`v0.5.0`. See [Failure baselines](baseline.md) and [Link checking](links.md).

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
