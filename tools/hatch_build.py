"""Hatch build hook: ship only the reference 1.8.9 dataset in the wheel.

The source tree keeps the 1.20.4 and 26.1 snapshots for tests and codec generation. The
published wheel bundles the Tier 1 dataset (plus common metadata and the version lock);
other versions are fetched on demand.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class WheelDataHook(BuildHookInterface):  # type: ignore[type-arg]
    """Stage the filtered ``_data`` tree for wheel builds."""

    PLUGIN_NAME = "wheel-data"
    _staged: Path | None = None

    def initialize(self, version: str, build_data: dict[str, Any]) -> None:
        del version
        root = Path(self.root)
        source = root / "data"
        staged = Path(tempfile.mkdtemp(prefix="mcflayer-wheel-data-"))
        (staged / "pc").mkdir()
        shutil.copytree(source / "pc" / "1.8", staged / "pc" / "1.8")
        shutil.copytree(source / "pc" / "common", staged / "pc" / "common")
        shutil.copy2(source / "LICENSE", staged / "LICENSE")
        shutil.copy2(source / "versions.lock", staged / "versions.lock")

        raw_paths = json.loads((source / "dataPaths.json").read_text(encoding="utf-8"))
        raw_paths["pc"] = {"1.8": raw_paths["pc"]["1.8"]}
        (staged / "dataPaths.json").write_text(
            json.dumps(raw_paths, indent=2) + "\n", encoding="utf-8"
        )

        build_data.setdefault("force_include", {})[str(staged)] = "pyflayer/_data"
        self._staged = staged

    def finalize(
        self, version: str, build_data: dict[str, Any], artifact_path: str
    ) -> None:
        del version, build_data, artifact_path
        staged: Path | None = getattr(self, "_staged", None)
        if staged is not None:
            shutil.rmtree(staged, ignore_errors=True)
