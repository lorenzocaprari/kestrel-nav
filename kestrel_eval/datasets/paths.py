"""Resolve the on-disk dataset cache. Nothing here is committed."""

from __future__ import annotations

import os
from pathlib import Path


def resolve_data_dir(override: Path | None = None) -> Path:
    """Return the dataset root.

    ``override`` wins, then ``$KESTREL_DATA_DIR``, then ``~/kestrel-data``.
    """
    if override is not None:
        return Path(override).expanduser().resolve()
    env = os.environ.get("KESTREL_DATA_DIR")
    if env:
        return Path(env).expanduser().resolve()
    return (Path.home() / "kestrel-data").resolve()


def archives_dir(data_dir: Path) -> Path:
    return data_dir / "archives"


def sequence_dir(data_dir: Path, sequence: str) -> Path:
    return data_dir / "sequences" / sequence
