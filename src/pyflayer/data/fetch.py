"""Verified, on-demand minecraft-data fetching.

The wheel ships the 1.8.9 data so the Quick Start works offline. Other versions are
downloaded from the minecraft-data commit pinned in ``data/versions.lock`` and stored
in a commit-specific cache directory. Every downloaded file is checked against its
recorded SHA-256 and size before it becomes visible to the loader.

The fetch path is deliberately narrow:

* the source URL is fixed by the lockfile and must be HTTPS;
* only versions present in the lockfile can be fetched;
* payloads are written atomically after verification;
* downloaded JSON is data, never imported or executed.

Examples:
    >>> from pyflayer.data.fetch import DataFetcher
    >>> fetcher = DataFetcher.from_default()
    >>> result = fetcher.fetch("1.20.4")  # doctest: +SKIP
    >>> result.data_dir  # doctest: +SKIP
    PosixPath('.../minecraft-data/00cce56d0312')
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import shutil
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import cast

from pyflayer.data.paths import bundled_data_dir, default_cache_dir
from pyflayer.data.versions import version_key
from pyflayer.errors import DataError

__all__ = [
    "DataFetcher",
    "DataLock",
    "FetchResult",
    "LockedFile",
    "LockedVersion",
    "VersionStatus",
    "load_lock",
    "parse_lock",
]

#: Files the loader reads for a version. A lock entry must cover all of them.
REQUIRED_DATA_FILES = frozenset(
    {
        "blockCollisionShapes",
        "biomes",
        "blocks",
        "effects",
        "entities",
        "foods",
        "items",
        "protocol",
        "version",
    }
)

_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_USER_AGENT = "mcflayer-data-fetcher/1"


@dataclass(frozen=True, slots=True)
class LockedFile:
    """One immutable file in a lock entry."""

    path: str
    sha256: str
    size: int


@dataclass(frozen=True, slots=True)
class LockedVersion:
    """A version whose files and checksums are recorded in the lockfile."""

    key: str
    name: str
    protocol: int
    files: Mapping[str, LockedFile]

    def __post_init__(self) -> None:
        missing = sorted(REQUIRED_DATA_FILES.difference(self.files))
        if missing:
            raise DataError(
                "versions.lock entry is missing required files",
                version=self.key,
                missing=missing,
            )


@dataclass(frozen=True, slots=True)
class DataLock:
    """Parsed ``data/versions.lock``."""

    schema: int
    commit: str
    source: str
    versions: Mapping[str, LockedVersion]
    generated: str = ""

    def __post_init__(self) -> None:
        if self.schema != 1:
            raise DataError("unsupported versions.lock schema", schema=self.schema)
        if not _COMMIT_RE.match(self.commit):
            raise DataError(
                "versions.lock commit must be a 40-character git hash", commit=self.commit
            )
        if not self.source.startswith("https://"):
            raise DataError("versions.lock source must be HTTPS", source=self.source)
        if not self.versions:
            raise DataError("versions.lock has no versions")


@dataclass(frozen=True, slots=True)
class FetchResult:
    """Outcome of fetching one version."""

    version: str
    data_dir: Path
    downloaded: int
    reused: int
    bundled: bool = False


@dataclass(frozen=True, slots=True)
class VersionStatus:
    """One row for ``python -m pyflayer data list``."""

    key: str
    name: str
    protocol: int
    tier: int | None
    status: str
    path: Path | None = None


def _object(value: object, what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise DataError(f"{what} must be a JSON object")
    return {str(key): item for key, item in value.items()}


def _required_str(value: object, what: str) -> str:
    if not isinstance(value, str) or not value:
        raise DataError(f"{what} must be a non-empty string")
    return value


def _required_int(value: object, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise DataError(f"{what} must be an integer")
    return value


def _parse_file(key: str, value: object) -> LockedFile:
    entry = _object(value, f"file {key!r}")
    path = _required_str(entry.get("path"), f"file {key!r} path")
    if path.startswith("/") or ".." in PurePosixPath(path).parts or "\\" in path:
        raise DataError("lockfile contains an unsafe path", file=key, path=path)
    digest = _required_str(entry.get("sha256"), f"file {key!r} sha256")
    if not _SHA256_RE.match(digest):
        raise DataError("file sha256 must be 64 lowercase hex characters", file=key)
    size = _required_int(entry.get("size"), f"file {key!r} size")
    if size < 0:
        raise DataError("file size cannot be negative", file=key)
    return LockedFile(path=path, sha256=digest, size=size)


def _parse_version(key: str, value: object) -> LockedVersion:
    entry = _object(value, f"version {key!r}")
    name = _required_str(entry.get("name"), f"version {key!r} name")
    protocol = _required_int(entry.get("protocol"), f"version {key!r} protocol")
    raw_files = _object(entry.get("files"), f"version {key!r} files")
    files = {
        file_key: _parse_file(file_key, file_value) for file_key, file_value in raw_files.items()
    }
    return LockedVersion(key=key, name=name, protocol=protocol, files=files)


def parse_lock(raw: object) -> DataLock:
    """Parse and validate a decoded ``versions.lock`` document."""
    entry = _object(raw, "versions.lock")
    schema = _required_int(entry.get("schema"), "versions.lock schema")
    commit = _required_str(entry.get("commit"), "versions.lock commit")
    source = _required_str(entry.get("source"), "versions.lock source").rstrip("/")
    generated = entry.get("generated")
    raw_versions = _object(entry.get("versions"), "versions.lock versions")
    versions = {key: _parse_version(key, value) for key, value in raw_versions.items()}
    return DataLock(
        schema=schema,
        commit=commit,
        source=source,
        versions=versions,
        generated=generated if isinstance(generated, str) else "",
    )


def load_lock(path: Path | None = None) -> DataLock:
    """Load the lockfile from an explicit path or the bundled data directory."""
    lock_path = path or (bundled_data_dir() / "versions.lock")
    try:
        raw = json.loads(lock_path.read_bytes())
    except OSError as exc:
        raise DataError("cannot read versions.lock", path=str(lock_path), reason=str(exc)) from exc
    except json.JSONDecodeError as exc:
        raise DataError("versions.lock is not valid JSON", path=str(lock_path)) from exc
    return parse_lock(raw)


def _https_get(url: str, *, timeout: float = 60.0) -> bytes:
    if not url.startswith("https://"):
        raise DataError("refusing a non-HTTPS data URL", url=url)
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            final_url = response.geturl()
            if not final_url.startswith("https://"):
                raise DataError("data download redirected away from HTTPS", url=final_url)
            return cast(bytes, response.read())
    except DataError:
        raise
    except (OSError, urllib.error.URLError) as exc:
        raise DataError(
            "cannot download minecraft-data; check your connection or use a populated cache",
            url=url,
            reason=str(exc),
        ) from exc


class DataFetcher:
    """Fetch and verify locked minecraft-data versions.

    Args:
        lock: Parsed lockfile.
        cache_dir: Base cache directory; a commit-specific child is used.
        data_dir: Explicit install directory instead of the cache.
        opener: Injectable ``url -> bytes`` function for tests. The default only allows HTTPS.
        timeout: Per-request timeout in seconds for the default opener.
    """

    def __init__(
        self,
        lock: DataLock,
        *,
        cache_dir: Path | None = None,
        data_dir: Path | None = None,
        opener: Callable[[str], bytes] | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.lock = lock
        self.bundled_dir = bundled_data_dir()
        if data_dir is not None:
            self.target = Path(data_dir).expanduser()
        else:
            base = Path(cache_dir).expanduser() if cache_dir is not None else default_cache_dir()
            self.target = base / "minecraft-data" / lock.commit[:12]
        self._opener = opener or (lambda url: _https_get(url, timeout=timeout))

    @classmethod
    def from_default(
        cls,
        *,
        lock_path: Path | None = None,
        cache_dir: Path | None = None,
        data_dir: Path | None = None,
    ) -> DataFetcher:
        """Build a fetcher from the packaged lockfile."""
        return cls(
            load_lock(lock_path),
            cache_dir=cache_dir,
            data_dir=data_dir,
        )

    # ------------------------------------------------------------------ public API
    def fetch(self, version: str | int) -> FetchResult:
        """Ensure one version is installed and return its data directory.

        Raises:
            DataError: The version is absent from the lockfile, a download fails, or a
                checksum does not match.
            UnsupportedVersion: The version string cannot be resolved.
        """
        key = version_key(version)
        locked = self.lock.versions.get(key)
        if locked is None:
            raise DataError(
                "version is not in versions.lock; only pinned versions can be fetched",
                version=key,
                available=sorted(self.lock.versions),
            )
        bundled = self._bundled_version(key)
        if bundled is not None and self.target.resolve() != self.bundled_dir.resolve():
            return FetchResult(
                version=locked.name, data_dir=bundled, downloaded=0, reused=0, bundled=True
            )
        self._seed_target()
        downloaded = 0
        reused = 0
        for file_key, locked_file in locked.files.items():
            changed = self._ensure_file(file_key, locked_file)
            if changed:
                downloaded += 1
            else:
                reused += 1
        self._update_data_paths(key, locked)
        return FetchResult(
            version=locked.name, data_dir=self.target, downloaded=downloaded, reused=reused
        )

    def fetch_all(self) -> list[FetchResult]:
        """Fetch every version pinned in the lockfile."""
        return [self.fetch(key) for key in self.lock.versions]

    def list_versions(self) -> list[VersionStatus]:
        """Describe every locked version and whether it is bundled/cached."""
        rows: list[VersionStatus] = []
        for key in sorted(self.lock.versions):
            locked = self.lock.versions[key]
            bundled = self._bundled_version(key)
            if bundled is not None:
                status = "bundled"
                path: Path | None = bundled
            elif self._files_present(locked):
                status = "cached"
                path = self.target
            else:
                status = "missing"
                path = None
            rows.append(
                VersionStatus(
                    key=key,
                    name=locked.name,
                    protocol=locked.protocol,
                    tier=None,
                    status=status,
                    path=path,
                )
            )
        return rows

    # ------------------------------------------------------------------ internals
    def _bundled_version(self, key: str) -> Path | None:
        directory = self.bundled_dir / "pc" / key
        if not directory.is_dir():
            return None
        if not all((directory / f"{name}.json").is_file() for name in REQUIRED_DATA_FILES):
            return None
        return self.bundled_dir

    def _seed_target(self) -> None:
        """Make a new cache root a complete data directory, including common files."""
        target = self.target
        if (target / "dataPaths.json").is_file():
            return
        if target.resolve() == self.bundled_dir.resolve():
            return
        target.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copytree(
                self.bundled_dir,
                target,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"),
            )
        except OSError as exc:
            raise DataError(
                "cannot initialize the data cache", path=str(target), reason=str(exc)
            ) from exc
        if not (target / "dataPaths.json").is_file():
            raise DataError("bundled data has no dataPaths.json", path=str(self.bundled_dir))

    def _ensure_file(self, file_key: str, locked: LockedFile) -> bool:
        destination = self.target / locked.path
        if self._matches(destination, locked):
            return False
        url = f"{self.lock.source}/{locked.path}"
        try:
            payload = self._opener(url)
        except DataError:
            raise
        except OSError as exc:
            raise DataError(
                "cannot download minecraft-data file",
                version=file_key,
                url=url,
                reason=str(exc),
            ) from exc
        self._verify_payload(payload, locked, file_key=file_key, url=url)
        self._write_atomic(destination, payload)
        return True

    @staticmethod
    def _matches(path: Path, locked: LockedFile) -> bool:
        try:
            if path.stat().st_size != locked.size:
                return False
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            return False
        return hmac.compare_digest(digest, locked.sha256)

    def _files_present(self, locked: LockedVersion) -> bool:
        return all(self._matches(self.target / item.path, item) for item in locked.files.values())

    @staticmethod
    def _verify_payload(payload: bytes, locked: LockedFile, *, file_key: str, url: str) -> None:
        if len(payload) != locked.size:
            raise DataError(
                "downloaded file has the wrong size",
                file=file_key,
                url=url,
                expected=locked.size,
                actual=len(payload),
            )
        digest = hashlib.sha256(payload).hexdigest()
        if not hmac.compare_digest(digest, locked.sha256):
            raise DataError(
                "downloaded file failed its SHA-256 check",
                file=file_key,
                url=url,
                expected=locked.sha256,
                actual=digest,
            )

    @staticmethod
    def _write_atomic(path: Path, payload: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        try:
            temporary.write_bytes(payload)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def _update_data_paths(self, key: str, locked: LockedVersion) -> None:
        path = self.target / "dataPaths.json"
        try:
            raw = json.loads(path.read_bytes())
        except OSError as exc:
            raise DataError("cannot read cache dataPaths.json", path=str(path)) from exc
        except json.JSONDecodeError as exc:
            raise DataError("cache dataPaths.json is invalid", path=str(path)) from exc
        root = _object(raw, "dataPaths.json")
        pc = _object(root.get("pc", {}), "dataPaths.json pc")
        entry: dict[str, str] = {}
        for file_key, locked_file in locked.files.items():
            entry[file_key] = str(PurePosixPath(locked_file.path).parent)
        pc[key] = entry
        root["pc"] = pc
        payload = (json.dumps(root, indent=2, sort_keys=True) + "\n").encode()
        self._write_atomic(path, payload)
