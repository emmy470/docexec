# Ops documentation example

This example intentionally contains one stale command and one missing tool.
`docexec check` should report both instead of letting the documentation rot.

<!-- docexec: cwd examples/ops-docs; stdout-contains "deploying to staging" -->
```bash
python deploy.py --environment staging
```

The flag below was renamed; this block should fail.

<!-- docexec: cwd examples/ops-docs; assert-exit 0 -->
```bash
python deploy.py --target staging
```

A missing tool is caught without executing the block.

<!-- docexec: check-exists docexec-missing-deploy-tool -->
```bash
python deploy.py --environment prod
```

This command needs a real cluster, so the example skips it.

```bash
# docexec: skip
# docexec: skip-reason "requires a real cluster"
python deploy.py --environment prod
```
