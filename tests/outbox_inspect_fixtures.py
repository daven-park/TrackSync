import json
from pathlib import Path

from backfill_fixtures import PATH_TOKEN, SECRET, SPECIAL_NAME, block_network, fingerprint
from tracking_artifact_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    UPLOAD_KEY,
    backfill_artifacts,
    live_full_artifacts,
)
from tracking_spool_fixtures import make_v1_outbox, opening_and_terminal, outbox_at, seed_v1_rows

from setlister.tracking.outbox import StopReason
from setlister.tracking.rest import FailureKind, MlflowRun
from setlister.tracking.spool import encode_artifact_facts

__all__ = [
    "BACKFILL_KEY",
    "CLAIM_OWNER",
    "FINALIZED_KEY",
    "LIVE_KEY",
    "ODD_KEY",
    "PATH_TOKEN",
    "PENDING_KEY",
    "SECRET",
    "SPECIAL_NAME",
    "UPLOAD_KEY",
    "backfill_artifacts",
    "block_network",
    "closed_outbox",
    "fingerprint",
    "live_full_artifacts",
    "make_v1_outbox",
    "opening_and_terminal",
    "outbox_at",
    "seed_inspection_outbox",
    "seed_v1_rows",
]

PENDING_KEY = "c" * 32
FINALIZED_KEY = "d" * 32
ODD_KEY = "e" * 32
CLAIM_OWNER = "9" * 32


def seed_inspection_outbox(path: Path) -> None:
    engine, outbox = outbox_at(path)
    try:
        live = live_full_artifacts()
        opening, terminal = opening_and_terminal(live)
        spool = encode_artifact_facts(live, opening=opening, terminal=terminal)
        assert len(spool.body.encode()) == 4857
        outbox.add_terminal(opening, terminal, now_ms=1000, artifact_spool=spool)
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=1001)
        assert claim and claim.analysis_key == LIVE_KEY
        run = MlflowRun(run_id="f" * 32, start_time=1, artifact_uri=f"mlflow-artifacts:/1/{SECRET}/artifacts")
        resolved = outbox.set_run_id(claim, run, duplicate_count=0, now_ms=1002)
        outbox.record_failure(
            resolved, FailureKind.PERMANENT, "MLflow log_batch failed: permanent (HTTP 403)", now_ms=4000
        )

        outbox.register(opening_and_terminal(live, UPLOAD_KEY)[0], now_ms=2000)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET attempts=47 WHERE analysis_key=?", (UPLOAD_KEY,)
            )
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=2001)
        assert claim and claim.analysis_key == UPLOAD_KEY
        outbox.record_failure(claim, FailureKind.TRANSIENT, "unexpected RuntimeError", now_ms=3000)

        backfill = backfill_artifacts()
        opening, terminal = opening_and_terminal(backfill)
        spool = encode_artifact_facts(backfill, opening=opening, terminal=terminal)
        assert len(spool.body.encode()) == 3434
        outbox.add_terminal(opening, terminal, now_ms=2500, artifact_spool=spool)
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=2501)
        assert claim and claim.analysis_key == BACKFILL_KEY
        outbox.stop(claim, StopReason.ARTIFACTS_CORRUPT, "artifacts_corrupt", now_ms=5000)

        for key, now in [(ODD_KEY, 2600), (PENDING_KEY, 2700), (FINALIZED_KEY, 2800)]:
            outbox.register(opening_and_terminal(live, key)[0], now_ms=now)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET state='stopped', stop_reason='future_reason', "
                "run_kind='future', identity='odd', last_error=?, updated_ms=5000 WHERE analysis_key=?",
                (f"C:\\Users\\{SECRET}\\{PATH_TOKEN}.db", ODD_KEY),
            )
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET state='finalized' WHERE analysis_key=?", (FINALIZED_KEY,)
            )
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET opening_tags=?, run_name=?, lease_owner=?",
                (json.dumps({"tracksync.note_free": SECRET}), f"analysis-{SECRET}", SECRET),
            )
    finally:
        engine.dispose()


def closed_outbox(tmp_path: Path, name: str = SPECIAL_NAME) -> Path:
    path = tmp_path / name
    seed_inspection_outbox(path)
    assert not (tmp_path / f"{name}-wal").exists()
    assert not (tmp_path / f"{name}-shm").exists()
    return path
