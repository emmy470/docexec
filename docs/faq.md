# FAQ

## Does `docexec` run every fenced code block?

It executes blocks with a supported shell language tag (`bash`, `sh`, `shell`,
`console`, `python`, `powershell`, or `cmd`). Other languages are skipped.
Unannotated supported blocks run with the default expectation of exit code `0`.

## How do I exempt a command that needs a real cluster?

Add a skip directive before the block or in its first comment line:

```markdown
<!-- docexec: skip; skip-reason "requires the staging cluster" -->
```

The report keeps the block and the reason visible instead of silently dropping it.

## Can I require a secret without leaking it?

Declare `require-env` so the block is skipped when the variable is absent. When
present, only variables explicitly requested by that block are passed through.
Other host credentials remain outside the child environment.

## Is network access blocked?

Docexec does not inject proxy credentials and strips inherited proxy settings.
It cannot provide kernel-level network isolation, so blocks that need network
must declare `allow-network` and should use a disposable CI runner.

## What happens when a command times out?

The process tree is terminated, the block is marked as an execution error, and
the remaining blocks continue. Output is truncated to the final 8 KiB so reports
stay readable.

## Why did a Windows job skip a `bash` block?

Windows runners may not provide a usable Bash installation. Docexec reports the
skip reason instead of treating the missing interpreter as a documentation
failure. Use `powershell` or `cmd` blocks when the command is platform-specific.

## How is this different from `doctest`?

`doctest` evaluates Python interactive examples. Docexec checks command-line
documentation across shell languages and integrates the result into a CLI report
or GitHub pull request check.

## Does `docexec init` modify files?

No. Version 0.1 only prints suggested annotations. Review the suggestions and
apply them manually.

## Which documentation formats are supported?

Version 0.1 supports `.md` and `.mdx`. `.rst` support is planned for v0.2.
