from __future__ import annotations

import pytest

from setlister.db.models import ChunkStatus, SegmentLabel
from setlister.pipeline import segment_audit
from setlister.pipeline.segment_audit import ChunkRow, SourceRows, Stage, StoredSegment
from setlister.segmentation.coverage import (
    compare_shares,
    loudness_alignment,
    score_histogram,
    segment_coverage,
    span_statistics,
)
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit

_SINGING = SegmentLabel.SINGING
_HUMMING = SegmentLabel.HUMMING
_TALK = SegmentLabel.TALK
_BGM = SegmentLabel.BGM

type _SpanRow = tuple[SegmentLabel, float, float, float | None, int | None]
type _ChunkTimes = tuple[float | None, float | None]
type _Windows = tuple[tuple[float, float], ...]


def _chunk(index: int, start: float | None, end: float | None, status: ChunkStatus) -> ChunkRow:
    return ChunkRow(chunk_index=index, status=status, start_time=start, end_time=end, attempt_count=0)


def _source(
    source_id: int,
    status: str,
    platform: str | None,
    duration: float | None,
    stage: Stage,
    segments: tuple[_SpanRow, ...],
    chunks: tuple[ChunkRow, ...] = (),
    *,
    rejected: int = 0,
    loudness_length: int | None = None,
    loudness_unreadable: bool = False,
) -> SourceRows:
    model = "heuristic@0" if source_id == 2 else "panns@1"
    timestamp = "2026-01-01 00:00:00.000000"
    return SourceRows(
        source_id=source_id,
        status=status,
        platform=platform,
        duration_seconds=duration,
        created_at=timestamp,
        updated_at=timestamp,
        stage=stage,
        models={model: len(segments) + 2 * rejected} if segments else {},
        segments=tuple(
            StoredSegment(
                span=SegmentSpan(start=start, end=end, label=label, confidence=score, model=model),
                chunk_index=chunk_index,
            )
            for label, start, end, score, chunk_index in segments
        ),
        rejected={"invalid_span": rejected, "unknown_label": rejected},
        chunks=chunks,
        loudness_length=loudness_length,
        loudness_unreadable=loudness_unreadable,
    )


_S1 = _source(
    1,
    "done",
    "youtube",
    25.4,
    "post_merge",
    (
        (_SINGING, 0, 5, 0.9, None),
        (_BGM, 6, 7, None, None),
        (_TALK, 6.5, 7.5, None, None),
        (_SINGING, 8, 30, 0.42, None),
        (_TALK, 10, 15, None, None),
        (_BGM, 12, 14, None, None),
        (_TALK, 14, 16, None, None),
        (_HUMMING, 26, 27, None, None),
    ),
    (_chunk(0, 0, 15, ChunkStatus.DONE), _chunk(1, 10, 25.4, ChunkStatus.DONE)),
    loudness_length=26,
)
_S2 = _source(2, "done", None, None, "post_merge", ((_SINGING, 0, 5, None, None), (_TALK, 5, 10, None, None)))
_S3 = _source(
    3,
    "partial",
    "upload",
    20,
    "post_merge",
    ((_SINGING, 0, 12, 0.7, None),),
    (_chunk(0, 0, 15, ChunkStatus.DONE), _chunk(1, 10, 20, ChunkStatus.FAILED)),
)
_S4 = _source(
    4,
    "segmenting",
    "youtube",
    12,
    "pre_merge",
    ((_TALK, 0, 10, None, 0), (_SINGING, 8, 12, None, 1)),
    (_chunk(0, 0, 10, ChunkStatus.DONE), _chunk(1, 8, 12.5, ChunkStatus.DONE)),
    rejected=1,
    loudness_unreadable=True,
)
_S5 = _source(5, "done", "youtube", 10, "mixed", ((_SINGING, 0, 4, None, None), (_TALK, 4, 8, None, 0)))
_S6 = _source(6, "failed", "youtube", 30, "empty", (), (_chunk(0, 0, 30, ChunkStatus.FAILED),))


def test_audit_source_reuses_coverage_functions() -> None:
    for rows in (_S1, _S2, _S3, _S4, _S5, _S6):
        report = segment_audit.audit_source(rows)
        spans = [stored.span for stored in rows.segments]
        expected = segment_coverage(spans, rows.duration_seconds)
        assert report.coverage == expected
        assert report.shares == compare_shares(expected)
        assert report.span_statistics == span_statistics(spans)
        assert report.singing_score_histogram == score_histogram(
            [span.confidence for span in spans if span.label is _SINGING]
        )
        assert report.loudness == loudness_alignment(rows.loudness_length, rows.duration_seconds)
        assert report.segment_rows == len(rows.segments)
        assert (report.source_id, report.status, report.platform) == (
            rows.source_id,
            rows.status,
            rows.platform,
        )
        assert (report.created_at, report.updated_at, report.stage) == (
            rows.created_at,
            rows.updated_at,
            rows.stage,
        )
        assert (report.models, report.rejected) == (rows.models, rows.rejected)

    f1 = segment_audit.audit_source(_S1)
    coverage = f1.coverage
    assert (coverage.raw_seconds, coverage.clipped_seconds, coverage.out_of_range_seconds) == pytest.approx(
        (39.0, 33.4, 5.6), abs=1e-9
    )
    assert (coverage.covered_seconds, coverage.unclassified_seconds, coverage.multi_label_seconds) == (
        pytest.approx((23.9, 1.5, 6.5), abs=1e-9)
    )
    assert (
        coverage.same_label_duplicate_seconds,
        coverage.cross_label_duplicate_seconds,
        coverage.duplicate_excess_seconds,
    ) == pytest.approx((1.0, 8.5, 9.5), abs=1e-9)
    for label, expected_seconds in {
        _SINGING: (27.0, 22.4, 22.4, 22.4),
        _HUMMING: (1.0, 0.0, 0.0, 0.0),
        _TALK: (8.0, 8.0, 7.0, 0.5),
        _BGM: (3.0, 3.0, 3.0, 1.0),
    }.items():
        seconds = coverage.labels[label]
        assert (seconds.raw, seconds.clipped, seconds.union, seconds.exclusive) == pytest.approx(
            expected_seconds, abs=1e-9
        )
    bins = [0] * 20
    bins[8] = bins[18] = 1
    assert f1.singing_score_histogram.counts == bins
    assert f1.singing_score_histogram.missing == 0


@pytest.mark.parametrize(
    ("rows", "status", "fraction", "matches", "missing"),
    [
        (_S1, "valid", 0.4, True, ()),
        (_S2, "missing", None, None, ("chunks_missing", "duration_missing", "loudness_missing")),
        (_S3, "valid", 0.0, True, ("loudness_missing",)),
        (_S4, "valid", 0.0, False, ("loudness_unreadable",)),
        (_S5, "valid", 0.0, None, ("chunks_missing", "loudness_missing")),
        (_S6, "valid", 0.0, True, ("loudness_missing",)),
        *(
            (
                _S1.model_copy(update={"duration_seconds": duration}),
                "invalid",
                None,
                None,
                ("duration_invalid",),
            )
            for duration in (0.0, -1.0, float("inf"), float("-inf"), float("nan"))
        ),
    ],
)
def test_audit_source_reports_missing_reasons(
    rows: SourceRows, status: str, fraction: float | None, matches: bool | None, missing: tuple[str, ...]
) -> None:
    report = segment_audit.audit_source(rows)
    assert report.duration.seconds == pytest.approx(rows.duration_seconds, abs=1e-9, nan_ok=True)
    assert report.duration.status == status
    assert report.duration.fraction == pytest.approx(fraction, abs=1e-9)
    assert report.duration.matches_last_chunk_end is matches
    assert report.missing == missing
    if status != "valid":
        assert report.coverage.covered_seconds is None
        assert report.chunks.overlap_windows is None
        assert report.chunks.overlap_seconds is None
        assert report.chunks.failed_only_seconds is None
        assert all(value is None for value in report.attribution.model_dump().values())


@pytest.mark.parametrize(
    ("rows", "by_status", "windows", "overlap", "failed_only", "attribution"),
    [
        (_S1, {"done": 2}, ((10.0, 15.0),), 5.0, 0.0, (7.0, 1.5, 1.0, 0.0)),
        (_S2, {}, None, None, None, (None, None, None, None)),
        (_S3, {"done": 1, "failed": 1}, ((10.0, 15.0),), 5.0, 5.0, (0.0, 0.0, 0.0, 0.0)),
        (_S4, {"done": 2}, ((8.0, 10.0),), 2.0, 0.0, (2.0, 0.0, 0.0, 0.0)),
        (_S5, {}, None, None, None, (None, None, None, None)),
        (_S6, {"failed": 1}, (), 0.0, 30.0, (0.0, 0.0, 0.0, 0.0)),
        pytest.param(
            _S1.model_copy(
                update={
                    "duration_seconds": 22.0,
                    "chunks": (
                        _chunk(0, 16, 25, ChunkStatus.FAILED),
                        _chunk(1, -2, 1, ChunkStatus.PENDING),
                        _chunk(2, 19, 24, ChunkStatus.FAILED),
                        _chunk(3, -3, 11, ChunkStatus.DONE),
                        _chunk(4, 20, 22, ChunkStatus.PENDING),
                        _chunk(5, 18, 20, ChunkStatus.DONE),
                        _chunk(6, 8, 12, ChunkStatus.PENDING),
                        _chunk(7, 17, 18.5, ChunkStatus.DONE),
                    ),
                }
            ),
            {"done": 3, "failed": 2, "pending": 3},
            ((0.0, 1.0), (8.0, 11.0), (17.0, 22.0)),
            9.0,
            3.0,
            (1.0, 7.5, 0.0, 1.0),
            id="disjoint-windows-and-overlapping-failed-chunks",
        ),
        pytest.param(
            _S1.model_copy(update={"chunks": (_chunk(0, 0, 25.4, ChunkStatus.DONE),)}),
            {"done": 1},
            (),
            0.0,
            0.0,
            (0.0, 8.5, 0.0, 1.0),
            id="duplicates-outside-all-windows",
        ),
    ],
)
def test_audit_source_chunk_evidence_and_attribution(
    rows: SourceRows,
    by_status: dict[str, int],
    windows: _Windows | None,
    overlap: float | None,
    failed_only: float | None,
    attribution: tuple[float | None, ...],
) -> None:
    report = segment_audit.audit_source(rows)
    assert report.chunks.count == len(rows.chunks)
    assert list(report.chunks.by_status.items()) == list(by_status.items())
    actual_windows = report.chunks.overlap_windows
    if windows is None:
        assert actual_windows is None
    else:
        assert actual_windows is not None
        for actual, expected in zip(actual_windows, windows, strict=True):
            assert actual == pytest.approx(expected, abs=1e-9)
    assert report.chunks.overlap_seconds == pytest.approx(overlap, abs=1e-9)
    assert report.chunks.failed_only_seconds == pytest.approx(failed_only, abs=1e-9)
    assert (
        report.attribution.cross_label_inside_overlap_seconds,
        report.attribution.cross_label_outside_overlap_seconds,
        report.attribution.same_label_inside_overlap_seconds,
        report.attribution.same_label_outside_overlap_seconds,
    ) == pytest.approx(attribution, abs=1e-9)


@pytest.mark.parametrize("incomplete", [None, (None, 10.0), (0.0, None)])
def test_overlap_windows_merge_touching_and_clip_to_duration(incomplete: _ChunkTimes | None) -> None:
    start, end = (0.0, 10.0) if incomplete is None else incomplete
    rows = _S1.model_copy(
        update={
            "duration_seconds": 22.0,
            "chunks": (
                _chunk(0, start, end, ChunkStatus.DONE),
                _chunk(1, 5, 20, ChunkStatus.DONE),
                _chunk(2, 10, 25, ChunkStatus.DONE),
                _chunk(3, 18, 30, ChunkStatus.DONE),
            ),
        }
    )
    report = segment_audit.audit_source(rows)
    if incomplete is None:
        assert report.chunks.overlap_windows is not None
        (window,) = report.chunks.overlap_windows
        assert window == pytest.approx((5.0, 22.0), abs=1e-9)
        assert report.chunks.overlap_seconds == pytest.approx(17.0, abs=1e-9)
        assert report.missing == ()
    else:
        assert report.chunks.overlap_windows is None
        assert report.chunks.overlap_seconds is None
        assert report.chunks.failed_only_seconds is None
        assert all(value is None for value in report.attribution.model_dump().values())
        assert report.duration.matches_last_chunk_end is None
        assert report.missing == ("chunk_times_missing",)
