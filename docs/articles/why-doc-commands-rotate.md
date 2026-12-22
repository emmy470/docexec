# Why documented commands quietly go stale

The most trusted sentence in a README is often some version of “copy the
command below and run it.” It is also one of the least tested. Code gets unit
tests, type checks, and CI; documentation gets a careful read and a hope that
the examples still match the current CLI.

That failure mode is rarely dramatic. A flag is renamed, a package changes its
installation path, or a command’s output changes, and the example becomes
slightly wrong. A new contributor runs it, gets an error, and spends ten
minutes deciding whether the problem is their environment or the docs. The
maintainer eventually discovers that the example has been stale for two
releases. The real problem is not carelessness. It is that the code and the
documentation are two sources of truth without an automatic link between them.

## Four ways a command goes stale

The interface can change: `mytool --output` becomes `mytool --out`, but the
README still shows the old spelling. Installation can change: a package name,
Python requirement, system dependency, or installer is updated, and the old
one-liner no longer works. Output can change: the command still runs, but its
help text or success message no longer matches the example. Finally, a hidden
environment dependency can make an example look universally runnable when it
actually needs a staging cluster, a local daemon, a token, or a tool that only
exists on the maintainer’s machine.

Normal CI catches some of these problems in code, but it usually does not run
README examples. When teams do add a smoke script, that script becomes another
copy of the instructions. The document and the test then drift independently.

## Treat a command block as a small contract

`docexec` takes a direct approach: extract fenced blocks with supported shell
language tags, run them, and check the result against annotations. A minimal
example is:

```text
# docexec: assert-exit 0
# docexec: stdout-contains "Usage:"
mytool --help
```

After `docexec check README.md docs/`, a failure points to the file and the
starting line of the block. The CLI uses three exit codes: `0` for all blocks
passing or being skipped, `1` for a failing block, and `2` for a path, parse, or
configuration error. Annotations can also be placed in an HTML comment before
the fence when the example itself should stay unchanged.

The initial scope is deliberately narrow: Markdown and MDX, a small set of
shell languages, and explicit expectations. The dangerous mistake in a
documentation runner is assuming that every runnable-looking command should
run automatically. Installers, deployment recipes, and database migrations do
not become safe merely because they appear in a README.

## Define the boundary before expanding coverage

Start with ten to twenty high-value, low-side-effect commands: version and
help checks, read-only smoke tests, or a check that an example project starts.
For commands that need a real cluster, a cloud account, interactive input, or
a long-running service, add `skip` and a clear `skip-reason`. The report keeps
the exemption visible instead of silently dropping the block.

Use `require-env` for required environment variables. If a variable is absent,
the block is skipped rather than failing nondeterministically in CI. For
network-dependent examples, `allow-network` declares the dependency and
suppresses the default `NO_PROXY=*` setting. It does not copy inherited proxy
values into the child. It is not a network switch, and it is not network
isolation. Docexec is a command runner, not a container or a kernel sandbox.
The operating system still applies the permissions of the user and the CI
runner.

That is why the GitHub Action belongs on a disposable runner with minimal
permissions. A practical workflow looks like this:

```yaml
name: docexec
on: pull_request

permissions:
  contents: read
  pull-requests: write

jobs:
  docs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: emmy470/docexec@v1.0.2
        with:
          paths: README.md,docs
          comment: true
          fail_on: fail
```

When a documented command breaks, the pull request gets a report with the
source location. If the team does not need a comment, remove
`pull-requests: write`, set `comment: false`, and keep the job summary.

## What it does and does not prove

Docexec answers a specific question: can these documented commands still run
and produce the expected result? It does not replace integration tests, and it
does not replace a security review. A command that exits successfully can
still have side effects. A block that was skipped because it needs a real
cluster has not been verified. Mixing those outcomes without saying so makes
CI look more complete than it is.

The first cross-project validation used the synthetic examples in
promptbarrier. The check passed and the action produced a pull-request
comment. That was an author-initiated integration pull request, still awaiting
the maintainer’s decision; it is not an external user case study. Early
open-source claims should describe what happened, not turn one successful
experiment into a community consensus.

Documentation is not a static asset as long as software keeps shipping. Adding
command blocks to CI will not make every example correct forever, but it can
make “I copied the command and it failed” visible before merge. For a
maintainer, that is a much cheaper place to find the problem.
