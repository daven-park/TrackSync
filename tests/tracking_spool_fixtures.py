from pathlib import Path
from typing import Literal

from sqlalchemy import Engine
from tracking_artifact_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    UPLOAD_KEY,
    backfill_artifacts,
    live_full_artifacts,
    upload_failed_artifacts,
)

from setlister.tracking.artifacts import ArtifactFacts, SegmentRow, TrackRow
from setlister.tracking.outbox import (
    OUTBOX_METADATA,
    RunOpening,
    StopReason,
    TerminalEvent,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
    new_owner_token,
)
from setlister.tracking.payload import build_run_payload


def opening_and_terminal(facts: ArtifactFacts, key: str | None = None) -> tuple[RunOpening, TerminalEvent]:
    payload = build_run_payload(facts.analysis)
    k = key or facts.analysis_key
    return RunOpening(
        analysis_key=k,
        run_kind=facts.analysis.context.run_kind,
        run_name=f"analysis-{k[:8]}",
        start_time_ms=facts.analysis.context.registered_ms,
        tags=payload.opening_tags,
    ), TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)


def outbox_at(path: Path) -> tuple[Engine, TrackingOutbox]:
    engine = make_outbox_engine(path)
    ensure_outbox_schema(engine)
    return engine, TrackingOutbox(engine)


def make_v1_outbox(path: Path) -> Engine:
    engine = make_outbox_engine(path)
    with engine.begin() as conn:
        OUTBOX_METADATA.create_all(
            conn,
            tables=[
                OUTBOX_METADATA.tables["tracking_outbox_runs"],
                OUTBOX_METADATA.tables["tracking_outbox_events"],
            ],
        )
        conn.exec_driver_sql("PRAGMA user_version=1")
    return engine


def seed_v1_rows(engine: Engine) -> tuple[str, str, str]:
    box = TrackingOutbox(engine)
    live, terminal = opening_and_terminal(live_full_artifacts())
    box.register(live, now_ms=10)
    box.add_progress(LIVE_KEY, 1, now_ms=11)
    box.add_terminal(live, terminal, now_ms=12)

    upload, _ = opening_and_terminal(upload_failed_artifacts())
    box.register(upload, now_ms=1)
    claim = box.claim_next(new_owner_token(), now_ms=2)
    assert claim is not None and claim.analysis_key == UPLOAD_KEY
    box.stop(claim, StopReason.PERMANENT, "x", now_ms=3)

    box.add_terminal(*opening_and_terminal(backfill_artifacts()), now_ms=13)
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "UPDATE tracking_outbox_runs SET state='finalized', next_attempt_ms=NULL WHERE analysis_key=?",
            (BACKFILL_KEY,),
        )
        conn.exec_driver_sql(
            "UPDATE tracking_outbox_events SET state='sent' WHERE analysis_key=?", (BACKFILL_KEY,)
        )
    return LIVE_KEY, UPLOAD_KEY, BACKFILL_KEY


def table_dump(engine: Engine, table: str) -> list[tuple[str | int | None, ...]]:
    order = "1, 2" if table == "tracking_outbox_events" else "1"
    with engine.connect() as conn:
        return [tuple(row) for row in conn.exec_driver_sql(f"SELECT * FROM {table} ORDER BY {order}")]


def fail_on(engine: Engine, table: str, action: Literal["INSERT", "DELETE"]) -> None:
    with engine.begin() as conn:
        conn.exec_driver_sql(
            f"CREATE TRIGGER fail_{action.lower()}_{table} BEFORE {action} ON {table} "
            "BEGIN SELECT RAISE(ABORT, 'injected'); END"
        )


def max_size_artifacts() -> ArtifactFacts:
    facts = live_full_artifacts()
    segment = SegmentRow(
        start_seconds=12345.678901234567,
        end_seconds=23456.789012345678,
        label="singing",
        confidence=0.12345678901234568,
        model="a" * 32 + "@" + "b" * 16,
    )
    track = TrackRow(
        start_seconds=12345.678901234567,
        end_seconds=23456.789012345678,
        kind="chapter",
        method="embedding",
        singing_score=0.12345678901234568,
        title_present=False,
        suggestion_count=1_000_000_000,
    )
    return ArtifactFacts(
        analysis=facts.analysis,
        analysis_key=facts.analysis_key,
        segments=(segment,) * 20_000,
        tracks=(track,) * 5_000,
        loudness=(100,) * 86_400,
        singing_score_histogram=facts.singing_score_histogram,
    )
