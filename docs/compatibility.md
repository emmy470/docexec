# Compatibility policy

`docexec` follows Semantic Versioning starting with 1.0.0. Within the 1.x
series, a release does not remove or change a frozen public contract without a
new major version.

## Frozen in 1.x

- CLI command names and documented options for `check`, `init`, `list`,
  `baseline`, and `links`.
- Exit codes `0`, `1`, and `2` and their meanings in [Exit codes](exit-codes.md).
- Configuration versions `1` and `2` in [Configuration](configuration.md).
  Version 1 remains accepted for existing repositories throughout 1.x.
  Configuration tables are closed: unknown keys are rejected to catch typos,
  so adding a configuration key requires a new configuration `version`.
- JSON report `schema_version` 2, baseline `version` 1, and links
  `schema_version` 1, including the packaged schemas in
  `src/docexec/schemas/`.
- Directive names and semantics, report field meanings, and the documented
  environment allowlist and exclusions.
- GitHub Action inputs and outputs, GitLab CI template variables, and the
  pre-commit hook `id` and `entry` contract.
- Standalone target names (`windows-x86_64`, `linux-x86_64`, `macos-arm64`,
  `macos-x86_64`), the archive layout, and the OCI `linux/amd64` and
  `linux/arm64` platforms.

Implementation details that are not part of these contracts, including log
wording, internal modules, and dependency versions, may change in any release.

## Additive JSON fields

Within the same `schema_version` or baseline `version`, a producer may add
optional fields to any JSON object. Required fields, their types and meaning,
closed enum values, and the top-level version constant are frozen for that
version.

Consumers must ignore fields they do not recognize. Consumers must treat an
unrecognized block `status` or link `kind` conservatively as non-passing rather
than as success. Removing or renaming a field, changing a required field or its
meaning, or extending a status or kind enum requires a new schema or format
version.

The packaged JSON Schemas intentionally do not set
`additionalProperties: false`; they enforce required fields, types, patterns,
and enums while accepting additive optional fields. `docexec` itself also
ignores unknown optional keys when loading a baseline file.

## Deprecation window

A deprecated CLI option, configuration form, integration input, or report
field is documented in `CHANGELOG.md` and the relevant guide before removal.
Deprecated contract behavior remains available for at least one subsequent
minor release and at least 90 days after the deprecation notice, and is not
removed before the next major release. A security fix may require a faster
tightening; in that case the change is called out in `CHANGELOG.md` and
[Security boundary](security.md).

## Version pins in examples

Documentation examples pin the current release tag (`v1.0.2`). Pinning an exact
release, OCI digest, or pre-commit `rev` is recommended for CI; floating tags
such as `v1.0` and `latest` are conveniences, not immutable pins.

See [JSON report](json-report.md) and [Migration notes](migrations.md) for the
schema details and upgrade steps.
