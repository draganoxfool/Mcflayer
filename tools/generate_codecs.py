#!/usr/bin/env python3
"""Generate ahead-of-time Python codecs from a version's ``protocol.json``.

Examples:
    # Regenerate the checked-in 1.8.9 modules
    python tools/generate_codecs.py --version 1.8.9

    # Generate every vendored version into a temporary directory
    python tools/generate_codecs.py --version 1.20.4 --out /tmp/generated
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from pyflayer.data.loader import McData  # noqa: E402
from pyflayer.protocol.schema.generator import write_version  # noqa: E402

DEFAULT_OUT = ROOT / "src" / "pyflayer" / "protocol" / "generated"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="1.8.9", help="Minecraft version or data key")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    mc = McData.load(args.version)
    written = write_version(mc, args.out)
    for path in written:
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
