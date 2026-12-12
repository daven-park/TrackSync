"""Only pre-inference exact provider metadata can supplement an outside declaration."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.blind_pilot import ResolvedKind
from setlister.pipeline.calibration_identity import resolve_calibration_identity
from setlister.pipeline.label_review import ReviewKind, ReviewSpan, ReviewTarget
from setlister.pipeline.review_search import ReviewSearchAlias

pytestmark = pytest.mark.unit


def song(song_id: str) -> CatalogEntry:
    return CatalogEntry(
        song_id=song_id,
        title="Odoriko",
        artist="Vaundy",
        itunes_track_id=1,
        duration_seconds=120,
        origin=CatalogOrigin.SEED,
    )


@pytest.mark.parametrize(
    "scenario",
    [
        "exact",
        "duplicate_alias",
        "different_artist",
        "typo",
        "version",
        "ambiguous",
        "declared_id",
        "unresolved",
        "talk",
        "canonical",
    ],
)
def test_exact_provider_mapping_preserves_declarations(scenario: str) -> None:
    catalog = [song("a"), song("b")]
    span = ReviewSpan(
        start=0,
        end=20,
        kind=ReviewKind.SINGING,
        target=ReviewTarget.OUT_OF_CATALOG,
        expected_song_id=None,
        title="踊り子",
        artist="ｖａｕｎｄｙ",
        evidence="synthetic",
    )
    aliases = [ReviewSearchAlias(song_id="a", title="踊り子", artist="Vaundy")]
    expected = ResolvedKind.KNOWN
    if scenario == "duplicate_alias":
        aliases += aliases
    if scenario == "different_artist":
        span = span.model_copy(update={"artist": "Other"})
        expected = ResolvedKind.UNKNOWN
    if scenario == "typo":
        span = span.model_copy(update={"title": "踊子"})
        expected = ResolvedKind.UNKNOWN
    if scenario == "version":
        span = span.model_copy(update={"title": "踊り子 (Live)"})
        expected = ResolvedKind.UNKNOWN
    if scenario == "ambiguous":
        aliases += [aliases[0].model_copy(update={"song_id": "b"})]
        expected = ResolvedKind.AMBIGUOUS
    if scenario == "declared_id":
        span = span.model_copy(update={"target": ReviewTarget.CATALOG_SONG, "expected_song_id": "b"})
    if scenario == "unresolved":
        span = span.model_copy(update={"target": ReviewTarget.UNRESOLVED})
        expected = ResolvedKind.UNRESOLVED
    if scenario == "talk":
        span = span.model_copy(update={"kind": ReviewKind.TALK, "target": ReviewTarget.NOT_APPLICABLE})
        expected = ResolvedKind.NON_SINGING
    if scenario == "canonical":
        span = span.model_copy(update={"title": "Odoriko", "artist": "Vaundy"})
        expected = ResolvedKind.AMBIGUOUS
    before = span.model_dump()
    result = resolve_calibration_identity(span, catalog, aliases)
    assert result.kind == expected and span.model_dump() == before and result.source_target == span.target
    if scenario in ("exact", "duplicate_alias"):
        assert result.song_id == "a" and result.candidates == ["a"]
        assert result.evidence == "unique_exact_frozen_provider_title_artist"
    if scenario == "declared_id":
        assert result.song_id == "b" and result.evidence == "declared_catalog_id"
    if scenario == "ambiguous":
        assert result.song_id is None and result.candidates == ["a", "b"]


def test_provider_mapping_rejects_foreign_ids() -> None:
    span = ReviewSpan(
        start=0,
        end=20,
        kind=ReviewKind.SINGING,
        target=ReviewTarget.OUT_OF_CATALOG,
        expected_song_id=None,
        title="踊り子",
        artist="Vaundy",
        evidence="synthetic",
    )
    with pytest.raises(ValueError, match="outside"):
        resolve_calibration_identity(
            span, [song("a")], [ReviewSearchAlias(song_id="foreign", title="踊り子", artist="Vaundy")]
        )
