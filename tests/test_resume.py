import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import ChunkRecord, Platform, SegmentLabel, SourceRecord, SourceStatus, UserRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest import resume as resume_module
from setlister.ingest.ffmpeg import Chunk
from setlister.ingest.orchestrator import CLASSIFIER_ENV, stub_processor
from setlister.ingest.resume import (
    pending_chunks,
    recover_incomplete_sources,
    recover_on_startup,
    reprocess_sources,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import list_segments, replace_chunk_segments
from setlister.tracklist.service import list_tracks

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def in_process_chunk_executor(monkeypatch):
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", ThreadPoolExecutor)


@pytest.fixture(autouse=True)
def stub_classifier(monkeypatch):
    """Recovery picks its classifier from the environment; these tests have no checkpoint to load."""
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")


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
        yield session, user.id


def _make_source(session, user_id, status):
    source = SourceRecord(user_id=user_id, status=status)
    session.add(source)
    session.commit()
    session.refresh(source)
    return source


def _make_chunk(session, source_id, chunk_index, status):
    chunk = ChunkRecord(
        source_id=source_id,
        chunk_index=chunk_index,
        status=status,
        attempt_count=0,
        audio_path=f"{chunk_index}.wav",
    )
    session.add(chunk)
    session.commit()
    return chunk


def test_pending_chunks_excludes_done_chunks(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "segmenting")
    _make_chunk(db_session, source.id, 0, "done")
    _make_chunk(db_session, source.id, 1, "done")
    _make_chunk(db_session, source.id, 2, "pending")

    result = pending_chunks(db_session, source.id)

    assert [c.chunk_index for c in result] == [2]


def test_recover_incomplete_sources_resets_processing_chunks_to_pending(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "segmenting")  # non-terminal
    done_chunk = _make_chunk(db_session, source.id, 0, "done")
    stuck_chunk = _make_chunk(db_session, source.id, 1, "processing")

    recover_incomplete_sources(db_session)

    db_session.refresh(done_chunk)
    db_session.refresh(stuck_chunk)
    assert done_chunk.status == "done"  # untouched
    assert stuck_chunk.status == "pending"  # reset for retry


def test_recover_incomplete_sources_ignores_terminal_sources(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "done")  # already terminal
    chunk = _make_chunk(db_session, source.id, 0, "processing")

    recover_incomplete_sources(db_session)

    db_session.refresh(chunk)
    assert chunk.status == "processing"  # untouched -- its Source is already done


@pytest.mark.parametrize(
    ("status", "corrupt"),
    [(SourceStatus.QUEUED, False), (SourceStatus.EXTRACTING_AUDIO, False), (SourceStatus.QUEUED, True)],
)
def test_recovery_retries_published_upload(session, isolated_data_root, monkeypatch, status, corrupt):
    db, user_id = session
    source = _make_source(db, user_id, status)
    source.platform = Platform.UPLOAD
    db.commit()
    published = isolated_data_root / str(source.id) / "upload.ready"
    published.parent.mkdir(parents=True)
    published.write_bytes(b"complete")
    extract = Mock(
        return_value=[Chunk(published, 0, 5)], side_effect=ValueError("bad audio") if corrupt else None
    )
    monkeypatch.setattr(pipeline_module, "extract_and_chunk", extract)

    assert recover_incomplete_sources(db) == [source.id]
    reprocess_sources(db, [source.id])

    extract.assert_called_once_with(published, published.parent / "chunks")
    assert source.status is (SourceStatus.FAILED if corrupt else SourceStatus.DONE)
    assert source.duration_seconds == (None if corrupt else 5)
    assert not published.parent.exists()


def test_recovery_discards_incoming_upload(session, isolated_data_root):
    db, user_id = session
    source = _make_source(db, user_id, SourceStatus.QUEUED)
    source.platform = Platform.UPLOAD
    db.commit()
    incoming = isolated_data_root / str(source.id) / "upload.incoming"
    incoming.parent.mkdir(parents=True)
    incoming.write_bytes(b"interrupted")

    assert recover_incomplete_sources(db) == []
    assert source.status is SourceStatus.FAILED
    assert not incoming.parent.exists()


def test_recover_on_startup_wires_its_own_session(monkeypatch):
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    monkeypatch.setattr(resume_module, "SessionLocal", session_local)

    with session_local() as setup_session:
        user = UserRecord(google_sub="sub-2", email="b@example.com")
        setup_session.add(user)
        setup_session.commit()
        source = _make_source(setup_session, user.id, "segmenting")
        _make_chunk(setup_session, source.id, 0, "processing")
        source_id = source.id

    recover_on_startup().join(timeout=10)

    with session_local() as check_session:
        chunk = check_session.query(ChunkRecord).filter_by(source_id=source_id, chunk_index=0).one()
        assert chunk.status == "done"
        assert check_session.get(SourceRecord, source_id).status == "done"


def test_reprocess_sources_processes_only_unfinished_chunks(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "segmenting")
    _make_chunk(db_session, source.id, 0, "done")
    pending = _make_chunk(db_session, source.id, 1, "pending")
    processor = Mock(return_value=[])

    reprocess_sources(db_session, [source.id], processor=processor)

    processor.assert_called_once_with("1.wav")
    db_session.refresh(pending)
    assert pending.status == "done"


@pytest.mark.parametrize(
    ("processor", "expected"),
    [
        (Mock(return_value=[]), "done"),
        (Mock(side_effect=RuntimeError("classifier crashed")), "partial"),
    ],
)
def test_reprocess_sources_finalizes_source_status(session, processor, expected):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "segmenting")
    _make_chunk(db_session, source.id, 0, "done")
    _make_chunk(db_session, source.id, 1, "pending")

    reprocess_sources(db_session, [source.id], processor=processor)

    db_session.refresh(source)
    assert source.status == expected


def test_recover_incomplete_sources_fails_jobs_stuck_before_chunking(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "downloading")

    recover_incomplete_sources(db_session)

    db_session.refresh(source)
    assert source.status == "failed"


def test_recover_incomplete_sources_removes_dirs_of_failed_jobs(session, isolated_data_root):
    db_session, user_id = session
    stuck = _make_source(db_session, user_id, "downloading")
    in_progress = _make_source(db_session, user_id, "segmenting")
    _make_chunk(db_session, in_progress.id, 0, "processing")
    for source in (stuck, in_progress):
        (isolated_data_root / str(source.id)).mkdir(parents=True)

    recover_incomplete_sources(db_session)

    assert not (isolated_data_root / str(stuck.id)).exists()
    assert (isolated_data_root / str(in_progress.id)).exists()


def test_reprocess_sources_adds_no_duplicate_segments_or_candidates(session):
    db_session, user_id = session
    source = _make_source(db_session, user_id, "segmenting")
    done = _make_chunk(db_session, source.id, 0, "done")
    stuck = _make_chunk(db_session, source.id, 1, "processing")
    failed = _make_chunk(db_session, source.id, 2, "failed")
    for chunk, start in ((done, 0.0), (stuck, 600.0), (failed, 1200.0)):
        chunk.start_time = start
    # Before the crash chunk 0 heard the first part of a song; the server died before chunk 1 finished.
    song = SegmentSpan(start=500, end=615, label=SegmentLabel.SINGING, confidence=0.9, model="fake@1")
    replace_chunk_segments(db_session, source.id, 0, [song])
    db_session.commit()
    heard = {
        "1.wav": [song.model_copy(update={"start": 0, "end": 40})],  # the song's rest, 600..640 on the video
        "2.wav": [song.model_copy(update={"start": 0, "end": 45})],  # another song, 1200..1245
    }
    processor = Mock(side_effect=lambda path: heard[path])

    assert recover_incomplete_sources(db_session) == [source.id]
    reprocess_sources(db_session, [source.id], processor=processor)

    assert [call.args[0] for call in processor.call_args_list] == [
        "1.wav",
        "2.wav",
    ]  # chunk 0 is not run again
    expected = [(500, 640, None), (1200, 1245, None)]
    assert [
        (s.start_time, s.end_time, s.chunk_index) for s in list_segments(db_session, source.id)
    ] == expected
    assert [(t.start_time, t.end_time, t.title) for t in list_tracks(db_session, source.id)] == [
        (500, 640, None),
        (1200, 1245, None),
    ]
    assert db_session.get_one(SourceRecord, source.id).status == "done"

    # Going through it all once more (another restart) still leaves one of everything.
    reprocess_sources(db_session, [source.id], processor=processor)

    assert len(list_segments(db_session, source.id)) == 2
    assert len(list_tracks(db_session, source.id)) == 2


def test_reprocess_in_background_uses_the_configured_processor(monkeypatch):
    reprocess = Mock()
    monkeypatch.setattr(resume_module, "reprocess_sources", reprocess)
    monkeypatch.setattr(resume_module, "SessionLocal", sessionmaker(bind=make_engine("sqlite:///:memory:")))

    resume_module._reprocess_in_background([3, 4])

    reprocess.assert_called_once()
    assert reprocess.call_args.args[1] == [3, 4]
    assert reprocess.call_args.kwargs == {"processor": stub_processor}


def test_reprocess_in_background_runs_on_the_analysis_pool(monkeypatch):
    threads = []
    reprocess = Mock(side_effect=lambda *args, **kwargs: threads.append(threading.current_thread().name))
    monkeypatch.setattr(resume_module, "reprocess_sources", reprocess)
    monkeypatch.setattr(resume_module, "SessionLocal", sessionmaker(bind=make_engine("sqlite:///:memory:")))

    resume_module._reprocess_in_background([3, 4])

    reprocess.assert_called_once()
    assert reprocess.call_args.args[1] == [3, 4]
    assert reprocess.call_args.kwargs == {"processor": stub_processor}
    assert threads[0].startswith("analysis")
