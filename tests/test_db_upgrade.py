from __future__ import annotations

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.orm import Session

from setlister.api import main
from setlister.db.database import Base, make_engine
from setlister.db.models import (
    SourceRecord,
    SourceStatus,
    TrackMethod,
    TrackRecord,
    TrackSuggestionRecord,
    UserRecord,
)
from setlister.db.upgrade import add_missing_columns

pytestmark = pytest.mark.integration


@pytest.fixture
def old_db(tmp_path: Path) -> Iterator[Engine]:
    engine = make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE track_song_suggestions (id TEXT PRIMARY KEY, track_id INTEGER NOT NULL, "
                "song_id TEXT NOT NULL, title TEXT NOT NULL, artist TEXT NOT NULL, rank INTEGER NOT NULL)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO track_song_suggestions (id, track_id, song_id, title, artist, rank) "
                "VALUES ('suggestion', 1, 'song', 'Title', 'Artist', 1)"
            )
        )
    try:
        yield engine
    finally:
        engine.dispose()


def test_adds_missing_score_column_and_keeps_rows(old_db: Engine) -> None:
    assert add_missing_columns(old_db) == ["track_song_suggestions.score"]
    score = next(
        column
        for column in inspect(old_db).get_columns("track_song_suggestions")
        if column["name"] == "score"
    )
    assert str(score["type"]) == "REAL"
    assert score["nullable"] is True
    assert score["default"] is None
    with old_db.connect() as connection:
        row = connection.execute(text("SELECT * FROM track_song_suggestions")).one()
    assert tuple(row) == ("suggestion", 1, "song", "Title", "Artist", 1, None)


def test_second_run_and_missing_table_change_nothing(old_db: Engine, tmp_path: Path) -> None:
    assert add_missing_columns(old_db) == ["track_song_suggestions.score"]
    assert add_missing_columns(old_db) == []
    empty = make_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    try:
        assert add_missing_columns(empty) == []
        assert inspect(empty).get_table_names() == []
    finally:
        empty.dispose()


def test_lifespan_upgrades_before_serving(
    old_db: Engine, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    order: list[str] = []
    create_all = Base.metadata.create_all

    def create(bind: Engine) -> None:
        assert bind is old_db
        order.append("create_all")
        create_all(bind)

    def upgrade(engine: Engine) -> list[str]:
        assert engine is old_db
        order.append("add_missing_columns")
        return add_missing_columns(engine)

    def recover() -> None:
        order.append("recover_on_startup")
        assert "score" in {column["name"] for column in inspect(old_db).get_columns("track_song_suggestions")}

    monkeypatch.setattr(main, "engine", old_db)
    monkeypatch.setattr(Base.metadata, "create_all", create)
    monkeypatch.setattr(main, "add_missing_columns", upgrade)
    monkeypatch.setattr(main, "recover_on_startup", recover)
    monkeypatch.setattr(
        main, "recover_monitors_on_startup", lambda: order.append("recover_monitors_on_startup")
    )
    monkeypatch.setattr(main, "open_tracking_runtime", lambda *args, **kwargs: None)
    monkeypatch.setattr(main, "open_song_recognition", lambda environ: None)
    caplog.set_level(logging.INFO, logger=main.__name__)
    for _ in range(2):
        with TestClient(main.app) as client:
            assert client.get("/health").status_code == 200
        assert order == [
            "create_all",
            "add_missing_columns",
            "recover_on_startup",
            "recover_monitors_on_startup",
        ]
        order.clear()
    assert caplog.messages.count("Added columns: track_song_suggestions.score") == 1


def test_orm_reads_and_writes_score(tmp_path: Path) -> None:
    engine = make_engine(f"sqlite:///{tmp_path / 'new.db'}")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            owner = UserRecord(google_sub="upgrade", email="upgrade@example.test")
            session.add(owner)
            session.flush()
            source = SourceRecord(user_id=owner.id, status=SourceStatus.DONE)
            session.add(source)
            session.flush()
            track = TrackRecord(source_id=source.id, start_time=0, end_time=20, method=TrackMethod.SEGMENT)
            session.add(track)
            session.flush()
            session.add_all(
                [
                    TrackSuggestionRecord(
                        id="scored",
                        track_id=track.id,
                        song_id="a",
                        title="A",
                        artist="Artist",
                        rank=1,
                        score=0.5,
                    ),
                    TrackSuggestionRecord(
                        id="unscored", track_id=track.id, song_id="b", title="B", artist="Artist", rank=2
                    ),
                ]
            )
            session.commit()
        with Session(engine) as session:
            records = session.scalars(
                select(TrackSuggestionRecord).order_by(TrackSuggestionRecord.rank)
            ).all()
            assert [(record.id, record.score) for record in records] == [("scored", 0.5), ("unscored", None)]
        assert add_missing_columns(engine) == []
    finally:
        engine.dispose()
