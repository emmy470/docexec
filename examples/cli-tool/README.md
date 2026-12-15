# CLI tool example

A synthetic command-line tool whose documented commands should stay working.

<!-- docexec: cwd examples/cli-tool; stdout-contains "usage: demo-cli" -->
```bash
python demo_cli.py --help
```

<!-- docexec: cwd examples/cli-tool; stdout-contains "Hello, Ada!" -->
```bash
python demo_cli.py Ada
```
