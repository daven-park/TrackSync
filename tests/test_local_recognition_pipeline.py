from pathlib import Path
from unittest.mock import Mock, call

import pytest
from sqlalchemy.orm import Session

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SegmentLabel,
    SourceRecord,
    SourceStatus,
    TrackMethod,
    TrackRecord,
    UserRecord,
)
from setlister.ingest import pipeline
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import replace_chunk_segments
from setlister.tracklist.service import list_tracks

pytestmark = pytest.mark.unit


def test_finalize_records_only_accepted_recognition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    with Session(engine) as session:
        user = UserRecord(google_sub="local", email="local@example.test")
        session.add(user)
        session.flush()
        source = SourceRecord(user_id=user.id, status=SourceStatus.SEGMENTING)
        session.add(source)
        session.flush()
        source_dir = pipeline.DATA_ROOT / str(source.id)
        source_dir.mkdir(parents=True)
        audio = source_dir / "chunk.wav"
        audio.touch()
        chunk_ranges = [
            (ChunkStatus.DONE, 100, 400, audio),
            (ChunkStatus.FAILED, 390, 600, audio),
            (ChunkStatus.DONE, None, 600, audio),
            (ChunkStatus.DONE, 390, None, audio),
            (ChunkStatus.DONE, 390, 600, source_dir / "missing.wav"),
        ]
        for index, (status, start, end, path) in enumerate(chunk_ranges):
            session.add(
                ChunkRecord(
                    source_id=source.id,
                    chunk_index=index,
                    status=status,
                    audio_path=str(path),
                    start_time=start,
                    end_time=end,
                )
            )
        session.add(
            TrackRecord(source_id=source.id, start_time=10, title="Manual title", method=TrackMethod.MANUAL)
        )
        replace_chunk_segments(
            session,
            source.id,
            0,
            [
                SegmentSpan(
                    start=start, end=start + 40, confidence=0.9, label=SegmentLabel.SINGING, model="test@1"
                )
                for start in (0, 110, 170, 230, 395, 500)
            ],
        )
        session.commit()

        def recognize(path: Path, start: float) -> tuple[str, str] | None:
            assert path.is_file()
            if start == 130:
                raise RuntimeError("model failed")
            return ("Local title", "Local artist") if start == 10 else None

        recognizer = Mock(side_effect=recognize)
        monkeypatch.setattr(pipeline, "LOCAL_RECOGNIZER", recognizer)
        pipeline.finalize_source(session, source)

        assert recognizer.call_args_list == [call(audio, 10), call(audio, 70), call(audio, 130)]
        assert source.status is SourceStatus.PARTIAL
        assert not source_dir.exists()
        assert "model failed" in caplog.text
        tracks = list_tracks(session, source.id)
        assert [(t.title, t.artist, t.method, t.confidence) for t in tracks] == [
            ("Manual title", None, TrackMethod.MANUAL, None),
            ("Local title", "Local artist", TrackMethod.EMBEDDING, None),
            (None, None, TrackMethod.SEGMENT, 0.9),
            (None, None, TrackMethod.SEGMENT, 0.9),
            (None, None, TrackMethod.SEGMENT, 0.9),
            (None, None, TrackMethod.SEGMENT, 0.9),
        ]
        pipeline.finalize_source(session, source)
        assert recognizer.call_count == 3
        assert list_tracks(session, source.id)[1].id == tracks[1].id


def test_finalize_saves_unconfirmed_suggestions(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from setlister.catalog.models import Song
    from setlister.tracklist.service import list_track_suggestions

    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    with Session(engine) as session:
        user = UserRecord(google_sub="local-review", email="review@example.test")
        session.add(user)
        session.flush()
        source = SourceRecord(user_id=user.id, status=SourceStatus.SEGMENTING)
        session.add(source)
        session.flush()
        source_dir = pipeline.DATA_ROOT / str(source.id)
        source_dir.mkdir(parents=True)
        audio = source_dir / "chunk.wav"
        audio.touch()
        session.add(
            ChunkRecord(
                source_id=source.id,
                chunk_index=0,
                status=ChunkStatus.DONE,
                audio_path=str(audio),
                start_time=0,
                end_time=50,
            )
        )
        replace_chunk_segments(
            session,
            source.id,
            0,
            [SegmentSpan(start=0, end=40, confidence=0.9, label=SegmentLabel.SINGING, model="test@1")],
        )
        session.commit()
        songs = [Song(song_id=str(index), title=f"Song {index}", artist="Performer") for index in range(3)]
        recog = Mock(return_value=songs)
        monkeypatch.setattr(pipeline, "LOCAL_RECOGNIZER", recog)
        pipeline.finalize_source(session, source)
        [track] = list_tracks(session, source.id)
        assert track.title is None and track.artist is None
        assert track.method is TrackMethod.SEGMENT and track.confidence == 0.9
        assert [choice.song_id for choice in list_track_suggestions(session, source.id)[track.id]] == [
            "0",
            "1",
            "2",
        ]
        assert source.status is SourceStatus.DONE and not source_dir.exists()
        recog.assert_called_once_with(audio, 0.0)
