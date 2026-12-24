import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, ValidationError

from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    UnmergedSegmentsError,
    epoch_ms,
    snapshot_analysis_facts,
    snapshot_artifact_facts,
)
from setlister.tracking.artifacts import (
    ArtifactBundle,
    ArtifactFacts,
    ArtifactPrivacyError,
    build_artifact_bundle,
    canonical_json,
)
from setlister.tracking.outbox import RunKind, RunOpening, TerminalEvent
from setlister.tracking.payload import AnalysisFacts, MissingReason, build_run_payload


class ArtifactStatus(StrEnum):
    READY = "ready"
    INVALID_INPUT = "invalid_input"  # 104·110 ValidationError (범위 밖 음량, 행 한도 등)
    PRIVACY_REFUSED = "privacy_refused"  # 104 ArtifactPrivacyError


class RunPlan(BaseModel):
    """One analysis's run exactly as a recorder would queue it -- built, never sent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    opening: RunOpening
    terminal: TerminalEvent
    missing: dict[str, MissingReason]
    artifact_status: ArtifactStatus
    artifacts: ArtifactFacts | None
    bundle: ArtifactBundle | None


def assemble_run(
    snapshot: AnalysisSnapshot, facts: AnalysisFacts, *, analysis_key: str, start_time_ms: int
) -> RunPlan:
    if not re.fullmatch(r"[0-9a-f]{32}", analysis_key):
        raise ValueError("analysis key must be 32 lowercase hex characters")

    payload = build_run_payload(facts)
    opening = RunOpening(
        analysis_key=analysis_key,
        run_kind=facts.context.run_kind,
        run_name=f"analysis-{analysis_key[:8]}",
        start_time_ms=start_time_ms,
        tags=payload.opening_tags,
    )
    terminal = TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)

    artifacts: ArtifactFacts | None = None
    bundle: ArtifactBundle | None = None
    try:
        candidate = snapshot_artifact_facts(snapshot, facts, analysis_key=analysis_key)
        bundle = build_artifact_bundle(candidate)
    except ValidationError:
        status = ArtifactStatus.INVALID_INPUT
    except ArtifactPrivacyError:
        status = ArtifactStatus.PRIVACY_REFUSED
    else:
        artifacts = candidate
        status = ArtifactStatus.READY

    return RunPlan(
        opening=opening,
        terminal=terminal,
        missing=payload.missing,
        artifact_status=status,
        artifacts=artifacts,
        bundle=bundle,
    )


class BackfillRefusal(StrEnum):
    USAGE = "usage"
    REGISTRATION_NOT_ENABLED = "registration_not_enabled"
    TRACKING_DISABLED = "tracking_disabled"
    TRACKING_CONFIG_INVALID = "tracking_config_invalid"
    DATABASE_UNAVAILABLE = "database_unavailable"
    NOT_TERMINAL = "not_terminal"  # 없는 id 포함 (110 read_analysis_snapshot이 None)
    INVALID_STORED_DATA = "invalid_stored_data"
    UNMERGED_SEGMENTS = "unmerged_segments"
    CLASSIFIER_UNDETERMINED = "classifier_undetermined"
    CLOCK_BEFORE_TERMINAL = "clock_before_terminal"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    ARTIFACTS_UNAVAILABLE = "artifacts_unavailable"
    LIVE_RUN_EXISTS = "live_run_exists"
    TRACKING_UNREACHABLE = "tracking_unreachable"
    REQUEUE_REFUSED = "requeue_refused"  # D10 -- 명시 재시도 조건 불충족(2.3절 7a, 2.4절)


class BackfillRefused(Exception):
    def __init__(self, reason: BackfillRefusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


def backfill_analysis_facts(snapshot: AnalysisSnapshot, *, registered_ms: int) -> AnalysisFacts:
    if snapshot.segment_stage in ("pre_merge", "mixed"):
        raise BackfillRefused(BackfillRefusal.UNMERGED_SEGMENTS) from None
    if not snapshot.segments:
        raise BackfillRefused(BackfillRefusal.CLASSIFIER_UNDETERMINED) from None
    terminal_ms = epoch_ms(snapshot.updated_at)
    if registered_ms < terminal_ms:
        raise BackfillRefused(BackfillRefusal.CLOCK_BEFORE_TERMINAL) from None
    try:
        return snapshot_analysis_facts(
            snapshot,
            run_kind=RunKind.BACKFILL,
            git_sha=None,
            registered_ms=registered_ms,
            terminal_ms=terminal_ms,
            as_of_ms=registered_ms,
            classifier_is_stub=False,
            resource_supported=False,
        )
    except (ValidationError, UnmergedSegmentsError):
        raise BackfillRefused(BackfillRefusal.INVALID_STORED_DATA) from None


def backfill_plan(snapshot: AnalysisSnapshot, *, analysis_key: str, registered_ms: int) -> RunPlan:
    facts = backfill_analysis_facts(snapshot, registered_ms=registered_ms)
    try:
        return assemble_run(
            snapshot, facts, analysis_key=analysis_key, start_time_ms=facts.context.created_ms
        )
    except ValidationError:
        raise BackfillRefused(BackfillRefusal.INVALID_STORED_DATA) from None


DRY_RUN_REPORT_SCHEMA = "1"


def render_dry_run(plan: RunPlan) -> bytes:
    bundle = plan.bundle
    opening_tags = plan.opening.tags
    record_tags = plan.terminal.record.tags
    return canonical_json(
        {
            "artifact_missing": {} if bundle is None else {k: v.value for k, v in bundle.missing.items()},
            "artifact_status": plan.artifact_status.value,
            "artifacts": [
                {
                    "bytes": len(file.data),
                    "content_type": file.content_type,
                    "path": file.path,
                    "sha256": file.sha256,
                }
                for file in (bundle.files if bundle is not None else ())
            ],
            "dry_run": True,
            "missing": {k: v.value for k, v in plan.missing.items()},
            "report_schema": DRY_RUN_REPORT_SCHEMA,
            "run": plan.opening.model_dump(mode="json"),
            "status": "ready",
            "terminal": plan.terminal.model_dump(mode="json"),
            "timestamps": {
                "analysis_created_at": opening_tags["tracksync.analysis_created_at"],
                "analysis_terminal_at": record_tags["tracksync.analysis_terminal_at"],
                "as_of": record_tags["tracks.as_of"],
                "registered_at": opening_tags["tracksync.registered_at"],
            },
        }
    )


def render_refusal(reason: BackfillRefusal) -> bytes:
    return canonical_json(
        {"reason": reason.value, "report_schema": DRY_RUN_REPORT_SCHEMA, "status": "refused"}
    )
