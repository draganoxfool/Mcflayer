"""``python -m pyflayer data``: list and fetch pinned minecraft-data versions."""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from pyflayer.data.fetch import DataFetcher, VersionStatus
from pyflayer.errors import PyFlayerError
from pyflayer.versions.tiers import tier_for

__all__ = ["main"]


def _add_location_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--cache-dir",
        type=Path,
        help="base cache directory (default: PYFLAYER_CACHE_DIR or the platform cache)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="install into this data directory instead of the commit cache",
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m pyflayer data",
        description="List or fetch the minecraft-data versions pinned in versions.lock",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch = subparsers.add_parser("fetch", help="download and verify one or more versions")
    fetch.add_argument("versions", nargs="*", help="versions such as 1.20.4 or 1.8.9")
    fetch.add_argument("--all", action="store_true", help="fetch every version in the lockfile")
    _add_location_options(fetch)

    listing = subparsers.add_parser("list", help="show locked versions and cache status")
    _add_location_options(listing)
    return parser


def _status_line(row: VersionStatus) -> str:
    tier = f"T{row.tier}" if row.tier is not None else "-"
    location = str(row.path) if row.path is not None else ""
    return f"{row.name:<10} {row.protocol:>8} {tier:>4} {row.status:<8} {location}".rstrip()


def _print_listing(rows: list[VersionStatus]) -> None:
    print(f"{'VERSION':<10} {'PROTOCOL':>8} {'TIER':>4} {'STATUS':<8} LOCATION")
    for row in rows:
        print(_status_line(row))


def main(
    argv: list[str] | None = None,
    *,
    fetcher: DataFetcher | None = None,
) -> int:
    """CLI entry point; returns a process exit code."""
    args = _parser().parse_args(argv)
    if fetcher is None:
        fetcher = DataFetcher.from_default(
            cache_dir=args.cache_dir,
            data_dir=args.data_dir,
        )
    try:
        if args.command == "list":
            rows = [replace(row, tier=tier_for(row.key)) for row in fetcher.list_versions()]
            _print_listing(rows)
            return 0

        if args.all and args.versions:
            print("error: pass versions or --all, not both", file=sys.stderr)
            return 2
        if not args.all and not args.versions:
            print("error: pass at least one version or --all", file=sys.stderr)
            return 2
        results = fetcher.fetch_all() if args.all else [fetcher.fetch(v) for v in args.versions]
        for result in results:
            if result.bundled:
                print(f"{result.version}: bundled at {result.data_dir}")
            else:
                print(
                    f"{result.version}: {result.downloaded} downloaded, "
                    f"{result.reused} reused -> {result.data_dir}"
                )
        fetched = [result for result in results if not result.bundled]
        if fetched:
            print(f"use it with PYFLAYER_DATA_DIR={fetched[0].data_dir}")
        return 0
    except (PyFlayerError, OSError) as exc:
        print(f"data error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
