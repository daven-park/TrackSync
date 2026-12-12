"""Map explicit listening identities without turning search failures into unknown songs."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.blind_pilot import fit_raw_rule, resolve_identity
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


@pytest.mark.parametrize(
    ("positives", "negatives", "correct", "reason", "threshold"),
    [
        ([0.4, 0.3], [0.8, 0.9], [True, True], "separated_calibration_gap", 0.6),
        ([], [0.8], [], "no_positive", None),
        ([0.4], [], [True], "no_negative", None),
        ([0.4], [0.8], [False], "known_rank_error", None),
        ([0.8], [0.8], [True], "overlap", None),
        ([0.9], [0.8], [True], "overlap", None),
    ],
)
def test_calibration_rule(
    positives: list[float], negatives: list[float], correct: list[bool], reason: str, threshold: float | None
) -> None:
    rule = fit_raw_rule(positives, negatives, correct)
    assert rule.reason.value == reason
    assert rule.threshold == pytest.approx(threshold) if threshold is not None else rule.threshold is None
    assert rule.reject_all == (threshold is None)
    assert rule.positives == len(positives) and rule.negatives == len(negatives)
    assert rule.service_approved is False


@pytest.mark.parametrize(
    ("positives", "negatives", "correct"),
    [
        ([0.1], [0.2], []),
        ([float("nan")], [0.2], [True]),
        ([0.1], [float("inf")], [True]),
        ([-0.1], [0.2], [True]),
        ([0.1], [-0.2], [True]),
    ],
)
def test_invalid_calibration_values(
    positives: list[float], negatives: list[float], correct: list[bool]
) -> None:
    with pytest.raises(ValueError):
        fit_raw_rule(positives, negatives, correct)
