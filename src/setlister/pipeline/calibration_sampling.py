"""Extract unique public title hints for sampling; no hint is a listening label."""

import re
import unicodedata
from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.label_review import ReviewChapter


class CatalogTitleHint(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    chapter_index: int
    candidate_song_id: str
    public_title: str


def _title(value: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def catalog_title_hints(
    chapters: Sequence[ReviewChapter], catalog: Sequence[CatalogEntry]
) -> list[CatalogTitleHint]:
    """Require complete explicit titles and unique IDs; artist identity remains unverified."""
    index: dict[str, set[str]] = {}
    for song in catalog:
        title = _title(song.title)
        if title:
            index.setdefault(title, set()).add(song.song_id)
    hints: list[CatalogTitleHint] = []
    for chapter in chapters:
        prefix, separator, body = chapter.title.rpartition("|")
        if chapter.end - chapter.start < 60 or not separator or "노래" not in prefix or "깎" in prefix:
            continue
        component = body.rsplit(" - ", 1)[0]
        alternatives = {_title(component)}
        alternatives.update(
            _title(text)
            for text in re.findall(r"\(([^()]*)\)", component)
            if not re.search(r"feat|ver|live|remix|cover", text, re.IGNORECASE)
        )
        candidates = {identity for title in alternatives for identity in index.get(title, ())}
        if len(candidates) == 1:
            hints.append(
                CatalogTitleHint(
                    video_id=chapter.video_id,
                    chapter_index=chapter.chapter_index,
                    candidate_song_id=next(iter(candidates)),
                    public_title=chapter.title,
                )
            )
    return hints
