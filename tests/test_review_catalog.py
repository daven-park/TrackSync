from datetime import UTC, datetime

import pytest
from pydantic import BaseModel, JsonValue, ValidationError

from setlister.catalog.models import ItunesTrack
from setlister.pipeline.review_catalog import (
    CatalogAddition,
    CatalogQuery,
    CatalogSelection,
    ReviewSong,
    StoreCountry,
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
