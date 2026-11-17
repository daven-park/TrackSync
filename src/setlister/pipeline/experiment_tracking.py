"""Metadata snapshots and evaluation guards, independent of tracking servers and ML libraries."""

from __future__ import annotations

import hashlib
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class InputSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: str
    source: str
    path: str
    sha256: str
    size: int


def snapshot_input(root: Path, source: Path, destination: Path, *, role: str) -> InputSnapshot:
    """Read only explicitly allowed metadata, keeping old content-addressed versions intact."""
    root = root.resolve()
    source = (source if source.is_absolute() else root / source).resolve()
    if (
        not role
        or not source.is_relative_to(root)
        or source.name.startswith(".env")
        or source.suffix.lower() not in {".csv", ".json", ".yaml", ".yml", ".md", ".txt"}
    ):
        raise ValueError(f"not an allowed metadata input: {source}")
    content = source.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    relative = Path(digest) / source.name
    target = destination / relative
    if target.exists():
        if target.read_bytes() != content:
            raise ValueError(f"snapshot integrity mismatch: {target}")
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return InputSnapshot(
        role=role,
        source=source.relative_to(root).as_posix(),
        path=relative.as_posix(),
        sha256=digest,
        size=len(content),
    )
