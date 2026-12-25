import sys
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
from setlister.recognition import service
from setlister.recognition.candidates import RankedSong, RecognitionMode
from setlister.recognition.runtime import RecognitionRuntime, RecognitionTimeout, RuntimeConfig, RuntimeStatus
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


def test_scripts_loaders_delegate_and_extend_path_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    scripts = str(service.SCRIPTS_DIR)
    assert (service.SCRIPTS_DIR / "recognition_bundle.py").is_file()
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != scripts])
    verifier, loader = Mock(), Mock()
    monkeypatch.setitem(sys.modules, "recognition_bundle", verifier)
    monkeypatch.setitem(sys.modules, "local_recognition", loader)
    for _ in range(2):
        service.verify_bundle(tmp_path)
        assert service.load_bundle_ranker(tmp_path) is loader.load_suggest_ranker.return_value
    verifier.verify_bundle.assert_called_with(tmp_path)
    loader.load_suggest_ranker.assert_called_with(tmp_path)
    assert sys.path.count(scripts) == 1


def test_real_verify_rejects_empty_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", sys.path.copy())
    with pytest.raises(FileNotFoundError):
        service.verify_bundle(tmp_path)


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
    assert ranker.calls == [10, 100]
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
        assert writes == [0, 1]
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
