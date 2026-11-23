"""Public chapter hints enrich sampling without manufacturing listening labels."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.catalog_sampling import catalog_chapter_hints
from setlister.pipeline.label_review import ReviewChapter

pytestmark = pytest.mark.unit


def song() -> CatalogEntry:
    return CatalogEntry(
        song_id="one",
        title="Song",
        artist="Artist",
        itunes_track_id=1,
        duration_seconds=200,
        origin=CatalogOrigin.SEED,
    )


@pytest.mark.parametrize(
    ("title", "duration", "variant", "expected"),
    [
        ("노래 | 🎤 Song - Artist", 100, "normal", True),
        ("🎤 ARTIST — ｓｏｎｇ!", 100, "normal", True),
        ("🎤 Song (Live) - Artist", 100, "normal", False),
        ("🎤 Song - Other", 100, "normal", False),
        ("Song - Artist", 100, "normal", False),
        ("🎤 Song", 100, "normal", False),
        ("🎤 Song - Artist - Extra", 100, "normal", False),
        ("🎤 Song - Artist", 59.9, "normal", False),
        ("🎤 Song - Artist", 60, "normal", True),
        ("🎤 Song - Artist", 100, "duplicate", False),
        ("🎤 Song - Artist", 100, "reverse", False),
        ("🎤 Song - Artist", 100, "empty", False),
    ],
)
def test_catalog_chapter_hints(title: str, duration: float, variant: str, expected: bool) -> None:
    catalog = [song()]
    if variant == "duplicate":
        catalog.append(song().model_copy(update={"song_id": "two"}))
    elif variant == "reverse":
        catalog.append(song().model_copy(update={"song_id": "two", "title": "Artist", "artist": "Song"}))
    elif variant == "empty":
        catalog = []
    chapter = ReviewChapter(video_id="video", chapter_index=1, start=10, end=10 + duration, title=title)
    hints = catalog_chapter_hints([chapter], catalog)
    assert [hint.song_id for hint in hints] == (["one"] if expected else [])


def test_hints_preserve_inputs_and_deduplicate_per_video() -> None:
    catalog = [song()]
    chapters = [
        ReviewChapter(
            video_id=video, chapter_index=index, start=start, end=start + 100, title="🎤 Song - Artist"
        )
        for video, index, start in [("b", 2, 200), ("a", 1, 100), ("a", 0, 0)]
    ]
    before = [c.model_dump_json() for c in chapters]
    hints = catalog_chapter_hints(chapters, catalog)
    assert [(h.video_id, h.source_chapter_index, h.start, h.end) for h in hints] == [
        ("a", 0, 0, 100),
        ("b", 2, 200, 300),
    ]
    assert [c.model_dump_json() for c in chapters] == before and catalog == [song()]
    assert catalog_chapter_hints([], catalog) == []


@pytest.mark.parametrize(
    "prefix,expected", [("", True), ("♬ ", False), ("🎵 ", False), ("🎧 ", False), ("노래 | ", False)]
)
def test_unmarked_hints_require_explicit_context(prefix: str, expected: bool) -> None:
    chapter = ReviewChapter(
        video_id="video", chapter_index=1, start=0, end=100, title=prefix + "Song - Artist"
    )
    assert catalog_chapter_hints([chapter], [song()]) == []
    hints = catalog_chapter_hints([chapter], [song()], allow_unmarked=True)
    assert bool(hints) is expected
    if expected:
        assert hints[0].format == "unmarked"
    marked = chapter.model_copy(update={"title": "🎤 Song - Artist"})
    assert catalog_chapter_hints([marked], [song()], allow_unmarked=True)[0].format == "marked"
