import logging
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from sqlalchemy.orm import sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    SegmentLabel,
    SourceLoudnessRecord,
    SourceRecord,
    TrackMethod,
    UserRecord,
)
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.ffmpeg import Chunk
from setlister.ingest.pipeline import finalize_source, process_upload_job, run_upload_job
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import list_segments
from setlister.tracklist.service import list_tracks

pytestmark = pytest.mark.unit

# Read at import, before the autouse fixture below swaps in a thread pool.
PRODUCTION_EXECUTOR_FACTORY = pipeline_module.CHUNK_EXECUTOR_FACTORY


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


def test_process_upload_job_records_chunks_with_times(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]
    uploaded_path = tmp_path / "upload.mp4"

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        process_upload_job(db_session, source_id, uploaded_path)

    chunks = (
        db_session.query(ChunkRecord).filter_by(source_id=source_id).order_by(ChunkRecord.chunk_index).all()
    )
    assert [c.audio_path for c in chunks] == [str(c.path) for c in chunk_paths]
    assert [c.start_time for c in chunks] == [c.start_seconds for c in chunk_paths]
    assert [c.end_time for c in chunks] == [c.end_seconds for c in chunk_paths]


def test_process_upload_job_marks_failed_on_corrupt_file(session, tmp_path):
    db_session, source_id = session
    uploaded_path = tmp_path / "upload.mp4"

    with (
        patch.object(pipeline_module, "extract_and_chunk", side_effect=RuntimeError("ffprobe failed")),
        pytest.raises(RuntimeError, match="ffprobe failed"),
    ):
        process_upload_job(db_session, source_id, uploaded_path)

    source = db_session.get(SourceRecord, source_id)
    assert source.status == "failed"


def test_process_upload_job_raises_for_unknown_source_id(session, tmp_path):
    db_session, _ = session

    with pytest.raises(ValueError, match="no SourceRecord"):
        process_upload_job(db_session, 999_999, tmp_path / "upload.mp4")


def test_run_upload_job_wires_its_own_session(tmp_path, monkeypatch):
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
    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        run_upload_job(source_id, tmp_path / "upload.mp4", processor=processor)

    with session_local() as check_session:
        source = check_session.get(SourceRecord, source_id)
        assert source.status == "done"
    processor.assert_called_once_with(str(chunk_paths[0].path))


def test_run_upload_job_logs_a_failure_in_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    engine = make_engine("sqlite:///:memory:")
    monkeypatch.setattr(pipeline_module, "SessionLocal", sessionmaker(bind=engine))
    monkeypatch.setattr(
        pipeline_module, "process_upload_job", Mock(side_effect=RuntimeError("secret detail"))
    )
    try:
        with caplog.at_level(logging.WARNING, logger="setlister.ingest.pipeline"):
            run_upload_job(7, tmp_path / "upload.mp4")
    finally:
        engine.dispose()

    assert len(caplog.records) == 1
    record = caplog.records[0]
    assert record.levelno == logging.WARNING
    assert record.name == "setlister.ingest.pipeline"
    assert record.getMessage() == "Analysis failed for source 7: RuntimeError"
    assert record.exc_info is None
    assert "secret detail" not in record.getMessage()


def test_process_upload_job_processes_recorded_chunks(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]
    processor = Mock(return_value=[])

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4", processor=processor)

    processed = sorted(call.args[0] for call in processor.call_args_list)
    assert processed == sorted(str(c.path) for c in chunk_paths)
    chunks = db_session.query(ChunkRecord).filter_by(source_id=source_id).all()
    assert [c.status for c in chunks] == ["done", "done"]


def test_process_upload_job_marks_done_when_all_chunks_succeed(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4", processor=Mock(return_value=[]))

    assert db_session.get(SourceRecord, source_id).status == "done"


def test_process_upload_job_marks_partial_when_some_chunks_fail(session, tmp_path):
    db_session, source_id = session
    good = tmp_path / "chunk_0000.wav"
    bad = tmp_path / "chunk_0001.wav"
    chunk_paths = [
        Chunk(path=good, start_seconds=0.0, end_seconds=615.0),
        Chunk(path=bad, start_seconds=600.0, end_seconds=1215.0),
    ]

    def processor(audio_path):
        if audio_path == str(bad):
            raise RuntimeError("classifier crashed")
        return []

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4", processor=processor)

    assert db_session.get(SourceRecord, source_id).status == "partial"


def test_process_upload_job_marks_failed_when_every_chunk_fails(session, tmp_path):
    db_session, source_id = session
    chunk_paths = [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]
    processor = Mock(side_effect=RuntimeError("classifier crashed"))

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4", processor=processor)

    assert db_session.get(SourceRecord, source_id).status == "failed"


@pytest.mark.parametrize(
    ("processor", "expected"),
    [(Mock(return_value=[]), "done"), (Mock(side_effect=[[], RuntimeError("crash")]), "partial")],
)
def test_process_upload_job_removes_source_dir_when_finished(
    session, isolated_data_root, processor, expected
):
    db_session, source_id = session
    source_dir = isolated_data_root / str(source_id)
    uploaded_path = source_dir / "upload" / "clip.wav"
    chunk_paths = [
        Chunk(path=source_dir / "chunks" / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=source_dir / "chunks" / "chunk_0001.wav", start_seconds=600.0, end_seconds=1215.0),
    ]
    for path in [uploaded_path, *(c.path for c in chunk_paths)]:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"audio")

    with (
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_paths),
        patch.object(pipeline_module, "stitch_loudness", return_value=[0]),
    ):
        process_upload_job(db_session, source_id, uploaded_path, processor=processor)

    assert db_session.get(SourceRecord, source_id).status == expected
    assert not source_dir.exists()


def test_process_upload_job_removes_source_dir_after_failure(session, isolated_data_root):
    db_session, source_id = session
    source_dir = isolated_data_root / str(source_id)
    uploaded_path = source_dir / "upload" / "clip.wav"
    uploaded_path.parent.mkdir(parents=True)
    uploaded_path.write_bytes(b"not really audio")

    with (
        patch.object(pipeline_module, "extract_and_chunk", side_effect=RuntimeError("ffprobe failed")),
        pytest.raises(RuntimeError, match="ffprobe failed"),
    ):
        process_upload_job(db_session, source_id, uploaded_path)

    assert db_session.get(SourceRecord, source_id).status == "failed"
    assert not source_dir.exists()


def test_finalize_source_tolerates_missing_source_dir(session, isolated_data_root):
    db_session, source_id = session
    db_session.add(
        ChunkRecord(source_id=source_id, chunk_index=0, status="done", attempt_count=0, audio_path="0.wav")
    )
    db_session.commit()
    assert not (isolated_data_root / str(source_id)).exists()

    finalize_source(db_session, db_session.get_one(SourceRecord, source_id))

    assert db_session.get(SourceRecord, source_id).status == "done"


def _two_chunks(tmp_path):
    return [
        Chunk(path=tmp_path / "chunk_0000.wav", start_seconds=0.0, end_seconds=615.0),
        Chunk(path=tmp_path / "chunk_0001.wav", start_seconds=600.0, end_seconds=1003.5),
    ]


def test_process_upload_job_fills_duration_from_last_chunk(session, tmp_path):
    db_session, source_id = session

    with patch.object(pipeline_module, "extract_and_chunk", return_value=_two_chunks(tmp_path)):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4")

    assert db_session.get_one(SourceRecord, source_id).duration_seconds == 1003.5


def test_process_upload_job_keeps_an_existing_duration(session, tmp_path):
    db_session, source_id = session
    db_session.get_one(SourceRecord, source_id).duration_seconds = 1000.0
    db_session.commit()

    with patch.object(pipeline_module, "extract_and_chunk", return_value=_two_chunks(tmp_path)):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4")

    assert db_session.get_one(SourceRecord, source_id).duration_seconds == 1000.0


def _singing(start: float, end: float, confidence: float | None = 0.8) -> SegmentSpan:
    return SegmentSpan(
        start=start, end=end, label=SegmentLabel.SINGING, confidence=confidence, model="fake@1"
    )


def test_finalize_source_merges_segments_across_chunk_overlap(session, tmp_path):
    db_session, source_id = session
    chunks = _two_chunks(tmp_path)  # chunk 1 starts at 600, 15 seconds before chunk 0 ends
    # One song from 500 to 640: chunk 0 hears the first part, chunk 1 the rest (chunk-relative 0..40).
    heard = {str(chunks[0].path): [_singing(500, 615)], str(chunks[1].path): [_singing(0, 40)]}

    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunks):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4", processor=lambda path: heard[path])

    segments = list_segments(db_session, source_id)
    assert [(s.start_time, s.end_time, s.chunk_index) for s in segments] == [(500, 640, None)]
    assert db_session.get_one(SourceRecord, source_id).status == "done"


def _run_with_spans(db_session, source_id, tmp_path, spans):
    chunks = _two_chunks(tmp_path)
    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunks):
        process_upload_job(
            db_session,
            source_id,
            tmp_path / "upload.mp4",
            processor=lambda path: spans if path == str(chunks[0].path) else [],
        )


def test_finalize_source_creates_candidate_tracks_for_singing(session, tmp_path):
    db_session, source_id = session
    humming = SegmentSpan(start=300, end=340, label=SegmentLabel.HUMMING, confidence=None, model="fake@1")

    _run_with_spans(db_session, source_id, tmp_path, [_singing(100, 140, 0.9), _singing(200, 220), humming])

    db_session.rollback()  # only what was committed counts
    tracks = list_tracks(db_session, source_id)
    assert [(t.start_time, t.end_time, t.title, t.artist, t.method, t.confidence) for t in tracks] == [
        (100, 140, None, None, TrackMethod.SEGMENT, 0.9)
    ]
    assert (
        len(list_segments(db_session, source_id)) == 3
    )  # all segments are kept, only the long singing one is a track
    assert db_session.get_one(SourceRecord, source_id).status == "done"


def test_finalize_source_twice_keeps_one_candidate_and_the_titled_track(session, tmp_path):
    db_session, source_id = session
    _run_with_spans(db_session, source_id, tmp_path, [_singing(100, 140), _singing(500, 560)])
    first, _ = list_tracks(db_session, source_id)
    first_id = first.id
    first.title = "사건의 지평선"  # the user names one of the two candidates
    db_session.commit()

    finalize_source(db_session, db_session.get_one(SourceRecord, source_id))

    tracks = list_tracks(db_session, source_id)
    assert [(t.id, t.start_time, t.title) for t in tracks] == [
        (first_id, 100, "사건의 지평선"),
        (tracks[1].id, 500, None),
    ]
    assert [(s.start_time, s.end_time) for s in list_segments(db_session, source_id)] == [
        (100, 140),
        (500, 560),
    ]


def test_finalize_source_changes_nothing_when_the_candidates_cannot_be_made(session, isolated_data_root):
    db_session, source_id = session
    source = db_session.get_one(SourceRecord, source_id)
    source.status = "segmenting"
    db_session.add(
        ChunkRecord(source_id=source_id, chunk_index=0, status="done", attempt_count=0, audio_path="0.wav")
    )
    db_session.commit()
    (isolated_data_root / str(source_id)).mkdir(parents=True)

    with (
        patch.object(pipeline_module, "replace_candidate_tracks", side_effect=RuntimeError("no tracks")),
        pytest.raises(RuntimeError, match="no tracks"),
    ):
        finalize_source(db_session, source)

    db_session.rollback()
    assert db_session.get_one(SourceRecord, source_id).status == "segmenting"  # a restart will redo it all
    assert (isolated_data_root / str(source_id)).exists()  # and still has its audio


def test_default_processor_yields_no_segments(session, tmp_path):
    db_session, source_id = session

    with patch.object(pipeline_module, "extract_and_chunk", return_value=_two_chunks(tmp_path)):
        process_upload_job(db_session, source_id, tmp_path / "upload.mp4")

    assert list_segments(db_session, source_id) == []
    assert list_tracks(db_session, source_id) == []
    assert db_session.get_one(SourceRecord, source_id).status == "done"


def test_production_executor_uses_two_workers():
    """Each worker loads torch and a 330 MB checkpoint (specs/018 R6), so the pool stays small."""
    with PRODUCTION_EXECUTOR_FACTORY() as executor:
        assert isinstance(executor, ProcessPoolExecutor)
        assert executor._max_workers == 2
    assert pipeline_module.MAX_CHUNK_WORKERS == 2


@pytest.mark.integration
@pytest.mark.parametrize("fails", [False, True])
def test_finalize_saves_loudness_before_removing_audio(
    session, isolated_data_root, monkeypatch, caplog, fails
):
    db_session, source_id = session
    source = db_session.get_one(SourceRecord, source_id)
    source_dir = isolated_data_root / str(source_id)
    source_dir.mkdir(parents=True)
    windows = [(source_dir / "0.wav", 0.0, 2.0), (source_dir / "1.wav", 1.0, 3.0)]
    # Insert in reverse order so the arguments must follow chunk_index.
    for index in (1, 0):
        path, start, end = windows[index]
        path.touch()
        db_session.add(
            ChunkRecord(
                source_id=source_id,
                chunk_index=index,
                status="done",
                audio_path=str(path),
                start_time=start,
                end_time=end,
            )
        )
    db_session.commit()
    calls = []
    values = [1, 2, 3]

    def stitch(chunks: list[tuple[Path, float, float]]) -> list[int]:
        assert all(path.is_file() for path, _, _ in chunks)
        calls.append(chunks)
        if fails:
            raise RuntimeError("cannot read audio")
        return values.copy()

    monkeypatch.setattr(pipeline_module, "stitch_loudness", stitch)
    finalize_source(db_session, source)
    db_session.rollback()
    saved = db_session.get(SourceLoudnessRecord, source_id)
    assert calls == [windows]
    assert source.status == "done"
    assert not source_dir.exists()
    if fails:
        assert saved is None
        assert f"Loudness failed for source {source_id}" in caplog.text
        assert "cannot read audio" in caplog.text
    else:
        assert saved.values == [1, 2, 3]
        source_dir.mkdir()
        for path, _, _ in windows:
            path.touch()
        values[:] = [4, 5, 6]
        finalize_source(db_session, source)
        db_session.rollback()
        assert db_session.query(SourceLoudnessRecord).count() == 1
        assert db_session.get_one(SourceLoudnessRecord, source_id).values == [4, 5, 6]
        assert not source_dir.exists()


@pytest.mark.integration
@pytest.mark.parametrize("case", ["missing", "start", "end", "empty"])
def test_finalize_skips_loudness_when_chunk_audio_is_missing(session, isolated_data_root, monkeypatch, case):
    db_session, source_id = session
    source_dir = isolated_data_root / str(source_id)
    source_dir.mkdir(parents=True)
    path = source_dir / "0.wav"
    path.touch()
    if case != "empty":
        db_session.add_all(
            [
                ChunkRecord(
                    source_id=source_id,
                    chunk_index=0,
                    status="done",
                    audio_path=str(path),
                    start_time=0,
                    end_time=2,
                ),
                ChunkRecord(
                    source_id=source_id,
                    chunk_index=1,
                    status="done",
                    audio_path=str(source_dir / "missing.wav") if case == "missing" else str(path),
                    start_time=None if case == "start" else 1,
                    end_time=None if case == "end" else 3,
                ),
            ]
        )
    db_session.commit()
    stitch = Mock(side_effect=AssertionError("must not compute incomplete audio"))
    monkeypatch.setattr(pipeline_module, "stitch_loudness", stitch)

    finalize_source(db_session, db_session.get_one(SourceRecord, source_id))

    stitch.assert_not_called()
    assert db_session.get(SourceLoudnessRecord, source_id) is None
    assert db_session.get_one(SourceRecord, source_id).status == "done"
    assert not source_dir.exists()
