from pathlib import Path

import pytest
from tracking_payload_fixtures import T0, backfill_facts, live_full_facts, upload_failed_facts

from setlister.tracking.batch import Metric, split_batch
from setlister.tracking.outbox import (
    EnqueueResult,
    RunKind,
    RunOpening,
    TerminalEvent,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.payload import AnalysisFacts, build_run_payload

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("largest", [False, True], ids=["live_full", "largest"])
def test_largest_payload_fits_one_batch(largest: bool) -> None:
    facts = live_full_facts()
    if largest:
        data = facts.model_dump()
        data["classifier"]["models"] = tuple(f"{c * 32}@{'1' * 16}" for c in "dcba")
        facts = AnalysisFacts.model_validate(data)

    payload = build_run_payload(facts)
    record = payload.record
    tags = {**record.tags, "tracksync.outcome": payload.outcome.value}
    metrics = [
        Metric(key=m.key, value=m.value, timestamp=payload.end_time_ms, step=0) for m in record.metrics
    ]
    requests = split_batch(record.params, tags, metrics, run_id="r1")

    assert len(requests) == 1
    assert requests[0].params == record.params
    assert requests[0].tags == tags
    assert requests[0].metrics == metrics
    assert len(record.params) == 15
    assert len(record.tags) == 10
    assert len(record.metrics) == 126
    assert payload.missing == {"chunks.retries": "not_measured"}
    values = [*record.params.values(), *tags.values()]
    assert all(len(value) <= 250 for value in values)
    model = record.params["classifier.model"]
    if largest:
        assert model == "+".join(sorted(facts.classifier.models))
        assert len(model) == 199 == max(map(len, values))
    else:
        assert model == "panns@1"


def _enqueue(outbox: TrackingOutbox, key: str, facts: AnalysisFacts) -> tuple[EnqueueResult, TerminalEvent]:
    payload = build_run_payload(facts)
    opening = RunOpening(
        analysis_key=key,
        run_kind=facts.context.run_kind,
        run_name=f"analysis-{key[:8]}",
        start_time_ms=facts.context.registered_ms,
        tags=payload.opening_tags,
    )
    terminal = TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)
    return outbox.add_terminal(opening, terminal, now_ms=facts.as_of_ms), terminal


def test_payload_enters_the_outbox_once(tmp_path: Path) -> None:
    cases = (
        (live_full_facts, "0123456789abcdef" * 2, RunKind.LIVE, T0 + 60000),
        (upload_failed_facts, "1" * 32, RunKind.LIVE, T0 + 30000),
        (backfill_facts, "2" * 32, RunKind.BACKFILL, T0 + 2592000000),
    )
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        outbox = TrackingOutbox(engine)
        for make_facts, key, kind, start in cases:
            facts = make_facts()
            assert facts.context.run_kind == kind
            assert facts.context.registered_ms == start
            result, first = _enqueue(outbox, key, facts)
            assert result == EnqueueResult.ADDED
            duplicate, _ = _enqueue(outbox, key, make_facts())
            assert duplicate == EnqueueResult.DUPLICATE

            data = facts.model_dump()
            data["tracks"]["suggestions_total"] += 1
            conflict, _ = _enqueue(outbox, key, AnalysisFacts.model_validate(data))
            assert conflict == EnqueueResult.CONFLICT
            assert [event.terminal for event in outbox.events(key) if event.kind == "terminal"] == [first]

        for _, key, kind, start in cases:
            snapshot = outbox.snapshot(key)
            assert snapshot is not None
            assert snapshot.opening.run_kind == kind
            assert snapshot.opening.start_time_ms == start
    finally:
        engine.dispose()
