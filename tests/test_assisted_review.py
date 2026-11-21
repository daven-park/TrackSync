import pytest

from setlister.pipeline.assisted_review import DraftCandidate, DraftDisposition, triage

pytestmark = pytest.mark.unit


def candidate(**changes: str | float | None) -> DraftCandidate:
    return DraftCandidate.model_validate(
        {
            "item_id": "item-a",
            "video_id": "video-a",
            "start": 0,
            "end": 60,
            "top1_id": "song-a",
            "top2_id": "song-b",
            "score": 0.8,
            "second_score": 0.6,
            "secondary_id": "song-a",
            "window_agreement": 0.9,
            "threshold": 0.6,
            **changes,
        }
    )


@pytest.mark.parametrize(
    ("changes", "disposition", "reasons"),
    [
        ({}, DraftDisposition.AUTO_SUGGESTED, []),
        ({"score": 0.7, "second_score": 0.65}, DraftDisposition.AUTO_SUGGESTED, []),
        (
            {"score": 0.59, "second_score": 0.58, "secondary_id": None},
            DraftDisposition.AUTO_DEFERRED,
            ["below_threshold"],
        ),
        ({"score": 0.6, "second_score": 0.5, "window_agreement": 0.7}, DraftDisposition.AUTO_SUGGESTED, []),
        ({"score": 0.75, "second_score": 0.74}, DraftDisposition.NEEDS_REVIEW, ["small_margin"]),
        ({"secondary_id": "song-b"}, DraftDisposition.NEEDS_REVIEW, ["model_disagreement"]),
        ({"secondary_id": None}, DraftDisposition.NEEDS_REVIEW, ["secondary_unavailable"]),
        ({"window_agreement": 0.69}, DraftDisposition.NEEDS_REVIEW, ["window_disagreement"]),
        (
            {"score": 0.75, "second_score": 0.74, "secondary_id": "song-b", "window_agreement": 0.5},
            DraftDisposition.NEEDS_REVIEW,
            ["small_margin", "model_disagreement", "window_disagreement"],
        ),
    ],
)
def test_triage_defers_weak_matches_and_explains_risky_acceptance(
    changes: dict[str, str | float | None], disposition: DraftDisposition, reasons: list[str]
) -> None:
    result = triage(candidate(**changes))
    assert result.disposition == disposition
    assert result.reasons == reasons


@pytest.mark.parametrize(
    "changes",
    [
        {"score": float("nan")},
        {"start": -1},
        {"end": 0},
        {"end": -1},
        {"start": 61},
        {"score": 0.5, "second_score": 0.6},
        {"window_agreement": 1.1},
        {"margin_threshold": -1},
    ],
)
def test_triage_rejects_invalid_candidates(changes: dict[str, str | float | None]) -> None:
    with pytest.raises(ValueError):
        candidate(**changes)


def test_audit_windows_are_reproducible_and_stratified() -> None:
    from setlister.pipeline.assisted_review import audit_windows

    windows = audit_windows("video-a", 300)
    assert windows == audit_windows("video-a", 300)
    assert windows != audit_windows("video-b", 300)
    assert windows != audit_windows("video-a", 300, seed=38)
    assert len(windows) == 3
    for index, window in enumerate(windows):
        assert index * 100 <= window.start <= (index + 1) * 100 - 30
        assert window.end - window.start == pytest.approx(30)
    short = audit_windows("short", 15)
    assert len(short) == 1 and short[0].start == 0 and short[0].end == 15
    assert len(audit_windows("short", 45)) == 1


@pytest.mark.parametrize(
    ("duration", "count", "length"),
    [(0, 3, 30), (-1, 3, 30), (float("nan"), 3, 30), (300, 0, 30), (300, 3, 0), (300, 3, float("inf"))],
)
def test_audit_windows_reject_invalid_budgets(duration: float, count: int, length: float) -> None:
    from setlister.pipeline.assisted_review import audit_windows

    with pytest.raises(ValueError):
        audit_windows("video-a", duration, count=count, length=length)


@pytest.mark.parametrize(
    ("item", "decision", "song", "audit"),
    [
        ("item-a", "confirm", "song-a", None),
        ("item-a", "correct", "song-b", None),
        ("item-a", "not_singing", None, None),
        ("item-a", "unsure", None, None),
        ("audit:video:0", "correct", "song-a", "singing"),
        ("audit:video:0", "not_singing", None, "talk"),
        ("audit:video:0", "not_singing", None, "bgm"),
        ("audit:video:0", "unsure", None, "singing"),
        ("audit:video:0", "unsure", None, "uncertain"),
    ],
)
def test_review_actions_preserve_explicit_human_decisions(
    item: str, decision: str, song: str | None, audit: str | None
) -> None:
    from setlister.pipeline.assisted_review import ReviewAction, validate_action

    action = ReviewAction.model_validate(
        {"item_id": item, "decision": decision, "song_id": song, "audit_label": audit}
    )
    validate_action(action, item, "song-a", {"song-a", "song-b"})
    assert action.recorded_at.tzinfo is not None
    assert action.actor == "local_operator"
    assert action.song_id == song


@pytest.mark.parametrize(
    "changes",
    [
        {"item_id": "other"},
        {"decision": "confirm", "song_id": "song-b"},
        {"decision": "confirm", "song_id": None},
        {"decision": "correct", "song_id": "unknown"},
        {"decision": "not_singing", "song_id": "song-a"},
        {"decision": "unsure", "song_id": "song-a"},
        {"actor": "  "},
        {"decision": "invented"},
        {"audit_label": "singing"},
        {"item_id": "audit:video:0", "decision": "correct", "song_id": "song-a", "audit_label": None},
        {"item_id": "audit:video:0", "decision": "correct", "song_id": "song-a", "audit_label": "talk"},
        {"item_id": "audit:video:0", "decision": "not_singing", "song_id": None, "audit_label": "singing"},
        {"item_id": "audit:video:0", "decision": "unsure", "song_id": None, "audit_label": "talk"},
    ],
)
def test_review_actions_reject_invalid_items_and_targets(changes: dict[str, str | None]) -> None:
    from setlister.pipeline.assisted_review import ReviewAction, validate_action

    payload = {"item_id": "item-a", "decision": "confirm", "song_id": "song-a", **changes}
    expected_item = "audit:video:0" if str(payload["item_id"]).startswith("audit:") else "item-a"
    with pytest.raises(ValueError):
        validate_action(ReviewAction.model_validate(payload), expected_item, "song-a", {"song-a", "song-b"})
