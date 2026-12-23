import hashlib
import socket
import sqlite3
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Never

import pytest
from analysis_snapshot_fixtures import (
    CREATED as CREATED,
)
from analysis_snapshot_fixtures import (
    SECRET as SECRET,
)
from analysis_snapshot_fixtures import (
    UPDATED as UPDATED,
)
from analysis_snapshot_fixtures import (
    add_source as add_source,
)
from analysis_snapshot_fixtures import (
    backfill_facts as backfill_facts,
)
from analysis_snapshot_fixtures import (
    live_facts as live_facts,
)
from analysis_snapshot_fixtures import (
    memory_db as memory_db,
)
from analysis_snapshot_fixtures import (
    seed_s1 as seed_s1,
)
from analysis_snapshot_fixtures import (
    seed_s2 as seed_s2,
)
from analysis_snapshot_fixtures import (
    upload_live_facts as upload_live_facts,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from tracking_artifact_fixtures import BACKFILL_KEY as BACKFILL_KEY
from tracking_artifact_fixtures import LIVE_KEY as LIVE_KEY
from tracking_artifact_fixtures import UPLOAD_KEY as UPLOAD_KEY
from tracking_payload_fixtures import T0 as T0

from setlister.db.database import Base
from setlister.db.models import SegmentLabel, SegmentRecord, SourceStatus, UserRecord
from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, read_analysis_snapshot

SALT = "SYNTHETIC-SALT-" + "x" * 32
REGISTERED_MS = T0 + 2592000000
PATH_TOKEN = "PATHTOKEN"


def seed_s0(session: Session, user_id: int) -> int:
    sid = add_source(session, user_id, SourceStatus.DONE, None, None)
    session.commit()
    return sid


def snapshot_with_segments(rows: list[tuple[int | None, str]]) -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        sid = add_source(session, uid, SourceStatus.DONE, None, None)
        for index, model in rows:
            session.add(
                SegmentRecord(
                    source_id=sid,
                    chunk_index=index,
                    start_time=0.0,
                    end_time=1.0,
                    label=SegmentLabel.TALK,
                    model=model,
                )
            )
        session.commit()
        snapshot = read_analysis_snapshot(session, sid)
        assert snapshot is not None
        return snapshot


SPECIAL_NAME = f"sp ace #{PATH_TOKEN}&mode=rw %25 한글.db"


def file_db(tmp_path: Path, name: str = SPECIAL_NAME, *, wal: bool = False) -> Path:
    path = tmp_path / name
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(path))
    try:
        if wal:
            with engine.connect() as conn:
                assert conn.exec_driver_sql("PRAGMA journal_mode=WAL").scalar_one() == "wal"
        Base.metadata.create_all(engine)
        with sessionmaker(bind=engine)() as session:
            user = UserRecord(google_sub=SECRET, email=f"{SECRET}@example.com")
            session.add(user)
            session.flush()
            seed_s1(session, user.id)
            seed_s2(session, user.id)
    finally:
        engine.dispose()
    return path


def fingerprint(path: Path) -> dict[str, tuple[int, int, str | None]]:
    result = {}
    for item in path.parent.iterdir():
        stat = item.stat()
        try:
            digest = hashlib.sha256(item.read_bytes()).hexdigest()
        except PermissionError:
            if not item.name.endswith("-shm"):
                raise
            digest = None
        result[item.name] = (stat.st_size, stat.st_mtime_ns, digest)
    return result


TRACKING_ENV = {
    "SETLISTER_TRACKING_URI": "http://mlflow:5000",
    "SETLISTER_TRACKING_SALT": SALT,
    "SETLISTER_GIT_SHA": "0123abc",
}


class RaisingEnviron(Mapping[str, str]):
    def __getitem__(self, key: str) -> str:
        raise AssertionError("unexpected environment lookup")

    def __iter__(self) -> Iterator[str]:
        raise AssertionError("unexpected environment iteration")

    def __len__(self) -> int:
        raise AssertionError("unexpected environment length")


def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*args: object, **kwargs: object) -> Never:
        raise AssertionError("unexpected network access")

    for name in ("socket", "create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, blocked)
