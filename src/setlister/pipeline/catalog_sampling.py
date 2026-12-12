"""Select literal public metadata hints; these are never human listening gold."""

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.label_review import ReviewChapter


class HintFormat(StrEnum):
    MARKED = "marked"
    UNMARKED = "unmarked"


class CatalogChapterHint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    source_chapter_index: int
    song_id: str
    start: float
    end: float
    format: HintFormat


def catalog_chapter_hints(
    chapters: Sequence[ReviewChapter], catalog: Sequence[CatalogEntry], *, allow_unmarked: bool = False
) -> list[CatalogChapterHint]:
    def normalized(text: str) -> str:
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())

    hints: list[CatalogChapterHint] = []
    seen: set[tuple[str, str]] = set()
    for chapter in sorted(chapters, key=lambda c: (c.video_id, c.start, c.chapter_index)):
        if chapter.end - chapter.start < 60:
            continue
        match = re.search(r"🎤\s*(.+)$", chapter.title)
        if match is None:
            if not allow_unmarked or any(token in chapter.title for token in ("|", "♬", "🎵", "🎧")):
                continue
            text, hint_format = chapter.title, HintFormat.UNMARKED
        else:
            text, hint_format = match[1], HintFormat.MARKED
        fields = re.split(r"\s+[-–—]\s+", text)
        if len(fields) != 2:
            continue
        pair = (normalized(fields[0]), normalized(fields[1]))
        candidates = {
            song.song_id
            for song in catalog
            if (normalized(song.title), normalized(song.artist)) in (pair, pair[::-1])
        }
        if len(candidates) != 1:
            continue
        song_id = next(iter(candidates))
        identity = (chapter.video_id, song_id)
        if identity in seen:
            continue
        seen.add(identity)
        hints.append(
            CatalogChapterHint(
                video_id=chapter.video_id,
                source_chapter_index=chapter.chapter_index,
                song_id=song_id,
                start=chapter.start,
                end=chapter.end,
                format=hint_format,
            )
        )
    return hints
