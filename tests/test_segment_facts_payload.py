import pytest
from segment_facts_fixtures import OVERLAPPING_DONE, REGRESSION_DONE, f1_spans, regression_spans
from tracking_payload_fixtures import live_full_facts

from setlister.pipeline.segment_facts import segment_facts
from setlister.tracking.payload import RunPayload, build_run_payload

pytestmark = pytest.mark.unit


def _segment_metrics(payload: RunPayload) -> dict[str, float]:
    return {
        metric.key: metric.value
        for metric in payload.record.metrics
        if metric.key.startswith(("seg_", "pre_seg_"))
    }


def test_adapter_facts_reproduce_the_live_full_segment_metrics() -> None:
    live = live_full_facts()
    segments = segment_facts(
        post_merge=f1_spans(),
        pre_merge=f1_spans(),
        chunks=OVERLAPPING_DONE,
        duration_seconds=25.4,
        loudness_length=26,
    )
    reference = build_run_payload(live)
    adapted = build_run_payload(live.model_copy(update={"segments": segments}))
    expected = _segment_metrics(reference)
    actual = _segment_metrics(adapted)
    assert actual.keys() == expected.keys()
    assert actual == pytest.approx(expected, abs=1e-9, rel=0)
    assert adapted.missing == reference.missing == {"chunks.retries": "not_measured"}


def test_regression_residue_records_a_zero_duplicate_metric() -> None:
    segments = segment_facts(
        post_merge=regression_spans(),
        pre_merge=regression_spans(),
        chunks=REGRESSION_DONE,
        duration_seconds=17.8,
        loudness_length=18,
    )
    facts = live_full_facts().model_copy(
        update={"duration_seconds": 17.8, "loudness_values": 18, "segments": segments}
    )
    payload = build_run_payload(facts)
    metrics = _segment_metrics(payload)
    assert metrics["seg_dup_same_s"] == 0.0
    assert metrics["pre_seg_dup_same_s"] == 0.0
    assert {k: v for k, v in payload.missing.items() if k.startswith("seg.")} == {
        "seg.len.singing": "no_values",
        "seg.len.humming": "no_values",
    }
