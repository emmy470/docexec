# Roadmap

`docexec` makes command examples in documentation executable in CI. Version
targets below are rolling goals, not calendar guarantees. A release is marked
complete only after the checks in [Quality gates](#quality-gates) pass.

Current release: **v1.0.2** (2026-12-22). The stable 1.0 contract freezes the
configuration, report, CLI, and integration interfaces with an explicit
compatibility policy, adds keyless provenance attestations and end-to-end
release verification, and hardens the default command environment. The 1.0.1
maintenance patch fixes unmatched glob handling and Markdown fence escaping;
the 1.0.2 maintenance patch refreshes dependencies and GitHub Actions versions
without changing the frozen contract.

## Product principles

- Prefer a small, auditable command runner over an implied sandbox.
- Preserve source line numbers and make failures actionable.
- Keep annotations optional and explicit; do not execute untrusted examples by
  default just because they look runnable.
- Publish platform evidence, not only build intentions.
- Keep the Python package, standalone programs, and CI integrations on the
  same command and report contracts.

## Interfaces and distribution

| Interface | Current | Target |
| --- | --- | --- |
| Python package / `pipx` CLI | v1.0 | Primary distribution through 1.x |
| GitHub Action | v1.0 | Maintain the Python-backed v2 contract |
| Windows x86_64 standalone | v1.0 (published since v0.3) | Maintain for supported releases |
| Linux x86_64 standalone | v1.0 (published since v0.3) | Maintain for supported releases |
| macOS arm64 standalone | v1.0 (published since v0.3) | Maintain for supported releases |
| macOS x86_64 standalone | v1.0 (published since v0.3) | Maintain for supported releases |
| GitLab CI template | v1.0 (published since v0.4) | Maintain with the same report contract |
| pre-commit hook | v1.0 (published since v0.4) | Maintain changed-file behavior |
| OCI image | v1.0 (published since v0.4) for `linux/amd64` and `linux/arm64` | Maintain release tags and evidence |
| Editor/LSP integration | Not planned as a prerequisite | Evaluate after 1.0 |

The PyPI wheel is pure Python and can be installed on any supported Python
platform. That does not mean every OS execution path has been tested; see the
platform matrix below.

The wheel/CLI test matrix covers Python 3.11–3.14 on Linux, Windows, and macOS.
Standalone programs and the OCI image continue to be built with Python 3.11.

## Platform matrix

| Platform | Wheel/CLI | Standalone program | Evidence |
| --- | --- | --- | --- |
| Linux x86_64 | Available | Available | Native `ubuntu-latest` build, smoke, and archive round trip |
| Windows x86_64 | Available | Available | Native `windows-latest` build, smoke, and archive round trip |
| macOS arm64 | Available | Available | Native `macos-15` build, smoke, and archive round trip |
| macOS x86_64 | Available through Python | Available | Native `macos-15-intel` build, smoke, and archive round trip |
| OCI `linux/amd64` | Image available | Not applicable | Native build and container smoke |
| OCI `linux/arm64` | Image available | Not applicable | Buildx build and QEMU container smoke |

Standalone programs mean a packaged executable that does not require a
separate Python installation. They still use the target system's `bash`,
PowerShell, or `cmd.exe`; the shell is not bundled.

## Release plan

### v0.1.1 — stabilization

- Fix priority bugs without changing the annotation contract.
- Keep the current report and exit-code behavior compatible.
- Correct documentation that claims more isolation or platform support than
  the implementation provides.

### v0.2 — execution contract (released 2026-12-16)

- Add a stable configuration contract for paths, ignore rules, and defaults.
- Run Python code blocks with the selected Python interpreter.
- Add `.rst` support and stable JSON report fields.
- Run Python 3.11/3.12 checks on Linux, Windows, and macOS.
- Define migration notes for any behavior change.

### v0.3 — standalone programs (released 2026-12-16)

- Build on native runners for Windows x86_64, Linux x86_64, macOS arm64, and
  macOS x86_64.
- Publish one-dir artifacts, `SHA256SUMS`, and a merged manifest containing
  version, commit, OS, architecture, Python version, and build time.
- Smoke-test `--version`, `--help`, a synthetic `check`, Python/RST examples,
  and the final archive on every target before release.
- Keep the artifacts unsigned and document the Windows SmartScreen and macOS
  Gatekeeper consequences.

### v0.4 — CI ecosystem (released 2026-12-16)

- Replaced the Bash Action path with a Python runner that is self-tested on
  Linux, Windows, and macOS.
- Added `report_path`, REST-based pull-request comments, and non-fatal comment
  warnings while preserving the existing input and exit-code contract.
- Added a GitLab CI template with always-uploaded Markdown and error artifacts.
- Added a pre-commit hook for changed Markdown, MDX, and RST files.
- Published a non-root `linux/amd64` and `linux/arm64` OCI image with OCI
  metadata, provenance, and an SBOM. The image is not described as a security
  sandbox.
- Kept the CLI, exit codes, and report schema shared across every integration.

### v0.5 — scale and extension points (released 2026-12-16)

- Added explicit failure baselines with stable fingerprints, occurrence
  matching, stale-entry failures, and visible `baselined` results.
- Made configured ignore rules auditable through `ignored_paths` in every
  report instead of silently dropping files.
- Stabilized JSON report schema version 2 with packaged schemas and documented
  compatibility rules while retaining every version 1 field.
- Added `docexec baseline` and `docexec links`; the link checker is separate
  from `check`, offline by default, and requires explicit `--online` with
  guarded remote requests.
- Documented extension boundaries and kept dynamic plugin loading out of the
  core until a versioned, opt-in security model is defined.
- Added v0.4-to-v0.5 migration notes and a deterministic performance baseline.

### v1.0 — stable contract (released 2026-12-18)

- Froze the 1.x public contract in a compatibility policy: CLI commands and
  exit codes, configuration versions 1 and 2, report schema version 2,
  baseline version 1, links schema version 1, directives, environment
  semantics, and CI entry points. Same-version additive optional JSON fields
  are allowed; consumers ignore unknown fields.
- Added Draft 2020-12 validation and golden fixtures for the report, baseline,
  and links schemas, and verified schema files inside wheel and sdist assets.
- Added GitHub keyless build provenance attestations for all eight Release
  assets, verified in the release workflow before publication, plus
  `scripts/verify_release.py` for Release assets, `SHA256SUMS`, manifest,
  PyPI PEP 740 provenance and fresh install, and GHCR digests with provenance
  and SBOM attestations.
- Hardened the default command environment by excluding `GITHUB_TOKEN`,
  `GITHUB_ENV`, `GITHUB_OUTPUT`, `GITHUB_PATH`, and `GITHUB_STEP_SUMMARY`;
  trusted examples opt in through `require-env`. Added `.github/SECURITY.md`.
- Kept standalone artifacts unsigned because Authenticode, Developer ID, and
  notarization credentials are not configured; documented the keyless
  attestation path alongside `SHA256SUMS` and `manifest.json`.
- Added local GitLab template shell-contract tests as the documented substitute
  for a hosted GitLab pipeline; no real GitLab pipeline is claimed.

### v1.0.1 — maintenance (released 2026-12-22)

- Rejected unmatched glob patterns as path errors instead of silently passing
  with zero discovered blocks.
- Sized Markdown report and Action diagnostic code fences to the captured
  output so embedded backticks cannot close a block early.
- Shipped the PEP 561 `py.typed` marker and added weekly Dependabot updates for
  Python and GitHub Actions dependencies.
- Refreshed current release pins and maintenance documentation to `v1.0.1`.

### v1.0.2 — maintenance (released 2026-12-22)

- Refreshed Python dependency ranges for `markdown-it-py` and `rich` from the
  weekly Dependabot group.
- Updated GitHub Actions and Docker action majors across workflows and the
  composite Action, and aligned the release-asset contract test with the new
  provenance action major.
- Refreshed current release pins and maintenance documentation to `v1.0.2`.

### v1.1.0 — additive evolution (in progress)

- Extend Linux, Windows, and macOS wheel/CLI evidence to Python 3.11–3.14
  without raising the `requires-python >=3.11` floor or changing the frozen
  1.x contracts.
- Evaluate report and diagnostic consumers (Editor/LSP, SARIF, GitHub
  annotations) and add only optional JSON fields when a concrete consumer
  requires them, keeping `schema_version` 2.
- Keep the local GitLab template shell-contract tests until a hosted GitLab
  runner is available for a real pipeline.

### v1.1+ — maintenance and additive evolution

- No breaking changes are scheduled before the next major release. Patch and
  minor releases follow the [compatibility policy](compatibility.md) and the
  quality gates below.
- Candidate maintenance work includes dependency and runner-image updates,
  stronger cross-platform evidence, additive optional report fields when they
  have a concrete consumer, and a real GitLab pipeline once a hosted runner is
  available.

## Quality gates

A release is blocked when any of these are true:

1. `pytest`, lint, format, type checks, or the relevant platform smoke fails.
2. `__version__`, `pyproject.toml`, `CHANGELOG.md`, and the release tag differ.
3. README, roadmap, security, or FAQ describes a capability that is not
   implemented.
4. A standalone release is missing a required platform artifact or checksum.
5. A tagged release does not publish both container architectures or either
   release image tag fails its smoke check.
6. A P0 issue is open without a documented workaround.
7. A Release asset is missing its attestation, or
   `scripts/verify_release.py` fails for a published release.

## Reporting and drift checks

- Use the repository Issue Forms for reproducible bugs, feature proposals, or
  documentation drift.
- See [Issue triage](issue-triage.md) for severity and evidence requirements.
- See [Security boundary](security.md) before running commands from untrusted
  documents.
- The repository's `docs-drift` workflow executes synthetic examples and
  checks CLI/document contracts. The `platform-smoke` workflow records Python
  CLI evidence, and the `standalone` workflow records native packaged-program
  evidence for all four targets. The `container` workflow records image
  evidence for both Linux architectures before publication.

## Not planned

- A general-purpose filesystem or network sandbox.
- A web dashboard or desktop GUI.
- Automatic execution of deployment commands without explicit review.
- Claiming cross-compiled binaries as native platform releases.
