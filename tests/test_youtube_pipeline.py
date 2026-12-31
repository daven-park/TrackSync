import logging
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, call, patch

import pytest
from sqlalchemy.orm import sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import ChunkRecord, SourceRecord, UserRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.ffmpeg import Chunk
from setlister.ingest.pipeline import process_youtube_job, run_youtube_job
from setlister.ingest.retry import TransientError
from setlister.ingest.youtube import BotCheckCooldown, BotCheckError

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def fresh_bot_check_cooldown(monkeypatch):
    cooldown = BotCheckCooldown(clock=lambda: 0.0)
    monkeypatch.setattr(pipeline_module, "BOT_CHECK_COOLDOWN", cooldown)
    return cooldown


def test_youtube_download_waits_and_logs_between_bot_check_retries(
    session, tmp_path, caplog, fresh_bot_check_cooldown
):
    db_session, source_id = session
    blocked = BotCheckError("yt-dlp failed to download: access")
    chunks = [Chunk(path=tmp_path / "chunk.wav", start_seconds=0.0, end_seconds=615.0)]
    with (
        patch.object(
            pipeline_module, "download_youtube_audio", side_effect=[blocked, blocked, tmp_path / "source.m4a"]
        ) as download,
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunks) as extract,
        patch("time.sleep") as sleep,
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=SECRET")
    assert download.call_count == 3
    assert sleep.call_args_list == [call(30.0), call(30.0)]
    assert caplog.messages == [
        "YouTube download: access, retry 2/3 in 30s",
        "YouTube download: access, retry 3/3 in 30s",
    ]
    assert all(record.levelno == logging.WARNING for record in caplog.records)
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
    extract.assert_called_once()
    assert db_session.get(SourceRecord, source_id).status == "done"
    assert fresh_bot_check_cooldown.retries_allowed() is True


def test_youtube_download_gives_up_and_starts_the_cooldown(session, fresh_bot_check_cooldown):
    db_session, source_id = session
    blocked = BotCheckError("yt-dlp failed to download: access")
    with (
        patch.object(pipeline_module, "download_youtube_audio", side_effect=blocked) as download,
        patch("time.sleep") as sleep,
        pytest.raises(BotCheckError) as exc,
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=abc")
    assert exc.value is blocked
    assert download.call_count == 3
    assert sleep.call_args_list == [call(30.0), call(30.0)]
    assert db_session.get(SourceRecord, source_id).status == "failed"
    assert fresh_bot_check_cooldown.retries_allowed() is False


def test_youtube_download_skips_retries_during_the_cooldown(session, monkeypatch, caplog):
    db_session, source_id = session
    now = 0.0
    cooldown = BotCheckCooldown(clock=lambda: now)
    monkeypatch.setattr(pipeline_module, "BOT_CHECK_COOLDOWN", cooldown)
    cooldown.exhausted()
    now = 599.0
    with (
        patch.object(
            pipeline_module,
            "download_youtube_audio",
            side_effect=BotCheckError("yt-dlp failed to download: access"),
        ) as download,
        patch("time.sleep") as sleep,
        pytest.raises(BotCheckError),
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=abc")
    download.assert_called_once()
    sleep.assert_not_called()
    assert caplog.messages == []
    assert db_session.get(SourceRecord, source_id).status == "failed"
    now = 600.0
    assert cooldown.retries_allowed() is True


@pytest.fixture(autouse=True)
def in_process_chunk_executor(monkeypatch):
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", ThreadPoolExecutor)


@pytest.fixture(autouse=True)
def isolated_data_root(tmp_path, monkeypatch):
    # Cleanup deletes DATA_ROOT/<id>; in-memory ids would collide with real data/sources/<id>.
    root = tmp_path / "sources"
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", root)
    return root


@pytest.fixture
def session():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    with session_local() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        source = SourceRecord(user_id=user.id, status="queued")
        session.add(source)
        session.commit()
        session.refresh(source)
        yield session, source.id


def test_process_youtube_job_records_chunks_with_times(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]

    with (
        patch.object(pipeline_module, "download_youtube_audio", return_value=tmp_path / "source.m4a"),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths),
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=abc")

    chunks = (
        db_session.query(ChunkRecord).filter_by(source_id=source_id).order_by(ChunkRecord.chunk_index).all()
    )
    assert [c.audio_path for c in chunks] == [str(c.path) for c in chunk_paths]
    assert [c.start_time for c in chunks] == [c.start_seconds for c in chunk_paths]
    assert [c.end_time for c in chunks] == [c.end_seconds for c in chunk_paths]
    assert all(c.status == "done" for c in chunks)


@pytest.mark.parametrize(
    ("message", "category"),
    [
        ("connection reset", "unknown"),
        ("network", "unknown"),
        ("yt-dlp failed to download: network", "network"),
        ("yt-dlp failed to download: timeout", "timeout"),
        ("yt-dlp failed to download: https://signed.example/?token=SECRET", "unknown"),
    ],
)
def test_process_youtube_job_retries_transient_download_failures(
    session, tmp_path, caplog, message, category
):
    db_session, source_id = session
    chunk_paths = [Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0)]
    attempts = []

    def flaky_download(url, out_dir):
        attempts.append(1)
        if len(attempts) < 3:
            raise TransientError(message)
        return tmp_path / "source.m4a"

    with (
        patch.object(pipeline_module, "download_youtube_audio", side_effect=flaky_download),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths),
        patch("time.sleep") as sleep,
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=flaky")

    assert len(attempts) == 3
    assert sleep.call_args_list == [call(30.0), call(30.0)]
    assert caplog.messages == [
        f"YouTube download: {category}, retry 2/3 in 30s",
        f"YouTube download: {category}, retry 3/3 in 30s",
    ]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
    source = db_session.get(SourceRecord, source_id)
    assert source.status == "done"


def test_process_youtube_job_marks_failed_and_reraises_on_error(session, tmp_path):
    db_session, source_id = session

    with (
        patch.object(pipeline_module, "download_youtube_audio", side_effect=RuntimeError("boom")),
        pytest.raises(RuntimeError, match="boom"),
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=bad")

    source = db_session.get(SourceRecord, source_id)
    assert source.status == "failed"


def test_process_youtube_job_raises_for_unknown_source_id(session):
    db_session, _ = session

    with pytest.raises(ValueError, match="no SourceRecord"):
        process_youtube_job(db_session, 999_999, "https://youtube.com/watch?v=x")


def test_run_youtube_job_wires_its_own_session(tmp_path, monkeypatch):
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    monkeypatch.setattr(pipeline_module, "SessionLocal", session_local)

    with session_local() as setup_session:
        user = UserRecord(google_sub="sub-2", email="b@example.com")
        setup_session.add(user)
        setup_session.commit()
        source = SourceRecord(user_id=user.id, status="queued")
        setup_session.add(source)
        setup_session.commit()
        source_id = source.id

    chunk_paths = [Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0)]
    processor = Mock(return_value=[])
    with (
        patch.object(pipeline_module, "download_youtube_audio", return_value=tmp_path / "source.m4a"),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths),
    ):
        run_youtube_job(source_id, "https://youtube.com/watch?v=abc", processor=processor)

    with session_local() as check_session:
        source = check_session.get(SourceRecord, source_id)
        assert source.status == "done"
    processor.assert_called_once_with(str(chunk_paths[0].path))


def test_run_youtube_job_logs_a_failure_in_one_line(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    engine = make_engine("sqlite:///:memory:")
    monkeypatch.setattr(pipeline_module, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(
        pipeline_module, "process_youtube_job", Mock(side_effect=RuntimeError("secret detail"))
    )
    try:
        with caplog.at_level(logging.WARNING, logger="setlister.ingest.pipeline"):
            run_youtube_job(7, "https://youtube.com/watch?v=abc")
    finally:
        engine.dispose()

    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelno == logging.WARNING
    assert record.name == "setlister.ingest.pipeline"
    assert record.getMessage() == "Analysis failed for source 7: RuntimeError"
    assert record.exc_info is None
    assert "secret detail" not in record.getMessage()


def test_process_youtube_job_processes_chunks_and_finishes(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]
    processor = Mock(return_value=[])

    with (
        patch.object(pipeline_module, "download_youtube_audio", return_value=tmp_path / "source.m4a"),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths),
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=abc", processor=processor)

    assert processor.call_count == 2
    assert db_session.get(SourceRecord, source_id).status == "done"


def test_process_youtube_job_removes_source_dir_after_failure(session, isolated_data_root):
    db_session, source_id = session
    source_dir = isolated_data_root / str(source_id)

    def fail_after_partial_download(url, out_dir):
        out_dir.mkdir(parents=True)
        (out_dir / "audio.part").write_bytes(b"half a file")
        raise RuntimeError("Video unavailable")

    with (
        patch.object(pipeline_module, "download_youtube_audio", side_effect=fail_after_partial_download),
        pytest.raises(RuntimeError, match="Video unavailable"),
    ):
        process_youtube_job(db_session, source_id, "https://youtube.com/watch?v=gone")

    assert db_session.get(SourceRecord, source_id).status == "failed"
    assert not source_dir.exists()
