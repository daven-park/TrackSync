import ast
from math import copysign, inf, isfinite, nan
from pathlib import Path

import pytest
from pydantic import ValidationError
from segment_facts_fixtures import CHUNKS, OVERLAPPING_DONE, f1_spans, regression_spans, scale_inputs
from tracking_payload_fixtures import f1_measurement

from setlister.pipeline import segment_facts as adapter
from setlister.segmentation.coverage import segment_coverage
from setlister.tracking.payload import CoverageFacts, LoudnessFacts

pytestmark = pytest.mark.unit


def test_f1_measurement_matches_the_102_hand_values() -> None:
    actual = adapter.measurement_facts(f1_spans(), 25.4)
    expected = f1_measurement()
    labels = {"singing", "humming", "bgm", "talk"}
    assert actual.coverage.labels.keys() == actual.span_statistics.keys() == labels
    assert actual.coverage.model_dump(exclude={"labels"}) == pytest.approx(
        expected.coverage.model_dump(exclude={"labels"}), abs=1e-9, rel=0
    )
    for label in labels:
        assert actual.coverage.labels[label].model_dump() == pytest.approx(
            expected.coverage.labels[label].model_dump(), abs=1e-9, rel=0
        )
        stats = actual.span_statistics[label]
        reference = expected.span_statistics[label]
        assert stats.count == reference.count
        assert stats.short_count == reference.short_count
        assert stats.model_dump() == pytest.approx(reference.model_dump(), abs=1e-9, rel=0)


def test_loudness_keeps_its_signed_delta() -> None:
    assert adapter.loudness_facts(26, 25.4) == LoudnessFacts(expected=26, actual=26, delta=0)
    assert adapter.loudness_facts(25, 25.4) == LoudnessFacts(expected=26, actual=25, delta=-1)
    assert adapter.loudness_facts(None, 25.4) == LoudnessFacts(expected=26, actual=None, delta=None)
    assert adapter.loudness_facts(26, None) == LoudnessFacts(expected=None, actual=26, delta=None)


_FIELDS = (
    "out_of_range_seconds",
    "unclassified_seconds",
    "same_label_duplicate_seconds",
    "cross_label_duplicate_seconds",
    "duplicate_excess_seconds",
)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        (field, v)
        for field in _FIELDS
        for v in (-1e-6, -3.552713678800501e-15, -0.0, 0.0, 1e-15, None, -1.0000001e-6, -1.0, nan, inf, -inf)
    ]
    + [("covered_seconds", -1e-9)],
)
def test_subtraction_residues_become_zero_only_inside_the_tolerance(name: str, value: float | None) -> None:
    coverage = segment_coverage(f1_spans(), 25.4).model_copy(update={name: value})
    if name == "covered_seconds" or (value is not None and (not isfinite(value) or value < -1e-6)):
        with pytest.raises(ValidationError):
            adapter.coverage_facts(coverage)
        return
    result = adapter.coverage_facts(coverage).model_dump()[name]
    expected = 0.0 if value in (-1e-6, -3.552713678800501e-15) else value
    assert result == expected
    if expected == 0.0:
        assert copysign(1, result) == copysign(1, expected)


def test_regression_residue_no_longer_fails_validation() -> None:
    coverage = segment_coverage(regression_spans(), 17.8)
    assert coverage.same_label_duplicate_seconds == -3.552713678800501e-15
    assert coverage.duplicate_excess_seconds == 3.299999999999997
    assert coverage.cross_label_duplicate_seconds == 3.3000000000000007
    raw = coverage.model_dump(mode="json")
    with pytest.raises(ValidationError):
        CoverageFacts.model_validate(raw)
    facts = adapter.coverage_facts(coverage)
    assert facts.same_label_duplicate_seconds == 0.0
    assert facts.model_dump() == {**raw, "same_label_duplicate_seconds": 0.0}


def _imports(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.add("." * node.level + (node.module or ""))
            if node.module == "setlister" or (node.level >= 2 and not node.module):
                modules.update(f"setlister.{alias.name}" for alias in node.names)
    return modules


def test_adapter_imports_and_dependency_direction() -> None:
    path = Path(adapter.__file__)
    assert _imports(path) <= {
        "math",
        "collections.abc",
        "setlister.segmentation.coverage",
        "setlister.segmentation.spans",
        "setlister.pipeline.segment_audit",
        "setlister.tracking.payload",
    }
    for package in ("tracking", "segmentation"):
        for source in (path.parents[1] / package).rglob("*.py"):
            for module in _imports(source):
                assert module.split(".")[:2] != ["setlister", "pipeline"], source
                assert module.lstrip(".").split(".")[0] != "pipeline", source


@pytest.mark.parametrize(
    ("case", "failed", "processed"),
    [
        ("P1", 3.8, 0.2),
        ("P2", 3.4, 1.5),
        ("P3", 4.0, 0.0),
        ("P4", 5.0, 1.5),
        ("P5", 0.0, 1.5),
        ("P6", 0.0, 1.5),
        ("P7", 3.3, 0.5),
        ("P8", 4.9, 1.5),
        ("P9", 0.0, 1.5),
        ("E1", 2.0, 8.0),
        ("E6", 0.0, 1.5),
    ],
)
def test_failed_and_processed_unclassified_match_the_hand_table(
    case: str, failed: float, processed: float
) -> None:
    facts = adapter.segment_facts(
        post_merge=() if case == "E1" else f1_spans(),
        pre_merge=None,
        chunks=CHUNKS[case],
        duration_seconds=10.0 if case == "E1" else 25.4,
        loudness_length=None,
    )
    assert facts.failed_chunk_seconds == pytest.approx(failed, abs=1e-9, rel=0)
    assert facts.processed_unclassified_seconds is not None
    assert facts.processed_unclassified_seconds >= 0.0
    assert facts.processed_unclassified_seconds == pytest.approx(processed, abs=1e-9, rel=0)
    assert facts.post_merge.coverage.unclassified_seconds == pytest.approx(
        10.0 if case == "E1" else 1.5, abs=1e-9, rel=0
    )


@pytest.mark.parametrize(
    ("case", "duration"),
    [
        ("E2", 25.4),
        ("E3-start", 25.4),
        ("E3-end", 25.4),
        pytest.param("P5", None, id="E4"),
        pytest.param("P5", 0.0, id="E5-zero"),
        pytest.param("P5", -1.0, id="E5-negative"),
        pytest.param("P5", nan, id="E5-nan"),
        pytest.param("P5", inf, id="E5-inf"),
    ],
)
def test_missing_chunks_bounds_or_duration_leave_both_values_missing(
    case: str, duration: float | None
) -> None:
    spans = f1_spans()
    facts = adapter.segment_facts(
        post_merge=spans, pre_merge=None, chunks=CHUNKS[case], duration_seconds=duration, loudness_length=None
    )
    assert facts.failed_chunk_seconds is None
    assert facts.processed_unclassified_seconds is None
    coverage = segment_coverage(spans, duration)
    assert adapter.processed_unclassified_seconds(spans, coverage, None) is None
    if case == "P5":
        assert facts.post_merge.coverage.duration_seconds is None
        assert adapter.processed_unclassified_seconds(spans, coverage, ()) is None


@pytest.mark.parametrize("include_pre", [True, False])
def test_segment_facts_assembles_post_pre_and_loudness(include_pre: bool) -> None:
    facts = adapter.segment_facts(
        post_merge=f1_spans(),
        pre_merge=f1_spans() if include_pre else None,
        chunks=OVERLAPPING_DONE,
        duration_seconds=25.4,
        loudness_length=26,
    )
    expected = adapter.measurement_facts(f1_spans(), 25.4)
    assert facts.post_merge == expected
    assert facts.pre_merge == (expected if include_pre else None)
    assert facts.loudness == LoudnessFacts(expected=26, actual=26, delta=0)
    assert facts.failed_chunk_seconds == pytest.approx(0.0, abs=1e-9, rel=0)
    assert facts.processed_unclassified_seconds == pytest.approx(1.5, abs=1e-9, rel=0)


def test_processed_unclassified_scales_with_failed_windows() -> None:
    spans, chunks = scale_inputs()
    facts = adapter.segment_facts(
        post_merge=spans, pre_merge=None, chunks=chunks, duration_seconds=43200.0, loudness_length=None
    )
    assert facts.failed_chunk_seconds == pytest.approx(21600.0, abs=1e-6, rel=0)
    assert facts.post_merge.coverage.unclassified_seconds == pytest.approx(21600.0, abs=1e-6, rel=0)
    assert facts.processed_unclassified_seconds == pytest.approx(10800.0, abs=1e-6, rel=0)
