"""Module entry point: ``python -m pyflayer``.

Examples:
    python -m pyflayer data list
    python -m pyflayer data fetch 1.20.4
    python -m pyflayer connect play.example.net --username Steve
"""

from __future__ import annotations

import argparse

from pyflayer.cli import main as connect_main
from pyflayer.data_cli import main as data_main

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    """Dispatch ``data`` and ``connect`` subcommands."""
    parser = argparse.ArgumentParser(
        prog="python -m pyflayer",
        description="mcflayer command line: join a server or manage minecraft-data",
    )
    parser.add_argument("command", choices=("data", "connect"), help="subcommand to run")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="arguments for the subcommand")
    args = parser.parse_args(argv)
    if args.command == "data":
        return data_main(args.args)
    return connect_main(args.args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
