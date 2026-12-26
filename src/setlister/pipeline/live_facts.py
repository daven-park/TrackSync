"""Fill a finished analysis's 110 facts with what its live run measured (specs/111)."""

from setlister.ingest.pipeline import AnalysisTiming
from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, snapshot_analysis_facts
from setlister.pipeline.recognition_facts import recognition_facts
from setlister.pipeline.segment_facts import segment_facts
from setlister.recognition.bundle import CATALOG_SHA256
from setlister.recognition.candidates import RecognitionMode
from setlister.segmentation.spans import MERGE_GAP_SECONDS, MIN_CANDIDATE_SECONDS
from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import AnalysisFacts, ChunkFacts, ClassifierFacts, ResourceFacts, StageTimes

PANNS_CLASSIFIER = "setlister.segmentation.panns.panns_classifier"


class IncompleteTimingError(ValueError):
    """The live timing cannot back a run: no terminal commit or no classifier."""


def _classifier(base: ClassifierFacts, timing: AnalysisTiming) -> ClassifierFacts:
    singing = speech = smooth = None
    if (
        timing.segmenting_started_ms is not None
        and not base.is_stub
        and timing.classifier == PANNS_CLASSIFIER
    ):
        from setlister.segmentation.panns import PANNS_SMOOTH_SECONDS, PANNS_THRESHOLDS

        singing = PANNS_THRESHOLDS.singing
        speech = PANNS_THRESHOLDS.speech
        smooth = float(PANNS_SMOOTH_SECONDS)
    finalizing = timing.finalize_started_ms is not None
    return ClassifierFacts(
        models=base.models,
        is_stub=base.is_stub,
        threshold_singing=singing,
        threshold_speech=speech,
        smooth_seconds=smooth,
        merge_gap_seconds=MERGE_GAP_SECONDS if finalizing else None,
        min_candidate_seconds=MIN_CANDIDATE_SECONDS if finalizing else None,
        chunk_seconds=timing.chunk_seconds,
        chunk_overlap_seconds=timing.chunk_overlap_seconds,
        chunk_workers=timing.chunk_workers,
    )


def live_analysis_facts(
    snapshot: AnalysisSnapshot,
    timing: AnalysisTiming,
    *,
    git_sha: str | None,
    registered_ms: int,
    as_of_ms: int,
) -> AnalysisFacts:
    if timing.terminal_ms is None:
        raise IncompleteTimingError("timing has no terminal commit")
    if timing.classifier_is_stub is None:
        raise IncompleteTimingError("timing has no classifier")
    base = snapshot_analysis_facts(
        snapshot,
        run_kind=RunKind.LIVE,
        git_sha=git_sha,
        registered_ms=registered_ms,
        terminal_ms=timing.terminal_ms,
        as_of_ms=as_of_ms,
        classifier_is_stub=timing.classifier_is_stub,
        resource_supported=timing.resource_supported,
    )
    wall = timing.chunk_wall_seconds
    if wall is not None and len(wall) != base.chunks.total:
        wall = None
    resource = None
    if timing.children_cpu_seconds is not None and timing.children_max_rss_mib is not None:
        resource = ResourceFacts(
            children_cpu_seconds=timing.children_cpu_seconds,
            children_max_rss_mib=timing.children_max_rss_mib,
        )
    recognition = None
    stats = timing.recognition_stats
    if stats is not None:
        recognition = recognition_facts(
            stats,
            timing.recognition_runtime,
            catalog_sha256=CATALOG_SHA256 if stats.mode is RecognitionMode.SUGGEST else None,
        )
    return AnalysisFacts.model_validate(
        base.model_dump()
        | {
            "stages": StageTimes(
                download_started_ms=timing.download_started_ms,
                extract_started_ms=timing.extract_started_ms,
                segmenting_started_ms=timing.segmenting_started_ms,
                finalize_started_ms=timing.finalize_started_ms,
            ),
            "classifier": _classifier(base.classifier, timing),
            "chunks": ChunkFacts(
                total=base.chunks.total,
                done=base.chunks.done,
                failed=base.chunks.failed,
                wall_seconds=wall,
                recovery_restarts=0,
            ),
            "resource": resource,
            "recognition": recognition,
            "segments": segment_facts(
                post_merge=snapshot.segments,
                pre_merge=timing.pre_merge,
                chunks=snapshot.chunks,
                duration_seconds=snapshot.duration_seconds,
                loudness_length=base.loudness_values,
            ),
        }
    )
