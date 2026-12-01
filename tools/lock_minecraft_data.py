#!/usr/bin/env python3
"""Regenerate ``data/versions.lock`` from a pinned minecraft-data commit.

The lock records the exact source path, size and SHA-256 for every file the loader
reads. For versions whose data is vendored under ``data/pc/<key>`` the tool also
checks that the local bytes match the pinned upstream bytes.

Examples:
    python tools/lock_minecraft_data.py 1.8 1.20.4 26.1 1.12.2
    python tools/lock_minecraft_data.py            # refresh versions already locked
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCK = DATA / "versions.lock"
COMMIT = "00cce56d0312a2d2d667a1a276e0a445fadc382c"
SOURCE = f"https://raw.githubusercontent.com/PrismarineJS/minecraft-data/{COMMIT}/data"

FILES = (
    "blockCollisionShapes",
    "biomes",
    "blocks",
    "effects",
    "entities",
    "foods",
    "items",
    "protocol",
    "version",
)


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "mcflayer-lock/1"})
    with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310 - fixed HTTPS host
        return response.read()


def load_json(raw: bytes, what: str) -> object:
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{what} is not valid JSON: {exc}") from exc


def read_existing() -> dict[str, object]:
    if not LOCK.exists():
        return {}
    raw = load_json(LOCK.read_bytes(), "versions.lock")
    if not isinstance(raw, dict):
        raise SystemExit("versions.lock must contain an object")
    versions = raw.get("versions")
    if not isinstance(versions, dict):
        return {}
    return {str(key): value for key, value in versions.items()}


def build_version(key: str, upstream_pc: dict[str, object]) -> dict[str, object]:
    mapping = upstream_pc.get(key)
    if not isinstance(mapping, dict):
        raise SystemExit(f"minecraft-data has no pc entry for {key!r}")
    files: dict[str, object] = {}
    version_name = key
    protocol = 0
    for file_key in FILES:
        relative = mapping.get(file_key)
        if not isinstance(relative, str):
            raise SystemExit(f"{key}: dataPaths has no {file_key!r} entry")
        url = f"{SOURCE}/{relative}/{file_key}.json"
        payload = fetch(url)
        local = DATA / "pc" / key / f"{file_key}.json"
        if local.exists():
            local_payload = local.read_bytes()
            if local_payload != payload:
                raise SystemExit(
                    f"{key}/{file_key}.json differs from pinned commit {COMMIT}; "
                    "refresh the vendored file before locking"
                )
        if file_key == "version":
            info = load_json(payload, f"{key}/version.json")
            if not isinstance(info, dict):
                raise SystemExit(f"{key}/version.json must contain an object")
            version_name = str(info.get("minecraftVersion", key))
            if key == "1.8":
                version_name = "1.8.9"
            raw_protocol = info.get("version")
            if not isinstance(raw_protocol, int):
                raise SystemExit(f"{key}/version.json has no integer protocol")
            protocol = raw_protocol
        files[file_key] = {
            "path": str(PurePosixPath(relative) / f"{file_key}.json"),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
        }
    print(f"  {key}: {version_name} protocol {protocol}, {len(files)} files")
    return {"name": version_name, "protocol": protocol, "files": files}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("versions", nargs="*", help="data keys to lock (default: existing entries)")
    args = parser.parse_args(argv)

    existing = read_existing()
    versions = args.versions or sorted(existing)
    if not versions:
        parser.error("pass at least one data key")

    upstream_raw = fetch(f"{SOURCE}/dataPaths.json")
    upstream = load_json(upstream_raw, "upstream dataPaths.json")
    if not isinstance(upstream, dict) or not isinstance(upstream.get("pc"), dict):
        raise SystemExit("upstream dataPaths.json has no pc map")
    upstream_pc = upstream["pc"]
    assert isinstance(upstream_pc, dict)

    locked = dict(existing)
    for key in versions:
        locked[key] = build_version(key, upstream_pc)

    document = {
        "schema": 1,
        "commit": COMMIT,
        "source": SOURCE,
        "versions": {key: locked[key] for key in sorted(locked)},
    }
    LOCK.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {LOCK.relative_to(ROOT)} ({len(locked)} versions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
