# Security boundary

`docexec` treats fenced commands in documentation as executable code. That is
the point of the tool, and it is also the first security assumption: a command
block is not a harmless snippet. Only run it on documents and branches you
would trust in a local shell or CI job.

## What docexec does

- It selects an interpreter from the block language and runs the block as a
  real child process.
- It reads commands from Markdown, MDX, and RST, reports the source file and
  fence/directive line, and applies assertions to the exit code and captured
  output.
- It starts the process with a reduced environment. The baseline allowlist is
  `PATH`, `HOME`, `LANG`, `LC_ALL`, `CI`, `GITHUB_*`, `RUNNER_*`, and the
  Windows runtime variables needed to start a process. Five GitHub variables
  are always excluded by default: `GITHUB_TOKEN`, `GITHUB_ENV`,
  `GITHUB_OUTPUT`, `GITHUB_PATH`, and `GITHUB_STEP_SUMMARY`. `require-env`
  adds explicitly named variables back from the parent environment, including
  those five when a trusted example really needs one.
- By default it omits `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, and
  `NO_PROXY`, then sets `NO_PROXY=*`. This only affects the child environment.
  It is not a firewall.
- It terminates the process tree after the configured timeout and truncates
  captured stdout and stderr to the last 8 KiB. Truncation reduces report
  noise; it is not redaction.

The allowlist is not a credential boundary by itself. Other `GITHUB_*` and
`RUNNER_*` runtime variables are still inherited, and `require-env` can pass
any explicitly named variable. Use it deliberately, keep secrets out of
commands and assertions, and rely on the CI platform's log masking only as an
additional safeguard, not as a guarantee. The GitHub Action additionally
removes the five excluded variables before starting its check subprocess.

## What docexec does not do

Docexec does not provide:

- a container, virtual machine, kernel sandbox, or filesystem jail;
- network isolation or a socket allowlist;
- user, capability, or privilege separation;
- automatic secret redaction;
- a guarantee that a passing command is safe or idempotent.

A block can read or write files under the current user's permissions, start
background processes, install packages, call external services, or change the
working tree. A `cwd` directive keeps its resolved path inside the repository
root, but it does not restrict what the command itself can access. The
`allow-network` directive does not grant network access and does not copy
inherited proxy variables into the child; it only suppresses the default
`NO_PROXY=*` setting. Proxy values can be passed only by explicitly requiring
them. The command can still open sockets without the directive.

## Recommended use

- Run checks in a disposable CI runner, especially for pull requests and
  third-party repositories.
- Start with read-only commands such as `--help`, version checks, and
  `check-exists`. Add mutating examples only after reviewing their side
  effects.
- Mark examples that require a cluster, cloud account, local daemon, or
  interactive input with `skip` plus a clear `skip-reason`.
- Keep credentials out of command text and assertions. If a block needs a
  variable, use `require-env NAME`; do not echo the value.
- Use mocks or small synthetic fixtures for network-dependent examples. If a
  real network call is unavoidable, use `allow-network` and the smallest
  possible token scope.
- Do not run a fork pull request with repository secrets. Use the default
  `pull_request` event, which does not expose repository secrets to fork code,
  and grant only the permissions the workflow needs.
- Treat a documentation change like a code change. Review new commands,
  especially installers, shell pipelines, and commands that write files.

## Baselines and ignore rules

A baseline is an explicit allowlist for known assertion failures. It cannot
suppress an execution error, invalid configuration, or parsing failure, and
stale entries are reported and fail the default check. Review baseline changes
like code changes; an accepted failure is still a broken documented command.

Configured `ignore` patterns exclude documents from discovery and are shown in
the report under `ignored_paths`. Do not use ignore rules to conceal failures
without recording and reviewing why the path is outside the check.

## GitHub Actions notes

The composite action runs a Python entry point in the workflow job and installs
the package before the check. It does not depend on Bash or the `gh` CLI. The
job's runner is the isolation boundary; docexec is only the command runner.
For pull requests:

```yaml
permissions:
  contents: read
  pull-requests: write
```

`pull-requests: write` is needed only when `comment: true`. If you do not need
the comment, remove that permission and set `comment: false`. Avoid
`pull_request_target` for untrusted code unless you have separately designed a
secure checkout and command boundary.

The Action creates or updates one marker comment through the GitHub REST API.
It only updates a marker comment authored by `github-actions[bot]`. A read-only
fork token or an API failure produces a warning, not a different documentation
result. The report remains in the job summary and `report_path` output. The
Action removes `GITHUB_TOKEN` before starting the documentation check, so the
comment credential is not part of the command runner's environment.

A pull-request report comment is visible to the repository's readers. Captured
stdout and stderr can contain secrets even when the command does not echo them
intentionally. Keep credentials out of examples and rely on a disposable
runner rather than log masking alone.

## CI integration boundaries

- The GitLab template runs the released image with a Docker-capable runner.
  The GitLab runner, image registry, and repository permissions remain the
  outer security boundary.
- The pre-commit hook executes the same command runner with the developer's
  current permissions. A local commit is not a disposable CI runner.
- The OCI image runs as UID/GID `10001` and includes Bash, Git, Python, and CA
  certificates. It does not disable networking, make the root filesystem
  read-only, drop capabilities, or apply a seccomp profile. Callers must add
  those controls when their threat model requires them.
- A bind-mounted repository is still writable wherever the container user has
  permission. Mapping the caller's UID is a usability control, not sandboxing.

## Link checking

`docexec links` is separate from the command runner. Local checks read
repository files; remote requests occur only with explicit `--online`.
Online checks reject credentials in URLs and, by default, resolve every host
(including redirects) and refuse private, loopback, link-local, multicast,
reserved, unspecified, and IPv4-mapped private addresses. The explicit
`--allow-private-network` option disables that address check for controlled
intranet docs.

This is a best-effort SSRF guard, not a network sandbox: DNS can change between
validation and connection, and proxies can have a different network view. Do
not enable online checks for untrusted documents in a runner that can reach
sensitive internal services.

## Standalone artifacts

The Windows, Linux, and macOS standalone archives bundle a Python runtime and
docexec's dependencies, but they do not change the command-execution boundary.
A documented command still runs as a child process with the current user's
permissions.

The artifacts are unsigned. Windows Authenticode, Apple Developer ID, and
Apple notarization are not available for these builds, so SmartScreen or
Gatekeeper may warn about or block an archive. A release download is not
automatically trusted by the operating system.

Use the release `SHA256SUMS` and `manifest.json` to verify the archive and its
build metadata before extraction. Release assets also carry GitHub keyless
build provenance attestations; verify a downloaded file with
`gh attestation verify <file> --repo emmy470/docexec`. A checksum obtained from
the same untrusted channel is still not a signature; use PyPI (which publishes
PEP 740 provenance through trusted publishing) or build from source when a
trusted upgrade path is required.

## Reporting a security issue

Do not include secrets or exploit details in a public issue. Use GitHub's
private vulnerability reporting for
[`emmy470/docexec`](https://github.com/emmy470/docexec/security/advisories/new)
if it is available; otherwise contact the maintainer through the repository
profile before opening a public report. The repository policy is recorded in
[`.github/SECURITY.md`](../.github/SECURITY.md).
