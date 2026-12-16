# Issue triage

Issues are useful when they are reproducible. Use the repository Issue Forms
instead of a blank issue; the forms collect the minimum evidence needed to
turn a report into a test.

## Before opening an issue

- Reproduce with a synthetic Markdown snippet and a minimal command.
- State the docexec version, operating system, architecture, and shell.
- Remove tokens, internal hosts, customer data, and private logs.
- Check the [FAQ](faq.md) and [Security boundary](security.md).
- For a vulnerability, use GitHub's private security advisory instead of a
  public issue.

## Severity

| Level | Meaning | Target response | Target resolution |
| --- | --- | --- | --- |
| P0 | Credential exposure, dangerous execution with high impact, or an unusable release artifact | Acknowledge within 24 hours | Patch or workaround within 72 hours |
| P1 | Common false result, blocked platform, or broken core CLI | Acknowledge within 3 business days | Next patch/minor release |
| P2 | Single-scenario output, documentation, or usability issue | Triage within 7 business days | Next iteration or a documented decision |

These are targets for a small maintainer team, not contractual SLAs. If a
target cannot be met, the reason must be recorded in the project progress
notes.

## Required evidence

### Bugs

- docexec and Python versions.
- OS, architecture, and interpreter (`bash`, PowerShell, or `cmd`).
- The smallest Markdown fence and annotation set that reproduces the result.
- Expected exit/output and actual exit/output.
- The redacted report tail and whether the command has side effects.

### Documentation drift

- File and line number of the block.
- The documented command and the actual command/flag.
- Expected and actual output.
- Whether a synthetic fixture can reproduce it.

### Features

- The user problem, not only a preferred implementation.
- Who needs it and which platform/CI channel is affected.
- Proposed annotation/config surface and backwards-compatibility impact.
- A test plan and an explicit statement of what is out of scope.

## Lifecycle

1. Incomplete reports receive `needs-repro`; maintainers do not guess a
   reproduction.
2. A reproducible report receives `accepted` with acceptance criteria and
   affected platforms.
3. A fix includes a regression test, a synthetic fixture when relevant, and a
   `CHANGELOG.md` entry for user-visible changes.
4. The issue closes with a commit or release link.
5. A report that cannot be reproduced or is out of scope closes with a reason;
   it is not silently ignored.

## Drift checks

The repository uses two complementary checks:

- `docexec check` executes synthetic documentation commands on every relevant
  PR.
- Contract tests compare README command names, versions, links, and security
  wording with the implementation.

A passing command is not proof that it is safe. The CI runner remains the
isolation boundary; see [Security boundary](security.md).
