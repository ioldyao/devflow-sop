"""Module entry point: python3 -m devflow."""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

from . import MIN_PYTHON
from .cli import main


def _run() -> int:
    if sys.version_info < MIN_PYTHON:
        print(
            "devflow requires Python %d.%d or newer; running %d.%d"
            % (MIN_PYTHON[0], MIN_PYTHON[1], sys.version_info[0], sys.version_info[1]),
            file=sys.stderr,
        )
        return 2
    return main()


if __name__ == "__main__":
    raise SystemExit(_run())
