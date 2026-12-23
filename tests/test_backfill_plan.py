import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest
from backfill_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    T0,
    UPLOAD_KEY,
    backfill_facts,
    live_facts,
    memory_db,
    seed_s1,
    seed_s2,
    upload_live_facts,
)
from pydantic import ValidationError

from setlister.pipeline import backfill_plan
from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    read_analysis_snapshot,
    snapshot_artifact_facts,
)
from setlister.pipeline.backfill_plan import ArtifactStatus, assemble_run
from setlister.tracking.artifacts import ArtifactFacts, ArtifactPrivacyError, build_artifact_bundle
from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import AnalysisFacts, build_run_payload
from setlister.tracking.spool import encode_artifact_facts

pytestmark = pytest.mark.unit


@pytest.fixture
def s1() -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s1(session, uid))
        assert snapshot is not None
        return snapshot


@pytest.fixture(params=[LIVE_KEY, BACKFILL_KEY, UPLOAD_KEY])
def case(
    request: pytest.FixtureRequest, s1: AnalysisSnapshot
) -> tuple[AnalysisSnapshot, AnalysisFacts, str, int]:
    if request.param == LIVE_KEY:
        return s1, live_facts(s1), LIVE_KEY, T0 + 60000
    if request.param == BACKFILL_KEY:
        return s1, backfill_facts(s1), BACKFILL_KEY, T0
    with memory_db() as (_, session, uid):
        s2 = read_analysis_snapshot(session, seed_s2(session, uid))
        assert s2 is not None
        return s2, upload_live_facts(s2), UPLOAD_KEY, T0 + 30000


def test_assemble_run_matches_the_payload_and_bundle(
    case: tuple[AnalysisSnapshot, AnalysisFacts, str, int],
) -> None:
    snapshot, facts, key, start = case
    plan = assemble_run(snapshot, facts, analysis_key=key, start_time_ms=start)
    payload = build_run_payload(facts)
    assert plan.opening.tags == payload.opening_tags
    assert plan.opening.start_time_ms == start
    assert plan.opening.run_name == f"analysis-{key[:8]}"
    assert plan.opening.run_kind == (RunKind.BACKFILL if key == BACKFILL_KEY else RunKind.LIVE)
    assert plan.terminal.record == payload.record
    assert plan.terminal.end_time_ms == T0 + (90000 if key == UPLOAD_KEY else 270000)
    assert plan.missing == payload.missing
    assert plan.artifact_status == ArtifactStatus.READY
    expected = snapshot_artifact_facts(snapshot, facts, analysis_key=key)
    assert plan.artifacts == expected
    assert plan.bundle == build_artifact_bundle(expected)
    if key == UPLOAD_KEY:
        assert len(plan.missing) == 44
        assert len(plan.bundle.missing) == 4
    else:
        reason = "not_measured" if key == LIVE_KEY else "not_recorded_at_analysis_time"
        assert len(plan.missing) == 32
        assert set(plan.missing.values()) == {reason}
        assert plan.bundle.missing == {"plots/distributions.svg#chunk_wall": reason}


def test_assembled_run_passes_the_spool_consistency_check(
    case: tuple[AnalysisSnapshot, AnalysisFacts, str, int],
) -> None:
    snapshot, facts, key, start = case
    plan = assemble_run(snapshot, facts, analysis_key=key, start_time_ms=start)
    assert plan.artifacts is not None
    encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)


@pytest.mark.parametrize("status", [ArtifactStatus.INVALID_INPUT, ArtifactStatus.PRIVACY_REFUSED])
def test_artifact_failures_keep_the_run(
    s1: AnalysisSnapshot, status: ArtifactStatus, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(artifacts: ArtifactFacts) -> None:
        raise ArtifactPrivacyError

    if status == ArtifactStatus.INVALID_INPUT:
        s1 = s1.model_copy(update={"loudness": (50, 101)})
    else:
        monkeypatch.setattr(backfill_plan, "build_artifact_bundle", refuse)
    facts = live_facts(s1)
    plan = assemble_run(s1, facts, analysis_key=LIVE_KEY, start_time_ms=T0 + 60000)
    assert plan.artifact_status == status
    assert plan.bundle is None
    assert plan.artifacts is None
    assert plan.terminal.record == build_run_payload(facts).record


@pytest.mark.parametrize("key", ["ABC", "0" * 31, "A" * 32])
def test_invalid_analysis_key_is_refused(s1: AnalysisSnapshot, key: str) -> None:
    with pytest.raises(ValueError, match="^analysis key must be 32 lowercase hex characters$"):
        assemble_run(s1, live_facts(s1), analysis_key=key, start_time_ms=T0 + 60000)


def test_invalid_model_is_refused_before_assembly(s1: AnalysisSnapshot) -> None:
    segment = s1.segments[0].model_copy(update={"model": "PANNs@1.0"})
    with pytest.raises(ValidationError):
        live_facts(s1.model_copy(update={"segments": (segment,)}))


def test_plan_module_imports_and_dependency_direction() -> None:
    path = Path(backfill_plan.__file__)
    root = path.parents[1]

    def imports(source: Path) -> set[str]:
        package = ".".join(source.parent.relative_to(root.parent).parts)
        names: set[str] = set()
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = resolve_name("." * node.level + (node.module or ""), package)
                names.update(f"{module}.{alias.name}" for alias in node.names)
        return names

    assert imports(path) == {
        "enum.StrEnum",
        "re",
        "pydantic.BaseModel",
        "pydantic.ConfigDict",
        "pydantic.ValidationError",
        "setlister.pipeline.analysis_snapshot.AnalysisSnapshot",
        "setlister.pipeline.analysis_snapshot.snapshot_artifact_facts",
        "setlister.tracking.artifacts.ArtifactBundle",
        "setlister.tracking.artifacts.ArtifactFacts",
        "setlister.tracking.artifacts.ArtifactPrivacyError",
        "setlister.tracking.artifacts.build_artifact_bundle",
        "setlister.tracking.outbox.RunOpening",
        "setlister.tracking.outbox.TerminalEvent",
        "setlister.tracking.payload.AnalysisFacts",
        "setlister.tracking.payload.MissingReason",
        "setlister.tracking.payload.build_run_payload",
    }
    for directory in ("api", "ingest", "db", "tracking", "segmentation", "recognition"):
        for source in (root / directory).rglob("*.py"):
            assert not any(name.startswith("setlister.pipeline.backfill") for name in imports(source)), source
