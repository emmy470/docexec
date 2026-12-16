# Roadmap

`docexec` makes command examples in documentation executable in CI. Version
targets below are rolling goals, not calendar guarantees. A release is marked
complete only after the checks in [Quality gates](#quality-gates) pass.

Current release: **v0.1.1** (2026-12-16). The first goal is to make the core
command runner trustworthy across platforms before adding more integrations.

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
| Python package / `pipx` CLI | v0.1 | Primary distribution through v1.0 |
| GitHub Action | v0.1 | Hardened v2 in v0.4 |
| Windows x86_64 standalone | Not published | v0.3 |
| Linux x86_64 standalone | Not published | v0.3 |
| macOS arm64 standalone | Not published | v0.3 |
| macOS x86_64 standalone | Not published | v0.3 |
| GitLab CI template | Not published | v0.4 |
| pre-commit hook | Not published | v0.4 |
| OCI image | Not published | v0.4, optional |
| Editor/LSP integration | Not planned as a prerequisite | Evaluate after v0.5 |

The PyPI wheel is pure Python and can be installed on any supported Python
platform. That does not mean every OS execution path has been tested; see the
platform matrix below.

## Platform matrix

| Platform | Wheel/CLI | Standalone program | Evidence |
| --- | --- | --- | --- |
| Linux x86_64 | Available | Planned v0.3 | GitHub CI + platform smoke passed |
| Windows x86_64 | Available | Planned v0.3 | Local tests + platform smoke passed |
| macOS (`macos-latest`) | Available through Python | Planned v0.3 | Platform smoke passed; archive not published |
| macOS Intel x86_64 | Available through Python | Planned v0.3 | Not yet verified in CI |

Standalone programs mean a packaged executable that does not require a
separate Python installation. They still use the target system's `bash`,
PowerShell, or `cmd.exe`; the shell is not bundled.

## Release plan

### v0.1.1 — stabilization

- Fix priority bugs without changing the annotation contract.
- Keep the current report and exit-code behavior compatible.
- Correct documentation that claims more isolation or platform support than
  the implementation provides.

### v0.2 — execution contract

- Add a stable configuration contract for paths, ignore rules, and defaults.
- Run Python code blocks with the selected Python interpreter.
- Add `.rst` support and stable JSON report fields.
- Run Python 3.11/3.12 checks on Linux, Windows, and macOS.
- Define migration notes for any behavior change.

### v0.3 — standalone programs

- Build on native runners for Windows x86_64, Linux x86_64, macOS arm64, and
  macOS x86_64.
- Start with one-dir artifacts; evaluate one-file only after startup,
  dynamic-library, and antivirus tests.
- Publish `SHA256SUMS` and a manifest containing version, commit, OS,
  architecture, Python version, and build time.
- Smoke-test `--version`, `--help`, and a real synthetic `check` on every
  target before release.
- Document unsigned artifact limitations; do not imply that an unsigned
  binary is trusted by Windows or macOS.

### v0.4 — CI ecosystem

- Harden the GitHub Action and keep the report/comment contract stable.
- Add a GitLab CI template and a pre-commit hook.
- Evaluate an OCI image for reproducible runners; the image is not a
  substitute for a security sandbox.
- Keep one report schema across all integrations.

### v0.5 — scale and extension points

- Add baseline and ignore policies that do not silently hide failures.
- Stabilize the JSON schema and document compatibility rules.
- Evaluate optional link checking as a separate capability, not a core
  execution guarantee.
- Define plugin boundaries only after the core contract is stable.

### v1.0 — stable contract

- Freeze the 1.0 configuration and report schemas with a compatibility policy.
- Publish signed or checksum-verified artifacts where credentials allow.
- Complete the platform, security, and migration documentation.
- Require evidence for every platform and distribution channel before calling
  a release “multi-platform.”

## Quality gates

A release is blocked when any of these are true:

1. `pytest`, lint, format, type checks, or the relevant platform smoke fails.
2. `__version__`, `pyproject.toml`, `CHANGELOG.md`, and the release tag differ.
3. README, roadmap, security, or FAQ describes a capability that is not
   implemented.
4. A standalone release is missing a required platform artifact or checksum.
5. A P0 issue is open without a documented workaround.

## Reporting and drift checks

- Use the repository Issue Forms for reproducible bugs, feature proposals, or
  documentation drift.
- See [Issue triage](issue-triage.md) for severity and evidence requirements.
- See [Security boundary](security.md) before running commands from untrusted
  documents.
- The repository's `docs-drift` workflow executes synthetic examples and
  checks CLI/document contracts. The `platform-smoke` workflow records native
  CLI evidence.

## Not planned

- A general-purpose filesystem or network sandbox.
- A web dashboard or desktop GUI.
- Automatic execution of deployment commands without explicit review.
- Claiming cross-compiled binaries as native platform releases.
