import ast
from pathlib import Path
from typing import get_args

import pytest
from recognition_facts_fixtures import reports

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
    assert _imports(path) <= {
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
