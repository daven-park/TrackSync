"""Map explicit listening identities without turning search failures into unknown songs."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.blind_pilot import resolve_identity
from setlister.pipeline.label_review import ReviewKind, ReviewSpan, ReviewTarget

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("kind", "target", "title", "artist", "duplicates", "expected"),
    [
        ("singing", "out_of_catalog", "ｓｏｎｇ!", "ARTIST", False, "known"),
        ("singing", "out_of_catalog", "song live", "artist", False, "unknown"),
        ("singing", "out_of_catalog", "song", "other", False, "unknown"),
        ("singing", "out_of_catalog", "song", "artist", True, "ambiguous"),
        ("singing", "unresolved", "", "", False, "unresolved"),
        ("uncertain", "unresolved", "", "", False, "unresolved"),
        ("talk", "not_applicable", "", "", False, "non_singing"),
        ("bgm", "not_applicable", "", "", False, "non_singing"),
    ],
)
def test_resolve_identity(
    kind: str, target: str, title: str, artist: str, duplicates: bool, expected: str
) -> None:
    catalog = [
        CatalogEntry(
            song_id="one",
            title="Song",
            artist="Artist",
            itunes_track_id=1,
            duration_seconds=100,
            origin=CatalogOrigin.SEED,
        )
    ]
    if duplicates:
        catalog.append(catalog[0].model_copy(update={"song_id": "two"}))
    span = ReviewSpan(
        start=0,
        end=20,
        kind=ReviewKind(kind),
        target=ReviewTarget(target),
        expected_song_id=None,
        title=title,
        artist=artist,
        evidence="human declaration",
    )
    before = span.model_dump_json()
    result = resolve_identity(span, catalog)
    assert result.kind.value == expected
    assert result.song_id == ("one" if expected == "known" else None)
    assert result.source_target == span.target and span.model_dump_json() == before
    assert result.candidates == (["one", "two"] if duplicates else ["one"] if expected == "known" else [])


def test_declared_known_id_must_exist() -> None:
    catalog = [
        CatalogEntry(
            song_id="one",
            title="Song",
            artist="Artist",
            itunes_track_id=1,
            duration_seconds=100,
            origin=CatalogOrigin.SEED,
        )
    ]
    span = ReviewSpan(
        start=0,
        end=20,
        kind=ReviewKind.SINGING,
        target=ReviewTarget.CATALOG_SONG,
        expected_song_id="one",
        evidence="human declaration",
    )
    assert resolve_identity(span, catalog).song_id == "one"
    with pytest.raises(ValueError, match="unknown catalog ID"):
        resolve_identity(span.model_copy(update={"expected_song_id": "missing"}), catalog)
