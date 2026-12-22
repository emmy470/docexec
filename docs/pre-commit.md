# pre-commit hook

The repository ships a `pre-commit` hook manifest. The hook checks the Markdown,
MDX, and reStructuredText files selected by pre-commit with the same CLI used
in CI.

## Install

Add the hook to `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/emmy470/docexec
    rev: v1.0.1
    hooks:
      - id: docexec
```

Then let pre-commit install and run the configured hooks in the usual way. Pin
`rev` to a release or commit; do not track a moving branch.

## Behavior

The hook declares `markdown`, `mdx`, and `rst` file types, passes changed
filenames to `docexec check`, and keeps hooks serial so command examples do not
race on shared files. A failing command block rejects the commit.

Because pre-commit passes explicit filenames, `paths` in `docexec.toml` does
not expand the selection for this hook. `ignore` rules still apply. To exclude
generated or third-party documents, use pre-commit's `exclude` setting or a
docexec `ignore` pattern.

The hook runs commands as the current user. It is not a sandbox; use
`skip-reason`, disposable environments, and synthetic fixtures for examples
that need infrastructure or secrets. See [Security boundary](security.md).
