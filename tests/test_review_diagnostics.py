import pytest

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.review_diagnostics import CatalogFinding, ReviewedIdentity, audit_catalog

pytestmark = pytest.mark.unit


def entry(
    song_id: str = "s001", title: str = "I stan U", artist: str = "IU", track_id: int = 123
) -> CatalogEntry:
    return CatalogEntry(
        song_id=song_id,
        title=title,
        artist=artist,
        itunes_track_id=track_id,
        duration_seconds=193,
        origin="seed",
    )


@pytest.mark.parametrize(
    ("identity", "kind", "matches"),
    [
        (
            ReviewedIdentity(song_id="s001", title="Changed", artist="Other"),
            CatalogFinding.EXACT_REFERENCE,
            ["s001"],
        ),
        (
            ReviewedIdentity(song_id="it123", title="Changed", artist="Other", itunes_track_id=123),
            CatalogFinding.EXACT_REFERENCE,
            ["s001"],
        ),
        (
            ReviewedIdentity(song_id="new", title="Ｉ STAN-U!", artist="iu"),
            CatalogFinding.POSSIBLE_SAME_SONG,
            ["s001"],
        ),
        (
            ReviewedIdentity(song_id="new", title="I stan U", artist="Cover singer"),
            CatalogFinding.TITLE_ONLY,
            ["s001"],
        ),
        (ReviewedIdentity(song_id="new", title="Other", artist="IU"), CatalogFinding.ARTIST_ONLY, ["s001"]),
        (
            ReviewedIdentity(song_id="new", title="Other", artist="QWER"),
            CatalogFinding.METADATA_NOT_FOUND,
            [],
        ),
    ],
)
def test_catalog_evidence(identity: ReviewedIdentity, kind: CatalogFinding, matches: list[str]) -> None:
    result = audit_catalog(identity, [entry()])
    assert result.kind == kind and result.matching_ids == matches
    assert result.identity == identity


def test_catalog_ambiguity() -> None:
    identity = ReviewedIdentity(song_id="new", title="I stan U", artist="IU")
    result = audit_catalog(identity, [entry("a"), entry("b", track_id=456)])
    assert result.kind == CatalogFinding.POSSIBLE_SAME_SONG and result.matching_ids == ["a", "b"]
    live = audit_catalog(identity, [entry(title="I stan U (Live)")])
    assert live.kind == CatalogFinding.ARTIST_ONLY
    assert audit_catalog(identity, []).kind == CatalogFinding.METADATA_NOT_FOUND
