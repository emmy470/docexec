"""Synthetic deployment command used by the docexec examples."""

from __future__ import annotations

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(prog="deploy")
    parser.add_argument("--environment", choices=["staging", "prod"], required=True)
    args = parser.parse_args()
    print(f"deploying to {args.environment}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
