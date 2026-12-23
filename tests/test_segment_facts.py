import ast
from math import copysign, inf, isfinite, nan
from pathlib import Path

import pytest
from pydantic import ValidationError
from segment_facts_fixtures import f1_spans, regression_spans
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
