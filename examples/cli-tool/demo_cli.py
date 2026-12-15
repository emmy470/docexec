"""Synthetic CLI used by the docexec examples."""

from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="demo-cli",
        description="Synthetic command used to demonstrate docexec.",
    )
    parser.add_argument("name", nargs="?", default="world")
    args = parser.parse_args()
    print(f"Hello, {args.name}!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
