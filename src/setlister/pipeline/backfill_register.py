import sqlite3
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from setlister.pipeline.analysis_snapshot import AnalysisSnapshot
from setlister.pipeline.backfill_plan import (
    ArtifactStatus,
    BackfillRefusal,
    BackfillRefused,
    RunPlan,
    backfill_plan,
)
from setlister.tracking.artifacts import canonical_json
from setlister.tracking.outbox import (
    EnqueueResult,
    OutboxError,
    OutboxPayloadError,
    RowState,
    StopReason,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.outbox_inspect import OutboxUnavailableError, open_outbox_read_only
from setlister.tracking.outbox_requeue import BACKFILL_OUTBOX_FILENAME, RequeueRefused, requeue_one
from setlister.tracking.rest import MlflowRestClient, TrackingTransportError
from setlister.tracking.sender import OutboxSender
from setlister.tracking.spool import ArtifactSpoolError, encode_artifact_facts
from setlister.tracking.uploader import SpoolArtifactUploader

REGISTER_DRAIN_LIMIT = 20
REGISTER_REPORT_SCHEMA = "1"
_LIVE_ROW_SQL = "SELECT count(*) FROM tracking_outbox_runs WHERE analysis_key = ?"


class RegisterStatus(StrEnum):
    REGISTERED = "registered"  # 행 finalized: Run·종료 기록·artifact 업로드 완료
    EXISTS = "exists"  # 첫 등록 전 MLflow에 같은 키 Run이 있음 -- outbox에 쓰지 않음
    QUEUED = "queued"  # 행 pending: 099 재시도 일정 -- 재실행이 이어 보냄
    STOPPED = "stopped"  # 행 stopped: 보존(C2) -- 114 조회, 115 requeue 뒤 재실행


class RegisterReport(BaseModel):
    """What one --register run did to one analysis -- no ids, paths, salts or error text."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: RegisterStatus
    analysis_key: str
    enqueue: EnqueueResult | None  # added | duplicate | conflict; EXISTS면 None
    run_id: str | None
    stop_reason: StopReason | None
    requeue_backup: str | None
    timestamps: dict[str, str]


def _registration_path(live_outbox: Path, source_database: Path, analysis_key: str) -> Path:
    try:
        resolved = live_outbox.resolve(strict=True)
        source = source_database.resolve(strict=True)
        backfill_path = resolved.parent / BACKFILL_OUTBOX_FILENAME
        if (
            backfill_path.is_symlink()
            or backfill_path in (resolved, source)
            or (backfill_path.exists() and any(backfill_path.samefile(p) for p in (resolved, source)))
        ):
            raise BackfillRefused(BackfillRefusal.OUTBOX_UNAVAILABLE)
    except (OSError, ValueError):
        raise BackfillRefused(BackfillRefusal.OUTBOX_UNAVAILABLE) from None

    try:
        db = open_outbox_read_only(resolved)
        try:
            count = db.execute(_LIVE_ROW_SQL, (analysis_key,)).fetchone()[0]
        finally:
            db.close()
    except (OutboxUnavailableError, sqlite3.Error):
        raise BackfillRefused(BackfillRefusal.OUTBOX_UNAVAILABLE) from None
    if count > 0:
        raise BackfillRefused(BackfillRefusal.LIVE_RUN_EXISTS)
    return backfill_path


def _timestamps(plan: RunPlan) -> dict[str, str]:
    return {
        "analysis_created_at": plan.opening.tags["tracksync.analysis_created_at"],
        "analysis_terminal_at": plan.terminal.record.tags["tracksync.analysis_terminal_at"],
        "as_of": plan.terminal.record.tags["tracks.as_of"],
        "registered_at": plan.opening.tags["tracksync.registered_at"],
    }


def _retry_stopped(
    outbox: TrackingOutbox,
    backfill_path: Path,
    plan: RunPlan,
    enqueue: EnqueueResult,
    *,
    analysis_key: str,
    now_ms: int,
) -> str:
    if (
        enqueue is not EnqueueResult.DUPLICATE
        or plan.artifact_status is not ArtifactStatus.READY
        or plan.artifacts is None
    ):
        raise BackfillRefused(BackfillRefusal.REQUEUE_REFUSED)
    try:
        spool = encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)
        stored_spool = outbox.artifact_spool(analysis_key)
        if stored_spool is None or (stored_spool.artifact_schema_version, stored_spool.body) != (
            spool.artifact_schema_version,
            spool.body,
        ):
            raise BackfillRefused(BackfillRefusal.REQUEUE_REFUSED)
        _, backup = requeue_one(backfill_path, analysis_key, now_ms=now_ms, spool_sha256=stored_spool.sha256)
    except (ArtifactSpoolError, RequeueRefused):
        raise BackfillRefused(BackfillRefusal.REQUEUE_REFUSED) from None
    return backup


def register_backfill(
    snapshot: AnalysisSnapshot,
    *,
    analysis_key: str,
    now_ms: int,
    live_outbox: Path,
    source_database: Path,
    client: MlflowRestClient,
    experiment: str,
    clock_ms: Callable[[], int],
    retry_stopped: bool = False,
) -> RegisterReport:
    path = _registration_path(live_outbox, source_database, analysis_key)
    try:
        engine = make_outbox_engine(path)
    except (OutboxError, SQLAlchemyError, OSError):
        raise BackfillRefused(BackfillRefusal.OUTBOX_UNAVAILABLE) from None
    try:
        ensure_outbox_schema(engine)
        outbox = TrackingOutbox(engine)
        stored = outbox.snapshot(analysis_key)
        registered_ms = stored.created_ms if stored is not None else now_ms
        plan = backfill_plan(snapshot, analysis_key=analysis_key, registered_ms=registered_ms)
        if retry_stopped and (stored is None or stored.state is not RowState.STOPPED):
            raise BackfillRefused(BackfillRefusal.REQUEUE_REFUSED)
        spool = None
        if stored is None:
            if plan.artifact_status is not ArtifactStatus.READY or plan.artifacts is None:
                raise BackfillRefused(BackfillRefusal.ARTIFACTS_UNAVAILABLE)
            try:
                spool = encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)
            except ArtifactSpoolError:
                raise BackfillRefused(BackfillRefusal.ARTIFACTS_UNAVAILABLE) from None
            try:
                experiment_id = client.get_or_create_experiment(experiment)
                runs = client.find_runs(experiment_id, analysis_key)
            except TrackingTransportError:
                raise BackfillRefused(BackfillRefusal.TRACKING_UNREACHABLE) from None
            if runs:
                return RegisterReport(
                    status=RegisterStatus.EXISTS,
                    analysis_key=analysis_key,
                    enqueue=None,
                    run_id=runs[0].run_id,
                    stop_reason=None,
                    requeue_backup=None,
                    timestamps=_timestamps(plan),
                )

        enqueue = outbox.add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=spool)
        requeue_backup = None
        if retry_stopped:
            requeue_backup = _retry_stopped(
                outbox, path, plan, enqueue, analysis_key=analysis_key, now_ms=now_ms
            )
        row = outbox.snapshot(analysis_key)
        assert row is not None
        if row.state == RowState.PENDING:
            OutboxSender(
                outbox,
                client,
                experiment=experiment,
                clock_ms=clock_ms,
                upload_artifacts=SpoolArtifactUploader(outbox, client),
            ).drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=analysis_key)
            row = outbox.snapshot(analysis_key)
            assert row is not None
        status = {
            RowState.FINALIZED: RegisterStatus.REGISTERED,
            RowState.PENDING: RegisterStatus.QUEUED,
            RowState.STOPPED: RegisterStatus.STOPPED,
        }[row.state]
        return RegisterReport(
            status=status,
            analysis_key=analysis_key,
            enqueue=enqueue,
            run_id=row.run_id,
            stop_reason=StopReason(row.stop_reason) if row.stop_reason is not None else None,
            requeue_backup=requeue_backup,
            timestamps=_timestamps(plan),
        )
    except OutboxPayloadError:
        raise
    except (OutboxError, SQLAlchemyError, OSError):
        raise BackfillRefused(BackfillRefusal.OUTBOX_UNAVAILABLE) from None
    finally:
        engine.dispose()


def render_registration(report: RegisterReport) -> bytes:
    return canonical_json(
        {**report.model_dump(mode="json"), "dry_run": False, "report_schema": REGISTER_REPORT_SCHEMA}
    )
