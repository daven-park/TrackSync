from datetime import UTC, datetime

import pytest
from pydantic import BaseModel, JsonValue, ValidationError

from setlister.catalog.models import CatalogEntry, ItunesTrack
from setlister.pipeline.review_catalog import (
    CatalogAddition,
    CatalogQuery,
    CatalogSelection,
    ReviewSong,
    StoreCountry,
    catalog_version,
    existing_song_id,
    song_from_track,
)

pytestmark = pytest.mark.unit


def track(preview: str | None = "https://example.test/preview") -> ItunesTrack:
    return ItunesTrack(
        trackId=123,
        artistId=7,
        trackName=" 새 곡 ",
        artistName=" 가수 ",
        collectionName="앨범",
        trackTimeMillis=123456,
        previewUrl=preview,
    )


@pytest.mark.parametrize("preview", ["https://example.test/preview", None, ""])
def test_review_catalog_metadata(preview: str | None) -> None:
    query = CatalogQuery(term=" 새 곡 가수 ")
    assert query.term == "새 곡 가수" and query.country == StoreCountry.US
    assert CatalogSelection(itunes_track_id=123, country="JP").country == StoreCountry.JP
    song = song_from_track(track(preview), StoreCountry.KR)
    assert song.song_id == "it123" and song.itunes_track_id == 123
    assert song.title == "새 곡" and song.artist == "가수"
    assert song.album == "앨범" and song.duration_seconds == 123.456
    assert song.has_preview is bool(preview) and song.country == StoreCountry.KR
    added = CatalogAddition(
        song=song,
        base_packet_sha256="a" * 64,
        source_response_sha256="b" * 64,
        added_at=datetime(2026, 11, 21, tzinfo=UTC),
    )
    assert added.reference_state == "registration_pending" and added.schema_version == 39
    assert added.provider == "itunes" and added.actor == "local_operator"
    assert CatalogAddition.model_validate_json(added.model_dump_json()) == added
    with pytest.raises(ValidationError):
        song.title = "overwrite"


@pytest.mark.parametrize(
    ("model", "changes"),
    [
        (CatalogQuery, {"term": " "}),
        (CatalogQuery, {"term": "a\nb"}),
        (CatalogQuery, {"term": "a\x7fb"}),
        (CatalogQuery, {"term": "a" * 121}),
        (CatalogQuery, {"term": "song", "country": "XX"}),
        (CatalogQuery, {"term": "song", "extra": "fake"}),
        (CatalogSelection, {"itunes_track_id": 0}),
        (CatalogSelection, {"itunes_track_id": 123, "title": "forged"}),
        (ReviewSong, {"song_id": "wrong"}),
        (ReviewSong, {"title": " "}),
        (ReviewSong, {"artist": " "}),
        (ReviewSong, {"duration_seconds": float("nan")}),
        (ReviewSong, {"duration_seconds": 0}),
        (CatalogAddition, {"base_packet_sha256": "bad"}),
        (CatalogAddition, {"source_response_sha256": "G" * 64}),
        (CatalogAddition, {"added_at": "2026-11-21T12:00:00"}),
        (CatalogAddition, {"reference_state": "indexed"}),
    ],
)
def test_review_catalog_metadata_rejects_invalid_input(
    model: type[BaseModel], changes: dict[str, JsonValue]
) -> None:
    valid: dict[str, JsonValue] = {}
    if model is ReviewSong:
        valid = song_from_track(track(), StoreCountry.US).model_dump(mode="json")
    elif model is CatalogAddition:
        valid = CatalogAddition(
            song=song_from_track(track(), StoreCountry.US),
            base_packet_sha256="a" * 64,
            source_response_sha256="b" * 64,
        ).model_dump(mode="json")
    with pytest.raises(ValidationError):
        model.model_validate({**valid, **changes})


def test_review_catalog_deduplicates_and_versions() -> None:
    base = [
        CatalogEntry(
            song_id="s015",
            title="기존",
            artist="가수",
            itunes_track_id=123,
            duration_seconds=123,
            origin="seed",
        )
    ]
    added = CatalogAddition(
        song=song_from_track(track().model_copy(update={"trackId": 456}), StoreCountry.US),
        base_packet_sha256="a" * 64,
        source_response_sha256="b" * 64,
    )
    assert existing_song_id(123, base, []) == "s015"
    assert existing_song_id(123, base, [added]) == "s015"
    assert existing_song_id(456, base, [added]) == "it456"
    assert existing_song_id(789, base, [added]) is None
    assert existing_song_id(789, [], []) is None


def test_review_catalog_versions_are_stable_and_bound_to_inputs() -> None:
    one = CatalogAddition(
        song=song_from_track(track(), StoreCountry.US),
        base_packet_sha256="a" * 64,
        source_response_sha256="b" * 64,
    )
    two = one.model_copy(
        update={"song": song_from_track(track().model_copy(update={"trackId": 456}), StoreCountry.US)}
    )
    assert catalog_version("a" * 64, [one, two]) == catalog_version("a" * 64, [two, one])
    assert len(catalog_version("a" * 64, [])) == 64
    assert catalog_version("a" * 64, []) != catalog_version("b" * 64, [])
    assert catalog_version("a" * 64, []) != catalog_version("a" * 64, [one])
    with pytest.raises(ValueError, match="base"):
        catalog_version("c" * 64, [one])
