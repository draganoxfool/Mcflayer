"""Tests for the verified minecraft-data fetcher and its CLI."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import pytest

from pyflayer import data_cli
from pyflayer.data.fetch import (
    DataFetcher,
    DataLock,
    LockedFile,
    LockedVersion,
    load_lock,
    parse_lock,
)
from pyflayer.errors import DataError

REQUIRED = (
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


def _payloads(version: str = "9.9") -> dict[str, bytes]:
    return {name: f'{{"file":"{name}","version":"{version}"}}'.encode() for name in REQUIRED}


def _lock(
    payloads: dict[str, bytes] | None = None,
    *,
    key: str = "9.9",
    source: str = "https://example.invalid/data",
) -> DataLock:
    payloads = payloads or _payloads(key)
    files = {
        name: LockedFile(
            path=f"pc/{key}/{name}.json",
            sha256=hashlib.sha256(payload).hexdigest(),
            size=len(payload),
        )
        for name, payload in payloads.items()
    }
    version = LockedVersion(key=key, name=key, protocol=999, files=files)
    return DataLock(
        schema=1,
        commit="a" * 40,
        source=source,
        versions={key: version},
    )


def _bundled_dir(tmp_path: Path) -> Path:
    bundled = tmp_path / "bundled"
    (bundled / "pc" / "common").mkdir(parents=True)
    (bundled / "dataPaths.json").write_text('{"pc": {}}\n', encoding="utf-8")
    return bundled


def _fetcher(
    tmp_path: Path,
    payloads: dict[str, bytes],
    *,
    opener: Callable[[str], bytes] | None = None,
    monkeypatch: pytest.MonkeyPatch | None = None,
) -> DataFetcher:
    bundled = _bundled_dir(tmp_path)
    if monkeypatch is not None:
        monkeypatch.setattr("pyflayer.data.fetch.bundled_data_dir", lambda: bundled)
    lock = _lock(payloads)
    if opener is None:

        def opener(url: str) -> bytes:
            name = url.rsplit("/", 1)[-1].removesuffix(".json")
            return payloads[name]

    return DataFetcher(lock, cache_dir=tmp_path / "cache", opener=opener)


def test_parse_lock_rejects_bad_schema_and_unsafe_paths() -> None:
    raw = {
        "schema": 2,
        "commit": "a" * 40,
        "source": "https://example.invalid/data",
        "versions": {},
    }
    with pytest.raises(DataError):
        parse_lock(raw)

    raw["schema"] = 1
    files = {name: {"path": f"../{name}.json", "sha256": "0" * 64, "size": 1} for name in REQUIRED}
    raw["versions"] = {"9.9": {"name": "9.9", "protocol": 999, "files": files}}
    with pytest.raises(DataError):
        parse_lock(raw)


def test_load_bundled_lock_hashes_match_vendored_files() -> None:
    lock = load_lock()
    for key, version in lock.versions.items():
        directory = Path(__file__).parents[1] / "data" / "pc" / key
        if not directory.is_dir():
            continue
        for name, locked in version.files.items():
            payload = (directory / f"{name}.json").read_bytes()
            assert len(payload) == locked.size
            assert hashlib.sha256(payload).hexdigest() == locked.sha256


def test_fetch_writes_verified_files_and_updates_data_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    payloads = _payloads()
    fetcher = _fetcher(tmp_path, payloads, monkeypatch=monkeypatch)

    result = fetcher.fetch("9.9")

    assert result.downloaded == len(REQUIRED)
    assert result.reused == 0
    assert result.data_dir == tmp_path / "cache" / "minecraft-data" / ("a" * 12)
    for name, payload in payloads.items():
        assert (result.data_dir / "pc" / "9.9" / f"{name}.json").read_bytes() == payload
    paths = json.loads((result.data_dir / "dataPaths.json").read_text(encoding="utf-8"))
    assert paths["pc"]["9.9"]["protocol"] == "pc/9.9"

    again = fetcher.fetch("9.9")
    assert again.downloaded == 0
    assert again.reused == len(REQUIRED)
    assert [row.status for row in fetcher.list_versions()] == ["cached"]


def test_fetch_rejects_checksum_mismatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    payloads = _payloads()
    fetcher = _fetcher(
        tmp_path,
        payloads,
        opener=lambda url: b"x" * 47,
        monkeypatch=monkeypatch,
    )

    with pytest.raises(DataError, match="SHA-256"):
        fetcher.fetch("9.9")
    assert not (fetcher.target / "pc" / "9.9" / "protocol.json").exists()


def test_fetch_reports_unknown_version(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fetcher = _fetcher(tmp_path, _payloads(), monkeypatch=monkeypatch)
    with pytest.raises(DataError, match=r"not in versions\.lock"):
        fetcher.fetch("1.2.3")


def test_offline_download_failure_is_clear(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def offline(url: str) -> bytes:
        del url
        raise OSError("network unreachable")

    fetcher = _fetcher(tmp_path, _payloads(), opener=offline, monkeypatch=monkeypatch)
    with pytest.raises(DataError, match="cannot download"):
        fetcher.fetch("9.9")


def test_cli_list_and_fetch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    fetcher = _fetcher(tmp_path, _payloads(), monkeypatch=monkeypatch)

    assert data_cli.main(["fetch", "9.9"], fetcher=fetcher) == 0
    assert "9 downloaded" in capsys.readouterr().out

    assert data_cli.main(["list"], fetcher=fetcher) == 0
    output = capsys.readouterr().out
    assert "9.9" in output
    assert "cached" in output


def test_cli_requires_a_selection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fetcher = _fetcher(tmp_path, _payloads(), monkeypatch=monkeypatch)
    assert data_cli.main(["fetch"], fetcher=fetcher) == 2
