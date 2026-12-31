import logging
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SegmentLabel,
    SourceRecord,
    SourceStatus,
    TrackCorrectionRecord,
    TrackMethod,
    UserRecord,
)
from setlister.ingest import pipeline
from setlister.recognition import bundle, clews, service
from setlister.recognition.candidates import RankedSong, RecognitionMode, RecognitionStats
from setlister.recognition.runtime import (
    RecognitionRuntime,
    RecognitionTimeout,
    RuntimeConfig,
    RuntimeReport,
    RuntimeStatus,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import replace_chunk_segments
from setlister.tracklist.service import confirm_track_suggestion, list_track_suggestions, list_tracks

pytestmark = pytest.mark.unit


class FakeRanker:
    def __init__(self, check: Callable[[], None] | None = None) -> None:
        self.calls: list[float] = []
        self.check = check

    @property
    def model(self) -> str:
        return "fixture@1"

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        assert audio.is_file()
        self.calls.append(start)
        if self.check:
            self.check()
        return [
            RankedSong(song=Song(song_id=name, title=name, artist="artist"), score=1.0 / i)
            for i, name in enumerate("AABCD", 1)
        ]


def install_runtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, ranker: FakeRanker, *, fail_load: bool = False
) -> RecognitionRuntime:
    def load(bundle: Path) -> FakeRanker:
        if fail_load:
            raise RuntimeError("load failed")
        return ranker

    runtime = RecognitionRuntime(
        RuntimeConfig(
            mode=RecognitionMode.SUGGEST,
            bundle=tmp_path,
            checkpoint_rights_confirmed=True,
            catalog_rights_confirmed=True,
        ),
        verify=lambda path: None,
        load=load,
    )
    monkeypatch.setattr(pipeline, "SONG_RECOGNITION", runtime)
    return runtime


def make_job(session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SourceRecord:
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    monkeypatch.setattr(pipeline, "stitch_loudness", lambda windows: [0.0])
    owner = UserRecord(google_sub="local", email="local@example.test")
    session.add(owner)
    session.flush()
    source = SourceRecord(user_id=owner.id, status=SourceStatus.SEGMENTING)
    session.add(source)
    session.flush()
    audio = pipeline.DATA_ROOT / str(source.id) / "test.wav"
    audio.parent.mkdir(parents=True)
    audio.touch()
    session.add(
        ChunkRecord(
            source_id=source.id,
            chunk_index=0,
            status=ChunkStatus.DONE,
            audio_path=str(audio),
            start_time=0,
            end_time=200,
        )
    )
    replace_chunk_segments(
        session,
        source.id,
        0,
        [
            SegmentSpan(
                start=start, end=start + 40, confidence=0.9, label=SegmentLabel.SINGING, model="test@1"
            )
            for start in (10, 100)
        ],
    )
    session.commit()
    return source


@pytest.fixture
def job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Session, SourceRecord]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session, make_job(session, tmp_path, monkeypatch)
    engine.dispose()


def assert_done(source: SourceRecord) -> None:
    assert source.status is SourceStatus.DONE
    assert not (pipeline.DATA_ROOT / str(source.id)).exists()


def test_open_returns_none_by_default_and_rejects_unknown_mode() -> None:
    assert service.open_song_recognition({}) is None
    assert service.open_song_recognition({service.MODE_ENV: "off"}) is None
    for mode in ("autofill", "SUGGEST"):
        with pytest.raises(ValueError, match=service.MODE_ENV):
            service.open_song_recognition({service.MODE_ENV: mode})


def test_open_suggest_gates_without_touching_child(tmp_path: Path) -> None:
    child = Mock()
    env = {service.MODE_ENV: "suggest"}
    for key in (service.CHECKPOINT_RIGHTS_ENV, service.CATALOG_RIGHTS_ENV):
        for value in (None, "1", "True"):
            if value is not None:
                env[key] = value
            runtime = service.open_song_recognition(env, start_child=child)
            assert runtime and runtime.status is RuntimeStatus.RIGHTS_UNCONFIRMED
        env[key] = "true"
    for path in (None, "", str(tmp_path / "missing"), str(tmp_path)):
        if path is not None:
            env[service.BUNDLE_ENV] = path
        runtime = service.open_song_recognition(env, start_child=child)
        assert runtime and runtime.status is (
            RuntimeStatus.PENDING if path == str(tmp_path) else RuntimeStatus.BUNDLE_MISSING
        )
    child.assert_not_called()


def test_service_uses_package_loaders(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert service.verify_named_bundle is bundle.verify_named_bundle
    fake = Mock(return_value=FakeRanker())
    monkeypatch.setattr(clews, "load_suggest_ranker", fake)
    assert service.load_bundle_ranker(tmp_path) is fake.return_value
    fake.assert_called_once_with(tmp_path)
    assert not hasattr(service, "SCRIPTS_DIR")


@pytest.mark.parametrize("gated", [False, True])
def test_finalize_unchanged_when_runtime_absent_or_gated(
    job, monkeypatch: pytest.MonkeyPatch, gated: bool
) -> None:
    session, source = job
    child = Mock()
    runtime = service.open_song_recognition({service.MODE_ENV: "suggest"} if gated else {}, start_child=child)
    monkeypatch.setattr(pipeline, "SONG_RECOGNITION", runtime)
    commits = Mock()
    event.listen(session, "after_commit", commits)
    pipeline.finalize_source(session, source)
    commits.assert_called_once()
    child.assert_not_called()
    assert not list_track_suggestions(session, source.id)
    assert_done(source)


def test_finalize_saves_top3_per_candidate_without_naming(
    job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, source = job
    ranker = FakeRanker()
    install_runtime(tmp_path, monkeypatch, ranker)
    pipeline.finalize_source(session, source)
    assert_done(source)
    assert ranker.calls == [10, 30, 100, 120]
    suggestions = list_track_suggestions(session, source.id)
    assert len(suggestions) == 2
    for track in list_tracks(session, source.id):
        assert (track.title, track.artist, track.method, track.confidence) == (
            None,
            None,
            TrackMethod.SEGMENT,
            0.9,
        )
        assert [(s.rank, s.title) for s in suggestions[track.id]] == [(1, "A"), (2, "B"), (3, "C")]


def test_finalize_logs_one_suggestion_summary_for_all_tracks(
    job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    session, source = job
    ranker = FakeRanker()
    install_runtime(tmp_path, monkeypatch, ranker)

    with caplog.at_level(logging.INFO, logger="setlister.ingest.pipeline"):
        pipeline.finalize_source(session, source)

    summaries = [
        record
        for record in caplog.records
        if record.name == "setlister.ingest.pipeline"
        and record.getMessage().startswith("Song suggestions for source ")
    ]
    (summary,) = summaries
    assert re.fullmatch(
        rf"Song suggestions for source {source.id}: 2 candidates, 2 ranked, "
        r"skipped 0 no_window / 0 empty / 0 failed, 4 windows, inference \d+\.\ds",
        summary.getMessage(),
    )
    assert summary.levelname == "INFO"
    assert summary.exc_info is None
    assert ranker.calls == [10, 30, 100, 120]
    assert_done(source)


def test_ranker_runs_without_pending_writes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    url = f"sqlite:///{tmp_path / 'jobs.db'}"
    engine = make_engine(url)
    writer = make_engine(url + "?timeout=0.1")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        source = make_job(session, tmp_path, monkeypatch)
        writes: list[int] = []

        def write() -> None:
            assert not (session.new or session.dirty or session.deleted)
            with Session(writer) as other:
                n = len(writes)
                other.add(UserRecord(google_sub=str(n), email=f"{n}@example.test"))
                other.commit()
                writes.append(n)

        install_runtime(tmp_path, monkeypatch, FakeRanker(write))
        pipeline.finalize_source(session, source)
        assert writes == [0, 1, 2, 3]
    engine.dispose()
    writer.dispose()


@pytest.mark.parametrize("failure", ["rank", "timeout", "load", "save"])
def test_failures_do_not_block_finalization(
    job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str
) -> None:
    session, source = job

    def fail() -> None:
        if failure == "timeout":
            raise RecognitionTimeout
        raise RuntimeError("rank failed")

    ranker = FakeRanker(fail)
    runtime = install_runtime(tmp_path, monkeypatch, ranker, fail_load=failure == "load")
    if failure == "save":
        monkeypatch.setattr(
            pipeline, "recognize_candidates", Mock(side_effect=RuntimeError(f"private {tmp_path}"))
        )
    pipeline.finalize_source(session, source)
    assert_done(source)
    assert not list_track_suggestions(session, source.id)
    if failure == "timeout":
        assert runtime.status is RuntimeStatus.TIMED_OUT
        assert ranker.calls == [10]
    elif failure == "load":
        assert runtime.status is RuntimeStatus.LOAD_FAILED
    elif failure == "save":
        assert caplog.messages == [f"Song suggestions stopped for source {source.id}: RuntimeError"]
        assert str(tmp_path) not in caplog.text and "private" not in caplog.text
    else:
        assert ranker.calls == [10, 100]


def test_refinalize_keeps_three_and_preserves_confirmed(
    job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    session, source = job
    monkeypatch.setattr(pipeline, "remove_source_dir", lambda source_id: None)
    install_runtime(tmp_path, monkeypatch, FakeRanker())
    pipeline.finalize_source(session, source)
    first, _ = list_tracks(session, source.id)
    owner = session.get(UserRecord, source.user_id)
    confirm_track_suggestion(
        session, first, owner, list_track_suggestions(session, source.id)[first.id][0].id
    )
    correction = session.scalars(select(TrackCorrectionRecord)).one().id
    source.status = SourceStatus.SEGMENTING
    session.commit()
    pipeline.finalize_source(session, source)
    confirmed, remaining = list_tracks(session, source.id)
    assert confirmed.title == "A" and remaining.title is None
    assert session.scalars(select(TrackCorrectionRecord)).one().id == correction
    assert [s.title for s in list_track_suggestions(session, source.id)[remaining.id]] == ["A", "B", "C"]


def test_local_recognizer_takes_precedence(job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    session, source = job
    ranker = FakeRanker()
    install_runtime(tmp_path, monkeypatch, ranker)
    local = Mock(return_value=None)
    monkeypatch.setattr(pipeline, "LOCAL_RECOGNIZER", local)
    pipeline.finalize_source(session, source)
    assert local.call_count == 2
    assert not ranker.calls


@pytest.mark.parametrize("mode", ["absent", "rights", "ready", "load", "local", "partial", "prepare"])
def test_finalize_records_recognition_for_timer(
    job, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    session, source = job
    timer = pipeline.AnalysisTimer()
    runtime = None
    if mode == "rights":
        runtime = service.open_song_recognition({service.MODE_ENV: "suggest"})
    elif mode not in ("absent", "local"):
        runtime = install_runtime(tmp_path, monkeypatch, FakeRanker(), fail_load=mode == "load")
    monkeypatch.setattr(pipeline, "SONG_RECOGNITION", runtime)
    if mode == "local":
        monkeypatch.setattr(pipeline, "LOCAL_RECOGNIZER", Mock(return_value=None))
    if mode == "prepare":
        monkeypatch.setattr(runtime, "prepare", Mock(side_effect=RuntimeError("prepare failed")))
    if mode == "partial":
        recognize = pipeline.recognize_candidates
        calls = 0

        def stop_after_first(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("save failed")
            return recognize(*args, **kwargs)

        monkeypatch.setattr(pipeline, "recognize_candidates", stop_after_first)
    observed: list[RecognitionStats | None] = []

    def before_commit(db: Session) -> None:
        if source.status is SourceStatus.DONE:
            observed.append(timer.timing().recognition_stats)

    event.listen(session, "before_commit", before_commit)
    try:
        pipeline.finalize_source(session, source, timer=timer)
    finally:
        event.remove(session, "before_commit", before_commit)
    assert_done(source)
    timing = timer.timing()
    stats, report = timing.recognition_stats, timing.recognition_runtime
    assert observed == [stats]
    if mode == "local":
        assert stats is None and report is None
        return
    assert stats is not None and stats.candidates == 2
    if mode in ("ready", "partial"):
        expected = 2 if mode == "ready" else 1
        assert stats.mode is RecognitionMode.SUGGEST
        assert stats.ranked == expected and stats.suggestions_saved == 3 * expected
        assert report is not None and report.status is RuntimeStatus.READY
    else:
        assert stats.mode is RecognitionMode.OFF and stats.ranked == 0
        if mode == "absent":
            assert report is None
        else:
            expected_status = {
                "rights": RuntimeStatus.RIGHTS_UNCONFIRMED,
                "load": RuntimeStatus.LOAD_FAILED,
                "prepare": RuntimeStatus.PENDING,
            }[mode]
            assert report is not None and report.status is expected_status


def test_recording_failure_does_not_block_finalize(
    job, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    session, source = job
    monkeypatch.setattr(pipeline, "SONG_RECOGNITION", None)
    timer = pipeline.AnalysisTimer()
    record = timer._recognition

    def broken_record(stats: RecognitionStats, report: RuntimeReport | None) -> None:
        with monkeypatch.context() as patcher:
            patcher.setattr(timer, "_lock", Mock())
            record(stats, report)

    monkeypatch.setattr(timer, "_recognition", broken_record)
    pipeline.finalize_source(session, source, timer=timer)
    assert_done(source)
    assert timer.timing().recognition_stats is None
    assert caplog.messages == ["Analysis recognition timing skipped: TypeError"]
