import threading
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.main import app
from setlister.db.database import Base, make_engine
from setlister.db.models import ChunkRecord, SourceRecord, UserRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest import resume as resume_module
from setlister.ingest.orchestrator import CLASSIFIER_ENV

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def mock_monitor_recovery():
    with patch("setlister.api.main.recover_monitors_on_startup", create=True) as recover:
        yield recover


@pytest.fixture(autouse=True)
def stub_classifier(monkeypatch):
    """Startup recovery picks its classifier from the environment; there is no checkpoint to load here."""
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")


@pytest.fixture(autouse=True)
def isolated_data_root(tmp_path, monkeypatch):
    # Cleanup deletes DATA_ROOT/<id>; in-memory ids would collide with real data/sources/<id>.
    root = tmp_path / "sources"
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", root)
    return root


def test_startup_triggers_incomplete_source_recovery(mock_monitor_recovery):
    with patch("setlister.api.main.recover_on_startup") as mock_recover, TestClient(app):
        pass

    mock_recover.assert_called_once()
    mock_monitor_recovery.assert_called_once()


def test_startup_creates_schema_on_a_fresh_database_before_recovering(monkeypatch):
    """
    A brand-new deployment (or a fresh checkout, before anyone has run the
    seed script) has no tables at all yet. Startup must create the schema
    itself -- via `Base.metadata.create_all` -- before `recover_on_startup`
    queries `sources`/`chunks`, or the app crashes on its very first boot.
    """
    fresh_engine = make_engine("sqlite:///:memory:")
    fresh_session_local = sessionmaker(bind=fresh_engine, autoflush=False, autocommit=False)
    monkeypatch.setattr("setlister.api.main.engine", fresh_engine)
    monkeypatch.setattr(resume_module, "SessionLocal", fresh_session_local)

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_startup_does_not_wait_for_reprocessing(tmp_path, monkeypatch):
    engine = make_engine(f"sqlite:///{tmp_path / 'recovery.db'}")
    session_local = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr("setlister.api.main.engine", engine)
    monkeypatch.setattr(resume_module, "SessionLocal", session_local)

    gate = threading.Event()

    class GatedExecutor(ThreadPoolExecutor):
        def submit(self, fn, /, *args, **kwargs):
            def gated():
                gate.wait(timeout=10)
                return fn(*args, **kwargs)

            return super().submit(gated)

    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", GatedExecutor)

    Base.metadata.create_all(engine)
    with session_local() as setup:
        user = UserRecord(google_sub="sub-restart", email="r@example.com")
        setup.add(user)
        setup.commit()
        source = SourceRecord(user_id=user.id, status="segmenting")
        setup.add(source)
        setup.commit()
        stuck = ChunkRecord(
            source_id=source.id, chunk_index=0, status="processing", attempt_count=0, audio_path="0.wav"
        )
        setup.add(stuck)
        setup.commit()
        source_id = source.id

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        with session_local() as check:
            assert check.get(SourceRecord, source_id).status == "segmenting"

        gate.set()
        deadline = time.monotonic() + 10
        status = "segmenting"
        while time.monotonic() < deadline:
            with session_local() as check:
                status = check.get(SourceRecord, source_id).status
            if status == "done":
                break
            time.sleep(0.05)

    assert status == "done"
