"""Public title hints select calibration windows, never ground-truth song identities."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.calibration_sampling import catalog_title_hints
from setlister.pipeline.label_review import ReviewChapter

pytestmark = pytest.mark.unit


def song(identity: str, title: str) -> CatalogEntry:
    return CatalogEntry(
        song_id=identity,
        title=title,
        artist="Artist",
        itunes_track_id=1,
        duration_seconds=120,
        origin=CatalogOrigin.SEED,
    )


@pytest.mark.parametrize(
    ("title", "duration", "expected"),
    [
        ("노래 | 🎤 Candy - NCT DREAM", 60, ["candy"]),
        ("노래 | 🎤 ＣＡＮＤＹ - NCT DREAM", 70, ["candy"]),
        ("발렌타인 노래방 | 💖 Magnetic - 아일릿", 70, ["magnetic"]),
        ("노래 | 🎤 흠칫 (Hmm-Cheat) - Crush", 70, ["hmm"]),
        ("노래 | 🎤 Candy (Japanese Ver.) - NCT DREAM", 70, []),
        ("노래 | 🎤 Candy (Live) - NCT DREAM", 70, []),
        ("노래 | 🎤 Candy (Remix) - NCT DREAM", 70, []),
        ("노래 | 🎤 Candy (feat. Other) - NCT DREAM", 70, []),
        ("노래 | 🎤 Candy (Cover) - NCT DREAM", 70, []),
        ("노래 | 🎤 Soul With A Capital 'S' - Tower of Power", 70, []),
        ("노래 | 🎤 Just the Two of Us - Bill Withers", 70, []),
        ("노래 깎기 | 🎤 Candy - NCT DREAM", 70, []),
        ("오늘의 방종곡 | ♬ Candy - NCT DREAM", 70, []),
        ("비트박스 | 👄 Candy", 70, []),
        ("Candy - NCT DREAM", 70, []),
        ("노래 | 🎤 Candy - NCT DREAM", 59, []),
        ("노래 | 🎤 unknown - Artist", 70, []),
    ],
)
def test_title_hints_require_explicit_unique_full_titles(
    title: str, duration: int, expected: list[str]
) -> None:
    chapters = [ReviewChapter(video_id="video", chapter_index=4, start=10, end=10 + duration, title=title)]
    catalog = [
        song("candy", "Candy"),
        song("magnetic", "Magnetic"),
        song("hmm", "Hmm-cheat"),
        song("with", "With"),
    ]
    result = catalog_title_hints(chapters, catalog)
    assert [hint.candidate_song_id for hint in result] == expected
    if result:
        assert (
            result[0].video_id == "video" and result[0].chapter_index == 4 and result[0].public_title == title
        )


def test_title_hints_preserve_metadata_and_exclude_ambiguity() -> None:
    chapter = ReviewChapter(
        video_id="video", chapter_index=0, start=0, end=90, title="노래 | 🎤 Same - Artist"
    )
    catalog = [song("first", "Same"), song("second", "Same"), song("empty", "")]
    before = [entry.model_dump() for entry in catalog]
    assert catalog_title_hints([chapter], catalog) == []
    assert [entry.model_dump() for entry in catalog] == before
    assert len(catalog_title_hints([chapter], [catalog[0], catalog[0]])) == 1
    assert catalog_title_hints([], catalog) == []
