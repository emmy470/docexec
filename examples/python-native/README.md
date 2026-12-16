# Native Python example

This synthetic example verifies that a `python` fence is executed by the
selected Python interpreter instead of through a shell.

```python
import sys

print(sys.version_info.major)
```

<!-- docexec: stdout-contains "3" -->
```python
import sys

print(sys.version_info.major)
```
