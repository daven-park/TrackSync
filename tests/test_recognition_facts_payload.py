import pytest
from recognition_facts_fixtures import CATALOG, live_full_stats, off_stats, reports, suggest_stats
from tracking_payload_fixtures import live_full_facts

from setlister.pipeline.recognition_facts import recognition_facts
from setlister.recognition.candidates import RecognitionStats
from setlister.recognition.runtime import RuntimeStatus
from setlister.tracking.payload import RecognitionFacts, RunPayload, build_run_payload

pytestmark = pytest.mark.unit


def _payload(facts: RecognitionFacts) -> RunPayload:
    return build_run_payload(live_full_facts().model_copy(update={"recognition": facts}))


def _recognition(
    payload: RunPayload,
) -> tuple[dict[str, float], dict[str, str], dict[str, str], dict[str, str]]:
    record = payload.record
    return (
        {m.key: m.value for m in record.metrics if m.key.startswith("recognition.")},
        {k: v for k, v in record.params.items() if k.startswith("recognition.") or k == "catalog"},
        {k: v for k, v in record.tags.items() if k.startswith("recognition.")},
        {k: v.value for k, v in payload.missing.items() if k.startswith("recognition.") or k == "catalog"},
    )


def test_adapter_facts_reproduce_the_live_full_recognition_record() -> None:
    facts = recognition_facts(live_full_stats(), reports()[RuntimeStatus.READY], catalog_sha256=CATALOG)
    actual = _payload(facts)
    original = build_run_payload(live_full_facts())
    assert _recognition(actual) == _recognition(original)
    assert actual.missing == original.missing == {"chunks.retries": "not_measured"}


_OFF_MISSING = dict.fromkeys(
    ("catalog", "recognition.model", "recognition.top_k", "recognition.counts", "recognition.window"),
    "not_applicable",
)
_LOAD = "recognition.load_seconds"
_MEMORY = "recognition.memory_mib_after_load"
_NO_RUNTIME = dict.fromkeys(("recognition.runtime", _LOAD, _MEMORY), "not_measured")
_LOADED = {_LOAD: 4.0, _MEMORY: 1024.0}
_OFF = {"recognition.mode": "off"}
_SUGGEST = {"recognition.mode": "suggest", "recognition.model": "clews_raw@045", "recognition.top_k": "3"}
_WITH_CATALOG = {**_SUGGEST, "catalog": CATALOG}
_CANDIDATES = {"recognition.candidates": 2.0}
_LIVE_COUNTS = {
    **_CANDIDATES,
    "recognition.ranked": 1.0,
    "recognition.skipped.no_window": 0.0,
    "recognition.skipped.empty": 1.0,
    "recognition.skipped.failed": 0.0,
    "recognition.suggestions_saved": 3.0,
}
_LIVE_WINDOWS = {"p50": 2.0, "p95": 2.9, "max": 3.0, "sum": 4.0}


@pytest.mark.parametrize(
    ("stats", "status", "failure", "params", "metrics", "windows", "missing"),
    [
        *[
            pytest.param(
                off_stats(),
                status,
                failure,
                _OFF,
                _CANDIDATES,
                {},
                {**_OFF_MISSING, _LOAD: "not_applicable", _MEMORY: "not_applicable"},
                id=f"off-{status}",
            )
            for status, failure in (
                (RuntimeStatus.OFF, "none"),
                (RuntimeStatus.RIGHTS_UNCONFIRMED, "none"),
                (RuntimeStatus.BUNDLE_MISSING, "none"),
                (RuntimeStatus.PENDING, "none"),
                (RuntimeStatus.BUNDLE_INVALID, "ValueError"),
            )
        ],
        pytest.param(
            off_stats(),
            RuntimeStatus.LOAD_FAILED,
            "IsolatedRankerError",
            _OFF,
            {**_CANDIDATES, _LOAD: 1.5},
            {},
            {**_OFF_MISSING, _MEMORY: "not_measured"},
            id="off-load_failed",
        ),
        *[
            pytest.param(
                off_stats(),
                status,
                "none",
                _OFF,
                {**_CANDIDATES, **_LOADED},
                {},
                _OFF_MISSING,
                id=f"off-{status}",
            )
            for status in (RuntimeStatus.READY, RuntimeStatus.TIMED_OUT)
        ],
        pytest.param(
            off_stats(),
            None,
            None,
            _OFF,
            _CANDIDATES,
            {},
            {**_OFF_MISSING, **_NO_RUNTIME},
            id="off-no-runtime",
        ),
        pytest.param(
            suggest_stats(2, 0, (2, 0, 0), 0, ()),
            RuntimeStatus.READY,
            "none",
            _WITH_CATALOG,
            {
                **_CANDIDATES,
                **_LOADED,
                "recognition.ranked": 0.0,
                "recognition.skipped.no_window": 2.0,
                "recognition.skipped.empty": 0.0,
                "recognition.skipped.failed": 0.0,
                "recognition.suggestions_saved": 0.0,
            },
            {},
            {"recognition.window": "no_values"},
            id="no-windows",
        ),
        pytest.param(
            suggest_stats(3, 1, (0, 0, 2), 3, (1.0, 30.0, 0.0)),
            RuntimeStatus.TIMED_OUT,
            "none",
            _WITH_CATALOG,
            {
                **_LIVE_COUNTS,
                **_LOADED,
                "recognition.candidates": 3.0,
                "recognition.skipped.empty": 0.0,
                "recognition.skipped.failed": 2.0,
            },
            {"p50": 1.0, "p95": 27.1, "max": 30.0, "sum": 31.0},
            {},
            id="mid-run-timeout",
        ),
        pytest.param(
            live_full_stats(),
            RuntimeStatus.READY,
            "none",
            _SUGGEST,
            {**_LIVE_COUNTS, **_LOADED},
            _LIVE_WINDOWS,
            {"catalog": "not_measured"},
            id="no-catalog",
        ),
        pytest.param(
            live_full_stats(),
            None,
            None,
            _WITH_CATALOG,
            _LIVE_COUNTS,
            _LIVE_WINDOWS,
            _NO_RUNTIME,
            id="suggest-no-runtime",
        ),
        pytest.param(
            suggest_stats(3, 1, (0, 1, 0), 3, (1.0, 3.0)),
            RuntimeStatus.READY,
            "none",
            _WITH_CATALOG,
            {"recognition.candidates": 3.0, **_LOADED},
            _LIVE_WINDOWS,
            {"recognition.counts": "inconsistent"},
            id="inconsistent-counts",
        ),
    ],
)
def test_adapter_facts_produce_the_102_missing_and_tags(
    stats: RecognitionStats,
    status: RuntimeStatus | None,
    failure: str | None,
    params: dict[str, str],
    metrics: dict[str, float],
    windows: dict[str, float],
    missing: dict[str, str],
) -> None:
    report = reports()[status] if status is not None else None
    if missing.get("catalog") == "not_measured":
        facts = recognition_facts(stats, report)
    else:
        facts = recognition_facts(stats, report, catalog_sha256=CATALOG)
    actual, actual_params, tags, actual_missing = _recognition(_payload(facts))
    assert actual_missing == missing
    assert actual_params == params
    assert tags == (
        {} if status is None else {"recognition.runtime_status": status.value, "recognition.failure": failure}
    )
    for key, value in windows.items():
        assert actual.pop(f"recognition.window_seconds.{key}") == pytest.approx(value, abs=1e-9, rel=0)
    assert actual == metrics
