from datetime import UTC, datetime, timedelta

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


def test_reviewed_summary() -> None:
    from setlister.pipeline.assisted_review import DraftCandidate, ReviewAction
    from setlister.pipeline.review_diagnostics import reviewed_summary

    def candidate(identity: str, **changes: object) -> DraftCandidate:
        return DraftCandidate.model_validate(
            dict(
                item_id=identity,
                video_id="v",
                start=0,
                end=20,
                top1_id="s001",
                top2_id="s002",
                score=0.9,
                second_score=0.2,
                secondary_id="s001",
                window_agreement=1,
                threshold=0.7,
            )
            | changes
        )

    candidates = [
        candidate("a"),
        candidate("b", secondary_id="wrong"),
        candidate("c", secondary_id=None),
        candidate("d", score=0.5),
        candidate("e"),
        candidate("f"),
    ]
    now = datetime(2026, 11, 22, tzinfo=UTC)
    actions = [
        ReviewAction(item_id="a", decision="confirm", song_id="s001", recorded_at=now),
        ReviewAction(item_id="a", decision="correct", song_id="old", recorded_at=now - timedelta(seconds=1)),
        ReviewAction(item_id="b", decision="correct", song_id="new", recorded_at=now),
        ReviewAction(item_id="c", decision="unsure", recorded_at=now),
        ReviewAction(item_id="d", decision="correct", song_id="new", recorded_at=now),
        ReviewAction(item_id="f", decision="not_singing", recorded_at=now),
    ]
    summary = reviewed_summary(candidates, actions)
    assert summary.labeled_song_items == 3 and summary.reviewed_items == 5 and summary.unreviewed_items == 1
    assert summary.confirm == 1 and summary.correct == 2 and summary.unsure == 1 and summary.not_singing == 1
    assert (
        summary.threshold_only.accepted,
        summary.threshold_only.correct,
        summary.threshold_only.wrong,
        summary.threshold_only.unresolved,
        summary.threshold_only.unreviewed,
    ) == (5, 1, 2, 1, 1)
    assert summary.threshold_only.precision == pytest.approx(1 / 3)
    assert (
        summary.guarded.accepted,
        summary.guarded.correct,
        summary.guarded.wrong,
        summary.guarded.unreviewed,
    ) == (3, 1, 1, 1)
    assert summary.guarded.precision == 0.5


def test_reviewed_summary_exclusions() -> None:
    from setlister.pipeline.assisted_review import DraftCandidate, ReviewAction
    from setlister.pipeline.review_diagnostics import reviewed_summary

    empty = reviewed_summary([], [])
    assert empty.threshold_only.precision is None and empty.guarded.precision is None
    with pytest.raises(ValueError, match="unknown"):
        reviewed_summary([], [ReviewAction(item_id="unknown", decision="unsure")])
    candidate = DraftCandidate(
        item_id="x",
        video_id="v",
        start=0,
        end=20,
        top1_id="s001",
        top2_id="s002",
        score=0.9,
        second_score=0.2,
        secondary_id="s001",
        window_agreement=1,
        threshold=0.7,
    )
    with pytest.raises(ValueError, match="duplicate"):
        reviewed_summary([candidate, candidate], [])
    assert reviewed_summary([candidate], []).guarded.precision is None
