"""Synthetic analysis inputs for tracking payload tests."""

from setlister.tracking import payload as p
from setlister.tracking.outbox import Outcome, RunKind

T0 = 1767225600000


def f1_measurement() -> p.SegmentMeasurement:
    return p.SegmentMeasurement(
        coverage=p.CoverageFacts(
            duration_seconds=25.4,
            raw_seconds=39.0,
            clipped_seconds=33.4,
            out_of_range_seconds=5.6,
            covered_seconds=23.9,
            unclassified_seconds=1.5,
            multi_label_seconds=6.5,
            same_label_duplicate_seconds=1.0,
            cross_label_duplicate_seconds=8.5,
            duplicate_excess_seconds=9.5,
            labels={
                "singing": p.LabelSecondsFacts(raw=27.0, clipped=22.4, union=22.4, exclusive=22.4),
                "humming": p.LabelSecondsFacts(raw=1.0, clipped=0.0, union=0.0, exclusive=0.0),
                "bgm": p.LabelSecondsFacts(raw=3.0, clipped=3.0, union=3.0, exclusive=1.0),
                "talk": p.LabelSecondsFacts(raw=8.0, clipped=8.0, union=7.0, exclusive=0.5),
            },
        ),
        span_statistics={
            "singing": p.SpanStatsFacts(
                count=2, p5_seconds=5.85, p50_seconds=13.5, p95_seconds=21.15, short_count=2
            ),
            "humming": p.SpanStatsFacts(count=1, p5_seconds=1, p50_seconds=1, p95_seconds=1, short_count=1),
            "bgm": p.SpanStatsFacts(
                count=2, p5_seconds=1.05, p50_seconds=1.5, p95_seconds=1.95, short_count=2
            ),
            "talk": p.SpanStatsFacts(count=3, p5_seconds=1.1, p50_seconds=2, p95_seconds=4.7, short_count=3),
        },
    )


def _live_classifier(models: tuple[str, ...]) -> p.ClassifierFacts:
    return p.ClassifierFacts(
        models=models,
        is_stub=False,
        checkpoint_sha256="ab" * 32,
        threshold_singing=0.05,
        threshold_speech=0.1,
        smooth_seconds=1.0,
        merge_gap_seconds=10.0,
        min_candidate_seconds=30.0,
        chunk_seconds=600.0,
        chunk_overlap_seconds=15.0,
        chunk_workers=2,
        device="cpu",
    )


def live_full_facts() -> p.AnalysisFacts:
    return p.AnalysisFacts(
        context=p.RunContext(
            run_kind=RunKind.LIVE,
            platform="youtube",
            git_sha="0123abc",
            created_ms=T0,
            registered_ms=T0 + 60000,
        ),
        outcome=Outcome.DONE,
        terminal_ms=T0 + 270000,
        as_of_ms=T0 + 270000,
        duration_seconds=25.4,
        stages=p.StageTimes(
            download_started_ms=T0 + 60000,
            extract_started_ms=T0 + 160000,
            segmenting_started_ms=T0 + 200000,
            finalize_started_ms=T0 + 260000,
        ),
        classifier=_live_classifier(("panns@1",)),
        chunks=p.ChunkFacts(total=2, done=2, failed=0, wall_seconds=(12.0, 20.0), recovery_restarts=0),
        tracks=p.TrackFacts(
            candidates=2, auto_titled=0, with_suggestions=1, suggestions_total=3, candidate_scores=(0.42, 0.9)
        ),
        loudness_values=26,
        resource=p.ResourceFacts(children_cpu_seconds=3.5, children_max_rss_mib=512.0),
        resource_supported=True,
        segments=p.SegmentFacts(
            post_merge=f1_measurement(),
            pre_merge=f1_measurement(),
            loudness=p.LoudnessFacts(expected=26, actual=26, delta=0),
            failed_chunk_seconds=0.0,
            processed_unclassified_seconds=1.5,
        ),
        recognition=p.RecognitionFacts(
            mode="suggest",
            candidates=2,
            model="clews_raw@045",
            top_k=3,
            catalog_sha256="cd" * 32,
            ranked=1,
            skipped={"no_window": 0, "empty": 1, "failed": 0},
            suggestions_saved=3,
            window_seconds=(1.0, 3.0),
            runtime=p.RuntimeFacts(status="ready", load_seconds=4.0, memory_bytes_after_load=1073741824),
        ),
    )


def upload_failed_facts() -> p.AnalysisFacts:
    post = p.SegmentMeasurement(
        coverage=p.CoverageFacts(
            duration_seconds=None,
            raw_seconds=0.0,
            clipped_seconds=None,
            out_of_range_seconds=None,
            covered_seconds=None,
            unclassified_seconds=None,
            multi_label_seconds=None,
            same_label_duplicate_seconds=None,
            cross_label_duplicate_seconds=None,
            duplicate_excess_seconds=None,
            labels={
                label: p.LabelSecondsFacts(raw=0.0, clipped=None, union=None, exclusive=None)
                for label in p.SEGMENT_LABELS
            },
        ),
        span_statistics={
            label: p.SpanStatsFacts(
                count=0, p5_seconds=None, p50_seconds=None, p95_seconds=None, short_count=0
            )
            for label in p.SEGMENT_LABELS
        },
    )
    return p.AnalysisFacts(
        context=p.RunContext(
            run_kind=RunKind.LIVE, platform="upload", git_sha=None, created_ms=T0, registered_ms=T0 + 30000
        ),
        outcome=Outcome.FAILED,
        terminal_ms=T0 + 90000,
        as_of_ms=T0 + 90000,
        duration_seconds=None,
        stages=p.StageTimes(extract_started_ms=T0 + 30000),
        classifier=_live_classifier(()),
        chunks=p.ChunkFacts(total=0, done=0, failed=0, wall_seconds=(), recovery_restarts=0),
        tracks=p.TrackFacts(
            candidates=0, auto_titled=0, with_suggestions=0, suggestions_total=0, candidate_scores=()
        ),
        loudness_values=None,
        resource=None,
        resource_supported=False,
        segments=p.SegmentFacts(
            post_merge=post, loudness=p.LoudnessFacts(expected=None, actual=None, delta=None)
        ),
        recognition=None,
    )


def backfill_facts() -> p.AnalysisFacts:
    return p.AnalysisFacts(
        context=p.RunContext(
            run_kind=RunKind.BACKFILL,
            platform="youtube",
            git_sha="0123abc",
            created_ms=T0,
            registered_ms=T0 + 2592000000,
        ),
        outcome=Outcome.PARTIAL,
        terminal_ms=T0 + 270000,
        as_of_ms=T0 + 2592000000,
        duration_seconds=25.4,
        stages=p.StageTimes(),
        classifier=p.ClassifierFacts(models=("panns@1",), is_stub=False),
        chunks=p.ChunkFacts(total=2, done=1, failed=1),
        tracks=p.TrackFacts(
            candidates=2,
            auto_titled=0,
            with_suggestions=1,
            suggestions_total=3,
            candidate_scores=(0.42, None),
        ),
        loudness_values=26,
        resource=None,
        resource_supported=False,
        segments=p.SegmentFacts(
            post_merge=f1_measurement(),
            loudness=p.LoudnessFacts(expected=26, actual=26, delta=0),
            failed_chunk_seconds=5.0,
        ),
        recognition=None,
    )
