"""Explicit public timestamps are sampling hints, never independently listened labels."""

import math
import re
import unicodedata
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry


class TimelineCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    start: float
    end: float
    title: str
    candidate_song_id: str


def _normalized(value: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def timeline_candidates(
    video_id: str, text: str, duration: float, catalog: Sequence[CatalogEntry]
) -> tuple[TimelineCandidate, ...]:
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("timeline duration must be finite and positive")
    stamps: list[tuple[float, str]] = []
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(?:[-•]\s*)?(\d{1,3}:\d{2}(?::\d{2})?)\s+(.+?)\s*", line)
        if match is None:
            continue
        parts = [int(part) for part in match[1].split(":")]
        if parts[-1] >= 60 or (len(parts) == 3 and parts[-2] >= 60):
            raise ValueError("invalid public timeline timestamp")
        start = float(sum(part * 60**index for index, part in enumerate(reversed(parts))))
        if start >= duration or (stamps and start <= stamps[-1][0]):
            raise ValueError("public timestamps must increase within the source duration")
        stamps.append((start, match[2]))
    if len(stamps) < 3:
        return ()
    index: dict[str, set[str]] = {}
    for song in catalog:
        title = _normalized(song.title)
        if title:
            index.setdefault(title, set()).add(song.song_id)
    hints = []
    for position, (start, title) in enumerate(stamps):
        end = stamps[position + 1][0] if position + 1 < len(stamps) else duration
        if not 60 <= end - start <= 900 or re.search(
            r"\b(live|remix|cover|ver|instrumental|karaoke|sped|slowed)\b", title, re.IGNORECASE
        ):
            continue
        components = {title, *re.split(r"\s+(?:-|–|—|\|)\s+", title)}
        candidates = {
            identity for component in components for identity in index.get(_normalized(component), ())
        }
        if len(candidates) == 1:
            hints.append(
                TimelineCandidate(start=start, end=end, title=title, candidate_song_id=next(iter(candidates)))
            )
    return tuple(hints)
