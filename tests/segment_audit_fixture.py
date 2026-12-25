from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    Platform,
    SegmentLabel,
    SegmentRecord,
    SourceLoudnessRecord,
    SourceRecord,
    SourceStatus,
    UserRecord,
)


def write_f096(path: Path) -> None:
    measured_at = datetime(2026, 1, 1, 0, 0)
    sources = [
        (1, SourceStatus.DONE, Platform.YOUTUBE, 25.4),
        (2, SourceStatus.DONE, None, None),
        (3, SourceStatus.PARTIAL, Platform.UPLOAD, 20.0),
        (4, SourceStatus.SEGMENTING, Platform.YOUTUBE, 12.0),
        (5, SourceStatus.DONE, Platform.YOUTUBE, 10.0),
        (6, SourceStatus.FAILED, Platform.YOUTUBE, 30.0),
    ]
    singing, humming, talk, bgm = (
        SegmentLabel.SINGING,
        SegmentLabel.HUMMING,
        SegmentLabel.TALK,
        SegmentLabel.BGM,
    )
    segments = [
        (1, None, 0.0, 5.0, singing, 0.9),
        (1, None, 8.0, 30.0, singing, 0.42),
        (1, None, 10.0, 15.0, talk, None),
        (1, None, 12.0, 14.0, bgm, None),
        (1, None, 14.0, 16.0, talk, None),
        (1, None, 26.0, 27.0, humming, None),
        (1, None, 6.0, 7.0, bgm, None),
        (1, None, 6.5, 7.5, talk, None),
        (2, None, 0.0, 5.0, singing, None),
        (2, None, 5.0, 10.0, talk, None),
        (3, None, 0.0, 12.0, singing, 0.7),
        (4, 0, 0.0, 10.0, talk, None),
        (4, 1, 8.0, 12.0, singing, None),
        (4, 0, 5.0, 5.0, talk, None),
        (5, None, 0.0, 4.0, singing, None),
        (5, 0, 4.0, 8.0, talk, None),
    ]
    done, failed = ChunkStatus.DONE, ChunkStatus.FAILED
    chunks = [
        (1, 0, 0.0, 15.0, done),
        (1, 1, 10.0, 25.4, done),
        (3, 0, 0.0, 15.0, done),
        (3, 1, 10.0, 20.0, failed),
        (4, 0, 0.0, 10.0, done),
        (4, 1, 8.0, 12.5, done),
        (6, 0, 0.0, 30.0, failed),
    ]
    engine = make_engine(f"sqlite:///{path.as_posix()}")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            session.add(
                UserRecord(
                    id=7,
                    google_sub="private-sub-096",
                    email="private-096@example.invalid",
                    created_at=measured_at,
                )
            )
            session.add_all(
                SourceRecord(
                    id=source_id,
                    user_id=7,
                    status=status,
                    platform=platform,
                    duration_seconds=duration,
                    created_at=measured_at,
                    updated_at=measured_at,
                    title="PRIVATE-TITLE-096",
                    source_url="https://example.invalid/private-096",
                    thumbnail_url="https://example.invalid/thumb-096",
                    channel_name="PRIVATE-CHANNEL-096",
                )
                for source_id, status, platform, duration in sources
            )
            session.add_all(
                SegmentRecord(
                    source_id=source_id,
                    chunk_index=chunk_index,
                    start_time=start,
                    end_time=end,
                    label=label,
                    confidence=confidence,
                    model="heuristic@0" if source_id == 2 else "panns@1",
                )
                for source_id, chunk_index, start, end, label, confidence in segments
            )
            session.add_all(
                ChunkRecord(
                    source_id=source_id,
                    chunk_index=chunk_index,
                    start_time=start,
                    end_time=end,
                    status=status,
                    audio_path="C:/private-096/chunk.wav",
                )
                for source_id, chunk_index, start, end, status in chunks
            )
            session.add_all(
                [
                    SourceLoudnessRecord(source_id=1, values=[0] * 26),
                    SourceLoudnessRecord(source_id=4, values={"a": 1}),
                ]
            )
            session.commit()
    finally:
        engine.dispose()

    with closing(sqlite3.connect(path)) as connection:
        connection.execute(
            """
            INSERT INTO segments (source_id, chunk_index, start_time, end_time, label, confidence, model)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (4, 1, 0.0, 1.0, "music", None, "panns@1"),
        )
        connection.commit()
