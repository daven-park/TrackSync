"""Validate declared human labels before model predictions are inspected."""

import hashlib
import json
import math
from collections.abc import Sequence
from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from setlister.pipeline.experiment_tracking import Sha256


class ReviewKind(StrEnum):
    SINGING = "singing"
    TALK = "talk"
    BGM = "bgm"
    UNCERTAIN = "uncertain"


class ReviewTarget(StrEnum):
    CATALOG_SONG = "catalog_song"
    OUT_OF_CATALOG = "out_of_catalog"
    NOT_APPLICABLE = "not_applicable"
    UNRESOLVED = "unresolved"


class ReviewChapter(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str = Field(min_length=1)
    chapter_index: int = Field(ge=0)
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    title: str


class ReviewSpan(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    kind: ReviewKind
    target: ReviewTarget
    expected_song_id: str | None
    title: str = ""
    artist: str = ""
    evidence: str = Field(min_length=1)


class ChapterReview(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    chapter_index: int
    reviewed: bool
    spans: list[ReviewSpan]


class ReviewDocument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1]
    packet_sha256: Sha256
    reviewer: str = Field(min_length=1)
    reviewed_at: AwareDatetime
    listened_independently: bool
    predictions_seen: bool
    chapters: list[ChapterReview]


def validate_review(
    document: ReviewDocument,
    packet_sha256: str,
    chapters: Sequence[ReviewChapter],
    catalog_ids: set[str],
) -> str:
    """Return a stable digest of complete, explicitly attested reviews; this cannot prove listening."""
    if document.packet_sha256 != packet_sha256:
        raise ValueError("review packet changed")
    if not document.reviewer.strip() or not document.listened_independently or document.predictions_seen:
        raise ValueError("independent listening and a named reviewer are required")
    expected = {(chapter.video_id, chapter.chapter_index): chapter for chapter in chapters}
    if not expected or len(expected) != len(chapters):
        raise ValueError("reference chapters must be nonempty and unique")
    keys = [(chapter.video_id, chapter.chapter_index) for chapter in document.chapters]
    if set(keys) != set(expected) or len(keys) != len(expected):
        raise ValueError("all reference chapters must be reviewed exactly once")
    for chapter in document.chapters:
        source = expected[(chapter.video_id, chapter.chapter_index)]
        if not chapter.reviewed or not chapter.spans:
            raise ValueError("unreviewed chapters cannot be sealed")
        cursor = source.start
        for span in chapter.spans:
            if (
                not math.isclose(span.start, cursor, rel_tol=0, abs_tol=0.001)
                or span.end <= span.start
                or span.end > source.end
            ):
                raise ValueError("review spans must be ordered, continuous and inside their chapter")
            if span.kind == ReviewKind.SINGING:
                if span.target == ReviewTarget.CATALOG_SONG:
                    if span.expected_song_id not in catalog_ids:
                        raise ValueError("unknown catalog song")
                elif span.target == ReviewTarget.OUT_OF_CATALOG:
                    if span.expected_song_id is not None or not span.title.strip() or not span.artist.strip():
                        raise ValueError("out-of-catalog songs require a title, artist and explicit null ID")
                elif span.target == ReviewTarget.UNRESOLVED:
                    if span.expected_song_id is not None:
                        raise ValueError("unresolved songs cannot have a gold ID")
                else:
                    raise ValueError("singing requires an explicit song target")
            elif span.kind == ReviewKind.UNCERTAIN:
                if span.target != ReviewTarget.UNRESOLVED or span.expected_song_id is not None:
                    raise ValueError("uncertain intervals must remain unresolved")
            elif span.target != ReviewTarget.NOT_APPLICABLE or span.expected_song_id is not None:
                raise ValueError("talk and background music cannot have singing gold labels")
            cursor = span.end
        if not math.isclose(cursor, source.end, rel_tol=0, abs_tol=0.001):
            raise ValueError("review must cover the whole chapter")
    canonical = json.dumps(document.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
