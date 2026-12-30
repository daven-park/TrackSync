from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_recognition_service import FakeRanker, install_runtime, make_job

from setlister.api import main
from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.db.database import Base, get_db, make_engine
from setlister.ingest import pipeline
from setlister.ingest.orchestrator import CLASSIFIER_ENV
from setlister.recognition.runtime import RuntimeStatus
from setlister.recognition.service import CATALOG_RIGHTS_ENV, CHECKPOINT_RIGHTS_ENV, MODE_ENV

pytestmark = pytest.mark.integration


def test_suggestions_from_finalize_are_listed_and_confirmable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    def override() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(main.app.dependency_overrides, get_db, override)
    install_runtime(tmp_path, monkeypatch, FakeRanker())
    with Session(engine) as session:
        source = make_job(session, tmp_path, monkeypatch)
        pipeline.finalize_source(session, source)
        job_id = source.id
        token = issue_session_token(source.user_id)
    client = TestClient(main.app)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    response = client.get(f"/timeline/{job_id}")
    assert response.status_code == 200
    track = response.json()["tracks"][0]
    assert track["title"] is None
    assert [song["title"] for song in track["suggestions"]] == ["A", "B", "C"]
    response = client.post(
        f"/jobs/{job_id}/tracks/{track['id']}/confirm-suggestion",
        json={"suggestionId": track["suggestions"][1]["id"]},
    )
    assert response.status_code == 200
    assert response.json()["title"] == "B"
    engine.dispose()


def test_lifespan_installs_and_closes_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    engine = make_engine("sqlite:///:memory:")
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    for key in (MODE_ENV, CHECKPOINT_RIGHTS_ENV, CATALOG_RIGHTS_ENV):
        monkeypatch.delenv(key, raising=False)
    recovered = []
    monkeypatch.setattr(main, "recover_on_startup", lambda: recovered.append(pipeline.SONG_RECOGNITION))
    monkeypatch.setattr(main, "recover_monitors_on_startup", lambda: None)
    with TestClient(main.app):
        assert pipeline.SONG_RECOGNITION is None
    monkeypatch.setenv(MODE_ENV, "suggest")
    with TestClient(main.app):
        runtime = pipeline.SONG_RECOGNITION
        assert runtime and runtime.status is RuntimeStatus.RIGHTS_UNCONFIRMED
        assert recovered == [None, runtime]
        close = Mock(wraps=runtime.close)
        monkeypatch.setattr(runtime, "close", close)
    close.assert_called_once_with()
    assert pipeline.SONG_RECOGNITION is None
    engine.dispose()
