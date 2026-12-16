# Link checking

`docexec links` is a separate, opt-in capability. It does not execute code
blocks and does not change the exit code, summary, or execution guarantees of
`docexec check`.

## Usage

Check local repository links without network access:

```shell
docexec links README.md docs
```

Remote `http` and `https` links are skipped by default. Enable them explicitly
and emit machine-readable output:

```shell
docexec links README.md docs --online --format json
```

Exit codes are `0` when no enabled link check fails, `1` when at least one link
fails, and `2` for configuration, path, decoding, or parsing errors. Remote
links skipped in offline mode do not fail the command.

## What is checked

Local Markdown/MDX links, reference-resolved links, autolinks, and image
targets are extracted outside fenced code blocks. For reStructuredText, the
checker extracts explicit target lines such as `.. _name:`, embedded URIs,
and `image`/`figure` directive targets while skipping `code` and `code-block`
content.

Limitations are deliberate and visible:

- Fragment-only links and anchor existence are not verified.
- Raw HTML anchors and arbitrary reStructuredText constructs are not parsed.
- Local targets must exist inside the repository root; directory targets are
  accepted.
- Local checks do not validate a link's fragment after a file name.

## Online checks and SSRF boundary

With `--online`, only `http` and `https` URLs are requested. URLs with embedded
credentials are rejected. Before every request, including redirects, the
checker resolves the hostname and rejects non-public addresses: private,
loopback, link-local, multicast, reserved, unspecified, and IPv4-mapped
private addresses. It follows a bounded redirect chain, uses `HEAD` first, and
retries with `GET` for `403`, `405`, or `501` responses.

`--allow-private-network` explicitly permits private-network targets for
controlled intranet documentation. It is off by default.

This guard is best-effort SSRF protection, not a network sandbox. DNS can
change between validation and connection (DNS rebinding), and an environment
proxy may have a different network view. Do not run online checks against
untrusted documents from a runner with access to sensitive internal services.
Use `--timeout` and `--jobs` to bound request time and concurrency.

## JSON output

`docexec links --format json` emits `schema_version: 1` with `summary`
(`ok`, `fail`, `skip`, `ignored_paths`, `duration_ms`), `ignored_paths`, and a
`links` array whose entries include `file`, `line`, `target`, `kind`, `status`,
`status_code`, and `message`.

The packaged schema is
[`links-v1.schema.json`](../src/docexec/schemas/links-v1.schema.json).
Configured ignore rules are reported in `ignored_paths`, not silently dropped.
See the [Security boundary](security.md) before enabling online checks in CI.
