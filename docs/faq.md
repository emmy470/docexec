# FAQ

## Does `docexec` run every fenced code block?

It executes blocks with a supported language tag (`bash`, `sh`, `shell`,
`console`, `python`, `powershell`, `pwsh`, `cmd`, or `bat`). Python blocks run
through the selected Python interpreter. Other languages are skipped.
Unannotated supported blocks run with the default expectation of exit code `0`.

## How do I exempt a command that needs a real cluster?

Add a skip directive before the block or in its first comment line:

```markdown
<!-- docexec: skip; skip-reason "requires the staging cluster" -->
```

The report keeps the block and the reason visible instead of silently dropping it.
For a known assertion failure that must be accepted temporarily, use an explicit
baseline with a recorded reason; execution errors are never accepted and stale
entries fail the default check. `docexec links` is a separate opt-in command:
it checks local links by default, skips remote links unless `--online` is
passed, and does not change the `check` report or exit-code contract. See
[Failure baselines](baseline.md) and [Link checking](links.md).

## Can I require a secret without leaking it?

Declare `require-env` so the block is skipped when the variable is absent. When
present, the variable is passed through explicitly. This is not a secret
vault: the child process can read the value, and command output may expose it
unless you keep it out of the command and assertions.

By default, `GITHUB_TOKEN`, `GITHUB_ENV`, `GITHUB_OUTPUT`, `GITHUB_PATH`, and
`GITHUB_STEP_SUMMARY` are excluded from the child environment.
`require-env` can explicitly re-enable one for a trusted direct-CLI example.
The GitHub Action still withholds those five variables from its check
subprocess regardless of directives.

## Is network access blocked?

No. `allow-network` is a declaration, not a switch: it suppresses the default
`NO_PROXY=*` setting. It does not copy inherited proxy values into the child
unless you explicitly require them. Docexec cannot provide kernel-level
network isolation, so a block can open sockets even without the directive. Use
a disposable CI runner or an external sandbox for untrusted documents.

## Can a documented command modify files?

Yes. Docexec sets the default working directory to the repository root and
keeps a `cwd` directive inside that root, but it does not sandbox the process.
The command can read or write anywhere the current user can. Run write-heavy
or installation commands only on a disposable runner, and use
[`skip` and `skip-reason`](security.md) for examples that need a real
environment.

## What happens when a command times out?

The process tree is terminated, the block is marked as an execution error, and
the remaining blocks continue. Output is truncated to the final 8 KiB so reports
stay readable.

## Why did a Windows job skip a `bash` block?

Windows runners may not provide a usable Bash installation. Docexec reports the
skip reason instead of treating the missing interpreter as a documentation
failure. Use `powershell` or `cmd` blocks when the command is platform-specific.

## Does `docexec init` modify files?

No. The current version only prints suggested annotations. Review the suggestions and
apply them manually.

## How is this different from `doctest`, and which files are supported?

`doctest` evaluates Python interactive examples. Docexec checks command-line
documentation across shell languages and integrates the result into a CLI report
or GitHub pull request check. The current version supports `.md`, `.mdx`, and `.rst`;
RST uses `code` or `code-block` directives. The optional `docexec.toml`
contract is documented in [Configuration](configuration.md).

## Do standalone programs need Python or a code signature?

Launching the standalone program and running shell blocks does not require a
Python installation. `python` blocks still need `python3` or `python` on
`PATH`. The artifacts are unsigned, so Windows SmartScreen or macOS Gatekeeper
may warn about or block them. Verify the release archive against `SHA256SUMS`
and `manifest.json`, and verify its GitHub keyless build provenance attestation
with `gh attestation verify`; see [Standalone programs](standalone.md). A
checksum is integrity evidence, not an operating-system signature.

For the complete execution boundary, see [Security](security.md).
