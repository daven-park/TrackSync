from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, UserRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.orchestrator import CLASSIFIER_ENV, stub_processor

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def isolated_data_root(tmp_path, monkeypatch):
    # The route writes under DATA_ROOT/<id>; in-memory ids would collide with real data/sources/<id>.
    root = tmp_path / "sources"
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", root)
    return root


@pytest.fixture
def authed_client() -> Generator[TestClient]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with session_local() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.id

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(user_id))

    yield client, session_local

    app.dependency_overrides.clear()


def test_submit_video_job_creates_a_queued_source(authed_client, tmp_path):
    client, session_local = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job") as mock_run:
        response = client.post(
            "/jobs/video",
            files={"file": ("clip.wav", b"fake audio bytes", "audio/wav")},
        )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert isinstance(body["jobId"], int)
    mock_run.assert_called_once()

    with session_local() as session:
        source = session.get(SourceRecord, body["jobId"])
        assert source is not None
        assert source.status == "queued"


def test_submit_video_job_rejects_oversized_upload_mid_stream(authed_client, isolated_data_root):
    client, session_local = authed_client

    with patch("setlister.api.routers.jobs.FREE_TIER_MAX_BYTES", 10):
        response = client.post(
            "/jobs/video",
            files={"file": ("clip.wav", b"this payload is way more than ten bytes", "audio/wav")},
        )

    assert response.status_code == 413
    assert list(isolated_data_root.iterdir()) == []

    with session_local() as session:
        assert session.query(SourceRecord).count() == 0


def test_submit_video_job_without_auth_returns_401():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    response = client.post("/jobs/video", files={"file": ("clip.wav", b"data", "audio/wav")})

    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_submit_video_job_saves_under_the_pipeline_data_root(authed_client, isolated_data_root, monkeypatch):
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    client, _ = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job") as mock_run:
        response = client.post("/jobs/video", files={"file": ("clip.wav", b"fake audio bytes", "audio/wav")})

    job_id = response.json()["jobId"]
    saved = isolated_data_root / str(job_id) / "upload.ready"
    assert saved.read_bytes() == b"fake audio bytes"
    assert not saved.with_name("upload.incoming").exists()
    mock_run.assert_called_once_with(job_id, saved, processor=stub_processor)


def test_upload_schedules_the_configured_processor(authed_client, monkeypatch):
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    client, _ = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job") as mock_run:
        client.post("/jobs/video", files={"file": ("clip.wav", b"fake audio bytes", "audio/wav")})

    assert mock_run.call_args.kwargs == {"processor": stub_processor}


def test_submit_video_job_stores_filename_as_title(authed_client):
    client, session_local = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job"):
        response = client.post("/jobs/video", files={"file": ("clip.wav", b"fake audio bytes", "audio/wav")})

    with session_local() as session:
        source = session.get_one(SourceRecord, response.json()["jobId"])
        assert source.title == "clip.wav"
        assert source.platform == "upload"
        assert source.source_url is None
        assert source.thumbnail_url is None
        assert source.channel_name is None


def test_submit_video_job_ignores_path_components_in_filename(authed_client, isolated_data_root, tmp_path):
    client, session_local = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job"):
        response = client.post(
            "/jobs/video", files={"file": ("../../evil.wav", b"fake audio bytes", "audio/wav")}
        )

    assert response.status_code == 202
    job_id = response.json()["jobId"]
    saved = isolated_data_root / str(job_id) / "upload.ready"
    assert [path for path in tmp_path.rglob("*") if path.is_file()] == [saved]
    with session_local() as session:
        assert session.get_one(SourceRecord, job_id).title == "evil.wav"


def test_submit_video_job_falls_back_to_upload_for_dot_only_filename(authed_client, isolated_data_root):
    client, session_local = authed_client

    with patch("setlister.api.routers.jobs.run_upload_job"):
        response = client.post("/jobs/video", files={"file": ("..", b"fake audio bytes", "audio/wav")})

    assert response.status_code == 202
    job_id = response.json()["jobId"]
    assert (isolated_data_root / str(job_id) / "upload.ready").read_bytes() == b"fake audio bytes"
    with session_local() as session:
        assert session.get_one(SourceRecord, job_id).title == "upload"
