"""Score-free source grouping for a small locked pilot, not a precision certificate."""

import hashlib
from collections.abc import Collection, Sequence

from pydantic import BaseModel, ConfigDict, Field


class SourceProposal(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    video_id: str = Field(pattern=r"^[A-Za-z0-9_-]{11}$")
    performer_id: str = Field(min_length=1)
    channel_id: str = Field(min_length=1)
    hint_count: int = Field(ge=0)
    duration_seconds: float = Field(ge=80, allow_inf_nan=False)


def select_fresh_sources(
    proposals: Sequence[SourceProposal],
    excluded_video_ids: Collection[str],
    excluded_performer_ids: Collection[str],
    count: int = 2,
) -> tuple[SourceProposal, ...]:
    if isinstance(count, bool) or count < 1:
        raise ValueError("source count must be a positive integer")
    if len({row.video_id for row in proposals}) != len(proposals):
        raise ValueError("source video IDs must be unique")
    eligible = [
        row
        for row in proposals
        if row.hint_count >= 3
        and row.video_id not in excluded_video_ids
        and row.performer_id not in excluded_performer_ids
    ]
    eligible.sort(key=lambda row: hashlib.sha256(("57:" + row.video_id).encode()).hexdigest())
    selected: list[SourceProposal] = []
    performers: set[str] = set()
    channels: set[str] = set()
    for row in eligible:
        if row.performer_id in performers or row.channel_id in channels:
            continue
        selected.append(row)
        performers.add(row.performer_id)
        channels.add(row.channel_id)
        if len(selected) == count:
            return tuple(selected)
    raise ValueError("not enough fresh performer/channel groups")
