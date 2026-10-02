from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.database import make_engine
from setlister.api.main import app
from setlister.ingest import resume as resume_module

pytestmark = pytest.mark.integration


def test_startup_triggers_incomplete_source_recovery():
    with patch("setlister.api.main.recover_on_startup") as mock_recover, TestClient(app):
        pass

    mock_recover.assert_called_once()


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
