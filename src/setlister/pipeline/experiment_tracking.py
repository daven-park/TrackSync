"""Metadata snapshots and evaluation guards, independent of tracking servers and ML libraries."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

type Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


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
        or source.name.lower().startswith(".env")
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


class DatasetRole(StrEnum):
    DEVELOPMENT = "development"
    CALIBRATION = "calibration"
    TEST = "test"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    REVIEWED = "reviewed"


class EvaluationSplit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    role: DatasetRole
    video_ids: list[str]
    review_status: ReviewStatus
    label_snapshot_sha256: Sha256
    review_evidence: str | None = None


class EvaluationProtocol(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    version: int = Field(gt=0)
    hypothesis: str
    distance: str
    window: float = Field(gt=0, allow_inf_nan=False)
    hop: float = Field(gt=0, allow_inf_nan=False)
    unit: str
    evaluation_config_sha256: Sha256
    calibration_reference: str
    splits: list[EvaluationSplit]


def validate_protocol(protocol: EvaluationProtocol) -> str:
    """Validate declared split/review references; this does not independently verify human review."""
    if not protocol.splits or not protocol.calibration_reference.strip():
        raise ValueError("protocol needs dataset splits and a calibration reference")
    seen_roles: set[DatasetRole] = set()
    seen_videos: set[str] = set()
    for split in protocol.splits:
        if split.role in seen_roles:
            raise ValueError(f"duplicate dataset role: {split.role}")
        if not split.video_ids or any(not video.strip() for video in split.video_ids):
            raise ValueError("a split needs non-empty video ids")
        videos = set(split.video_ids)
        if len(videos) != len(split.video_ids) or seen_videos.intersection(videos):
            raise ValueError("duplicate or overlapping evaluation video ids")
        if split.role == DatasetRole.TEST and split.review_status != ReviewStatus.REVIEWED:
            raise ValueError("test labels must be reviewed")
        if split.review_status == ReviewStatus.REVIEWED and (
            split.review_evidence is None or not split.review_evidence.strip()
        ):
            raise ValueError("reviewed labels need a review evidence reference")
        seen_roles.add(split.role)
        seen_videos.update(videos)
    canonical = json.dumps(
        protocol.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class QueryOutcome(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_song_id: str | None
    predicted_song_id: str
    accepted: bool


class ServiceMetrics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    total: int
    song_queries: int
    none_queries: int
    correct_accepted: int
    incorrect_accepted: int
    rejected: int
    accepted_precision: float | None
    correct_song_recall: float | None
    none_rejection: float | None


def service_metrics(outcomes: Sequence[QueryOutcome]) -> ServiceMetrics:
    """Count actual accepted queries, including wrong SONG guesses and accepted NONE queries."""
    total = len(outcomes)
    song_queries = sum(row.expected_song_id is not None for row in outcomes)
    none_queries = total - song_queries
    accepted = sum(row.accepted for row in outcomes)
    correct = sum(
        row.accepted and row.expected_song_id is not None and row.expected_song_id == row.predicted_song_id
        for row in outcomes
    )
    none_rejected = sum(row.expected_song_id is None and not row.accepted for row in outcomes)
    return ServiceMetrics(
        total=total,
        song_queries=song_queries,
        none_queries=none_queries,
        correct_accepted=correct,
        incorrect_accepted=accepted - correct,
        rejected=total - accepted,
        accepted_precision=correct / accepted if accepted else None,
        correct_song_recall=correct / song_queries if song_queries else None,
        none_rejection=none_rejected / none_queries if none_queries else None,
    )
