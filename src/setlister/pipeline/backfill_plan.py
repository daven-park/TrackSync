import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, ValidationError

from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, snapshot_artifact_facts
from setlister.tracking.artifacts import (
    ArtifactBundle,
    ArtifactFacts,
    ArtifactPrivacyError,
    build_artifact_bundle,
)
from setlister.tracking.outbox import RunOpening, TerminalEvent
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
