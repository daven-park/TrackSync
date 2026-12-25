"""Synthetic artifact inputs from contract 104, section 10."""

from tracking_payload_fixtures import T0 as T0
from tracking_payload_fixtures import backfill_facts, live_full_facts, upload_failed_facts

from setlister.tracking.artifacts import ArtifactFacts, ScoreHistogramFacts, SegmentRow, TrackRow

LIVE_KEY = "0123456789abcdef" * 2
UPLOAD_KEY = "1" * 32
BACKFILL_KEY = "2" * 32
LOUDNESS_26 = tuple((i * 7) % 101 for i in range(26))


def _segments() -> tuple[SegmentRow, ...]:
    return (
        SegmentRow(start_seconds=0.0, end_seconds=5.0, label="singing", confidence=0.3, model="panns@1"),
        SegmentRow(start_seconds=8.0, end_seconds=30.0, label="singing", confidence=0.5, model="panns@1"),
        SegmentRow(start_seconds=10.0, end_seconds=15.0, label="talk", confidence=None, model="panns@1"),
        SegmentRow(start_seconds=12.0, end_seconds=14.0, label="bgm", confidence=None, model="panns@1"),
        SegmentRow(start_seconds=14.0, end_seconds=16.0, label="talk", confidence=None, model="panns@1"),
        SegmentRow(start_seconds=26.0, end_seconds=27.0, label="humming", confidence=None, model="panns@1"),
        SegmentRow(start_seconds=6.0, end_seconds=7.0, label="bgm", confidence=None, model="panns@1"),
        SegmentRow(start_seconds=6.5, end_seconds=7.5, label="talk", confidence=None, model="panns@1"),
    )


def _tracks(second_score: float | None) -> tuple[TrackRow, ...]:
    return (
        TrackRow(
            start_seconds=0.0,
            end_seconds=5.0,
            kind="song",
            method="segment",
            singing_score=0.42,
            title_present=False,
            suggestion_count=0,
        ),
        TrackRow(
            start_seconds=8.0,
            end_seconds=25.4,
            kind="song",
            method="segment",
            singing_score=second_score,
            title_present=False,
            suggestion_count=3,
        ),
        TrackRow(
            start_seconds=0.0,
            end_seconds=None,
            kind="chapter",
            method="manual",
            singing_score=None,
            title_present=True,
            suggestion_count=0,
        ),
    )


def live_full_artifacts() -> ArtifactFacts:
    return ArtifactFacts(
        analysis=live_full_facts(),
        analysis_key=LIVE_KEY,
        segments=_segments(),
        tracks=_tracks(0.9),
        loudness=LOUDNESS_26,
        singing_score_histogram=ScoreHistogramFacts(counts=(0,) * 8 + (1,) + (0,) * 9 + (1, 0), missing=0),
    )


def upload_failed_artifacts() -> ArtifactFacts:
    return ArtifactFacts(
        analysis=upload_failed_facts(),
        analysis_key=UPLOAD_KEY,
        segments=(),
        tracks=(),
        loudness=None,
        singing_score_histogram=None,
    )


def backfill_artifacts() -> ArtifactFacts:
    return ArtifactFacts(
        analysis=backfill_facts(),
        analysis_key=BACKFILL_KEY,
        segments=_segments(),
        tracks=_tracks(None),
        loudness=LOUDNESS_26,
        singing_score_histogram=ScoreHistogramFacts(counts=(0,) * 8 + (1,) + (0,) * 11, missing=1),
    )
