# Python library example

A synthetic library with a test suite and a one-line usage example.

<!-- docexec: cwd examples/python-lib; stderr-contains "OK" -->
```bash
python -m unittest discover -s tests -q
```

<!-- docexec: cwd examples/python-lib; stdout-contains "5" -->
```bash
python -c "from calc import add; print(add(2, 3))"
```
