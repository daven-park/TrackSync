import ast
import inspect
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError
from recognition_facts_fixtures import CATALOG, live_full_stats, off_stats, reports
from tracking_payload_fixtures import live_full_facts

from setlister.pipeline import recognition_facts as adapter
from setlister.recognition.candidates import RecognitionMode, SkipReason
from setlister.recognition.runtime import RuntimeStatus
from setlister.tracking.payload import RUNTIME_STATUSES, RecognitionFacts, RuntimeFacts

pytestmark = pytest.mark.unit


def test_e_value_sets_match_the_102_literals() -> None:
    assert tuple(s.value for s in RuntimeStatus) == RUNTIME_STATUSES
    assert get_args(RuntimeFacts.model_fields["status"].annotation) == RUNTIME_STATUSES
    skipped = get_args(RecognitionFacts.model_fields["skipped"].annotation)[0]
    skip_key = get_args(skipped)[0]
    assert {s.value for s in SkipReason} == set(get_args(skip_key))
    assert {m.value for m in RecognitionMode} == set(
        get_args(RecognitionFacts.model_fields["mode"].annotation)
    )


@pytest.mark.parametrize("status", list(RuntimeStatus))
def test_runtime_report_becomes_runtime_facts_without_the_model(status: RuntimeStatus) -> None:
    report = reports()[status]
    result = adapter.runtime_facts(report)
    assert result.model_dump() == {
        "status": status.value,
        "load_seconds": report.load_seconds,
        "memory_bytes_after_load": report.memory_bytes_after_load,
        "failure": report.failure,
    }
    assert type(result.status) is str
    assert "model" not in RuntimeFacts.model_fields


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
    assert _imports(path) == {
        "setlister.recognition.candidates",
        "setlister.recognition.runtime",
        "setlister.tracking.payload",
    }
    for package, other in (("tracking", "recognition"), ("recognition", "tracking")):
        for source in (path.parents[1] / package).rglob("*.py"):
            for module in _imports(source):
                for forbidden in (other, "pipeline"):
                    assert module.split(".")[:2] != ["setlister", forbidden], source
                    assert module.lstrip(".").split(".")[0] != forbidden, source


def test_off_stats_keep_only_candidates_and_runtime() -> None:
    ready = reports()[RuntimeStatus.READY]
    assert adapter.recognition_facts(off_stats(), ready, catalog_sha256=CATALOG) == RecognitionFacts(
        mode="off", candidates=2, runtime=adapter.runtime_facts(ready)
    )
    assert adapter.recognition_facts(off_stats(), None) == RecognitionFacts(mode="off", candidates=2)


def test_suggest_stats_carry_string_skip_keys_and_tuple_windows() -> None:
    result = adapter.recognition_facts(
        live_full_stats(), reports()[RuntimeStatus.READY], catalog_sha256=CATALOG
    )
    assert result == live_full_facts().recognition
    assert result.skipped is not None
    assert all(type(k) is str for k in result.skipped)
    assert isinstance(result.window_seconds, tuple)
    assert result.window_seconds == (1.0, 3.0)
    without_runtime = adapter.recognition_facts(live_full_stats(), None)
    assert without_runtime.runtime is None
    assert without_runtime.catalog_sha256 is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("failure", "ValueError: C:/secret/path"),
        ("failure", "valueError"),
        ("failure", "_Private"),
        ("load_seconds", float("nan")),
        ("load_seconds", -1.0),
        ("model", "C:/bundle@x"),
        ("model", "Clews@1"),
        ("skipped", {SkipReason.NO_WINDOW: 0, SkipReason.EMPTY: 1}),
        ("window_seconds", [1.0, float("nan")]),
        ("window_seconds", [-0.5]),
        ("catalog_sha256", "cd" * 31),
        ("catalog_sha256", "CD" * 32),
    ],
)
def test_structural_violations_raise_validation_error(field: str, value: object) -> None:
    stats = live_full_stats()
    report = reports()[RuntimeStatus.BUNDLE_INVALID]
    catalog = CATALOG
    if field in {"failure", "load_seconds"}:
        report = report.model_copy(update={field: value})
        with pytest.raises(ValidationError):
            adapter.runtime_facts(report)
    elif field == "catalog_sha256":
        assert isinstance(value, str)
        catalog = value
    else:
        stats = stats.model_copy(update={field: value})
    with pytest.raises(ValidationError):
        adapter.recognition_facts(stats, report, catalog_sha256=catalog)


def test_off_drops_an_invalid_catalog_hash() -> None:
    assert adapter.recognition_facts(off_stats(), None, catalog_sha256="cd" * 31).catalog_sha256 is None


def test_adapter_signatures_accept_no_paths_config_or_messages() -> None:
    params = inspect.signature(adapter.recognition_facts).parameters
    runtime_params = inspect.signature(adapter.runtime_facts).parameters
    assert tuple(params) == ("stats", "runtime", "catalog_sha256")
    assert tuple(runtime_params) == ("report",)
    for param in (params["stats"], params["runtime"], runtime_params["report"]):
        assert param.kind is inspect.Parameter.POSITIONAL_OR_KEYWORD
        assert param.default is inspect.Parameter.empty
    assert params["catalog_sha256"].kind is inspect.Parameter.KEYWORD_ONLY
    assert params["catalog_sha256"].default is None
