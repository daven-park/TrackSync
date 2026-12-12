from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db.models import ChunkRecord, NotificationRecord, SourceRecord, SourceStatus, UserRecord
from setlister.ingest import pipeline
from setlister.ingest.notifications import notify_job_finished

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (SourceStatus.DONE, "job_done"),
        (SourceStatus.PARTIAL, "job_partial"),
        (SourceStatus.FAILED, "job_failed"),
        (SourceStatus.QUEUED, None),
        (SourceStatus.DOWNLOADING, None),
        (SourceStatus.EXTRACTING_AUDIO, None),
        (SourceStatus.SEGMENTING, None),
    ],
)
def test_notify_job_finished_adds_a_notice_per_terminal_status(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    status: SourceStatus,
    expected: str | None,
) -> None:
    _, session_local, _ = authed_client
    with session_local() as session:
        owner = session.query(UserRecord).one()
        source = SourceRecord(user_id=owner.id, status=status)
        session.add(source)
        session.commit()
        notify_job_finished(session, source)
        session.flush()
        notices = session.query(NotificationRecord).all()
        if expected is None:
            assert notices == []
        else:
            assert len(notices) == 1
            notice = notices[0]
            assert (notice.user_id, notice.source_id, notice.kind) == (owner.id, source.id, expected)
            assert notice.created_at is not None
            assert notice.read_at is None
        session.rollback()
        assert session.query(NotificationRecord).count() == 0  # the helper must not commit


@pytest.mark.parametrize("mode", ["done", "partial", "failed", "upload-error", "youtube-error"])
def test_pipeline_notifies_on_finish_and_on_failure(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    _, session_local, _ = authed_client
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    with session_local() as session:
        owner = session.query(UserRecord).one()
        source = SourceRecord(user_id=owner.id, status=SourceStatus.SEGMENTING)
        session.add(source)
        session.commit()
        source_id, owner_id = source.id, owner.id
        source_dir = pipeline.DATA_ROOT / str(source_id)
        source_dir.mkdir(parents=True)
        if mode.endswith("-error"):
            target = "extract_and_chunk" if mode == "upload-error" else "download_youtube_audio"
            with (
                patch.object(pipeline, target, side_effect=RuntimeError("broken audio")),
                pytest.raises(RuntimeError, match="broken audio"),
            ):
                if mode == "upload-error":
                    pipeline.process_upload_job(session, source_id, source_dir / "upload.wav")
                else:
                    pipeline.process_youtube_job(session, source_id, "https://example.com/video")
            expected = "failed"
        else:
            statuses = {"done": ["done"], "partial": ["done", "failed"], "failed": ["failed"]}[mode]
            for index, status in enumerate(statuses):
                session.add(
                    ChunkRecord(
                        source_id=source_id,
                        chunk_index=index,
                        status=status,
                        audio_path=str(source_dir / f"{index}.wav"),
                    )
                )
            session.commit()
            pipeline.finalize_source(session, source)
            expected = mode
        session.rollback()
        assert session.get_one(SourceRecord, source_id).status == expected
        notices = session.query(NotificationRecord).all()
        assert len(notices) == 1
        notice = notices[0]
        assert (notice.user_id, notice.source_id, notice.kind) == (owner_id, source_id, f"job_{expected}")
        assert notice.read_at is None
        assert not source_dir.exists()
