import ast
import json
from importlib.util import resolve_name
from pathlib import Path

import pytest
from backfill_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    PATH_TOKEN,
    REGISTERED_MS,
    SALT,
    SECRET,
    T0,
    UPLOAD_KEY,
    backfill_facts,
    live_facts,
    memory_db,
    seed_s0,
    seed_s1,
    seed_s2,
    snapshot_with_segments,
    upload_live_facts,
)
from pydantic import ValidationError

from setlister.pipeline import backfill_plan
from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    read_analysis_snapshot,
    snapshot_analysis_facts,
    snapshot_artifact_facts,
)
from setlister.pipeline.backfill_plan import (
    ArtifactStatus,
    BackfillRefusal,
    BackfillRefused,
    RunPlan,
    assemble_run,
    backfill_analysis_facts,
)
from setlister.tracking.artifacts import (
    ARTIFACT_FILES,
    ArtifactFacts,
    ArtifactPrivacyError,
    build_artifact_bundle,
    canonical_json,
)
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
        "setlister.pipeline.analysis_snapshot.UnmergedSegmentsError",
        "setlister.pipeline.analysis_snapshot.epoch_ms",
        "setlister.pipeline.analysis_snapshot.snapshot_analysis_facts",
        "setlister.pipeline.analysis_snapshot.snapshot_artifact_facts",
        "setlister.tracking.artifacts.ArtifactBundle",
        "setlister.tracking.artifacts.ArtifactFacts",
        "setlister.tracking.artifacts.ArtifactPrivacyError",
        "setlister.tracking.artifacts.build_artifact_bundle",
        "setlister.tracking.artifacts.canonical_json",
        "setlister.tracking.outbox.RunKind",
        "setlister.tracking.outbox.RunOpening",
        "setlister.tracking.outbox.TerminalEvent",
        "setlister.tracking.payload.AnalysisFacts",
        "setlister.tracking.payload.MissingReason",
        "setlister.tracking.payload.build_run_payload",
    }
    for directory in ("api", "ingest", "db", "tracking", "segmentation", "recognition"):
        for source in (root / directory).rglob("*.py"):
            assert not any(name.startswith("setlister.pipeline.backfill") for name in imports(source)), source


def test_backfill_plan_marks_unrecorded_measurements(s1: AnalysisSnapshot) -> None:
    plan = backfill_plan.backfill_plan(s1, analysis_key=BACKFILL_KEY, registered_ms=REGISTERED_MS)
    assert len(plan.missing) == 32
    assert set(plan.missing.values()) == {"not_recorded_at_analysis_time"}
    record = plan.terminal.record
    assert len(record.metrics) == 66
    assert record.metrics == build_run_payload(live_facts(s1)).record.metrics
    tags = plan.opening.tags
    assert tags["tracksync.git_sha"] == "unknown"
    assert tags["tracksync.run_kind"] == "backfill"
    assert tags["tracksync.registered_at"] == "2026-01-31T00:00:00.000+00:00"
    assert tags["tracksync.analysis_created_at"] == "2026-01-01T00:00:00.000+00:00"
    assert record.tags["tracksync.analysis_terminal_at"] == "2026-01-01T00:04:30.000+00:00"
    assert record.tags["tracksync.terminal_at_source"] == "sources.updated_at"
    assert record.tags["tracks.as_of"] == tags["tracksync.registered_at"]
    assert plan.opening.start_time_ms == T0
    assert plan.terminal.end_time_ms == T0 + 270000


def _assert_refused(
    snapshot: AnalysisSnapshot, reason: BackfillRefusal, registered_ms: int = REGISTERED_MS
) -> None:
    with pytest.raises(BackfillRefused) as exc:
        backfill_plan.backfill_plan(snapshot, analysis_key=BACKFILL_KEY, registered_ms=registered_ms)
    assert exc.value.reason == reason
    assert str(exc.value) == reason.value
    assert exc.value.__suppress_context__


def test_empty_segments_are_classifier_undetermined() -> None:
    with memory_db() as (_, session, uid):
        for seed in (seed_s2, seed_s0):
            snapshot = read_analysis_snapshot(session, seed(session, uid))
            assert snapshot is not None
            _assert_refused(snapshot, BackfillRefusal.CLASSIFIER_UNDETERMINED)
            _assert_refused(snapshot, BackfillRefusal.CLASSIFIER_UNDETERMINED, T0)


def test_unmerged_and_invalid_rows_are_refused(s1: AnalysisSnapshot, monkeypatch: pytest.MonkeyPatch) -> None:
    for indices in ((0,), (0, None)):
        snapshot = snapshot_with_segments([(index, "panns@1") for index in indices])
        _assert_refused(snapshot, BackfillRefusal.UNMERGED_SEGMENTS)
        _assert_refused(snapshot.model_copy(update={"segments": ()}), BackfillRefusal.UNMERGED_SEGMENTS, T0)
    invalid = snapshot_with_segments([(None, "PANNs@1.0")])
    _assert_refused(invalid, BackfillRefusal.INVALID_STORED_DATA)
    _assert_refused(invalid, BackfillRefusal.CLOCK_BEFORE_TERMINAL, T0)
    excessive = snapshot_with_segments([(None, f"{letter}@1") for letter in "abcde"])
    _assert_refused(excessive, BackfillRefusal.INVALID_STORED_DATA)
    with pytest.raises(ValueError, match="analysis key"):
        backfill_plan.backfill_plan(s1, analysis_key="ABC", registered_ms=REGISTERED_MS)

    def fail_validation(facts: AnalysisFacts) -> None:
        raise ValidationError.from_exception_data("payload", [])

    monkeypatch.setattr(backfill_plan, "build_run_payload", fail_validation)
    _assert_refused(s1, BackfillRefusal.INVALID_STORED_DATA)


def test_clock_before_terminal_is_refused(s1: AnalysisSnapshot) -> None:
    _assert_refused(s1, BackfillRefusal.CLOCK_BEFORE_TERMINAL, T0 + 269999)
    plan = backfill_plan.backfill_plan(s1, analysis_key=BACKFILL_KEY, registered_ms=T0 + 270000)
    assert plan.terminal.end_time_ms == T0 + 270000


def test_policy_never_claims_stub_or_a_current_git_sha(s1: AnalysisSnapshot) -> None:
    facts = backfill_analysis_facts(s1, registered_ms=REGISTERED_MS)
    assert facts.classifier.is_stub is False
    assert facts.context.git_sha is None
    assert build_run_payload(backfill_facts(s1)).opening_tags["tracksync.git_sha"] == "0123abc"
    stub = snapshot_analysis_facts(
        s1,
        run_kind=RunKind.BACKFILL,
        git_sha=None,
        registered_ms=REGISTERED_MS,
        terminal_ms=T0 + 270000,
        as_of_ms=REGISTERED_MS,
        classifier_is_stub=True,
        resource_supported=False,
    )
    payload = build_run_payload(stub)
    assert len(payload.record.metrics) == 16
    assert list(payload.missing.values()).count("classifier_stub") == 11


@pytest.fixture
def plan(s1: AnalysisSnapshot) -> RunPlan:
    return backfill_plan.backfill_plan(s1, analysis_key=BACKFILL_KEY, registered_ms=REGISTERED_MS)


def test_dry_run_report_has_exactly_the_contract_keys(plan: RunPlan) -> None:
    raw = backfill_plan.render_dry_run(plan)
    report = json.loads(raw)
    assert canonical_json(report) == raw == backfill_plan.render_dry_run(plan)
    assert plan.bundle is not None
    assert report == {
        "artifact_missing": plan.bundle.missing,
        "artifact_status": "ready",
        "artifacts": report["artifacts"],
        "dry_run": True,
        "missing": plan.missing,
        "report_schema": "1",
        "run": plan.opening.model_dump(mode="json"),
        "status": "ready",
        "terminal": plan.terminal.model_dump(mode="json"),
        "timestamps": {
            "analysis_created_at": plan.opening.tags["tracksync.analysis_created_at"],
            "analysis_terminal_at": plan.terminal.record.tags["tracksync.analysis_terminal_at"],
            "as_of": plan.terminal.record.tags["tracks.as_of"],
            "registered_at": plan.opening.tags["tracksync.registered_at"],
        },
    }


def test_dry_run_report_lists_artifact_paths_and_sizes(plan: RunPlan) -> None:
    files = json.loads(backfill_plan.render_dry_run(plan))["artifacts"]
    assert plan.bundle is not None
    assert len(files) == 11
    assert files == [
        {"path": path, "content_type": mime, "bytes": len(file.data), "sha256": file.sha256}
        for (path, mime), file in zip(ARTIFACT_FILES, plan.bundle.files, strict=True)
    ]


def test_dry_run_report_carries_no_private_text(plan: RunPlan) -> None:
    raw = backfill_plan.render_dry_run(plan).decode("ascii")
    for token in (SECRET, SALT, PATH_TOKEN, '"source_id"', '"data"'):
        assert token not in raw


def test_report_without_artifacts(s1: AnalysisSnapshot) -> None:
    invalid = s1.model_copy(update={"loudness": (50, 101)})
    result = backfill_plan.backfill_plan(invalid, analysis_key=BACKFILL_KEY, registered_ms=REGISTERED_MS)
    report = json.loads(backfill_plan.render_dry_run(result))
    assert report["artifact_status"] == "invalid_input"
    assert report["artifacts"] == []
    assert report["artifact_missing"] == {}


@pytest.mark.parametrize("reason", list(BackfillRefusal))
def test_refusal_report_is_the_reason_only(reason: BackfillRefusal) -> None:
    raw = backfill_plan.render_refusal(reason)
    expected = {"reason": reason.value, "report_schema": "1", "status": "refused"}
    assert json.loads(raw) == expected
    assert raw == canonical_json(expected)
