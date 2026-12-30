from __future__ import annotations

import os
from collections.abc import Mapping
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from setlister.api import main
from setlister.db.database import make_engine

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("valid_jwt", [True, False])
def test_lifespan_configures_logging_after_the_jwt_check(
    monkeypatch: pytest.MonkeyPatch, valid_jwt: bool
) -> None:
    order: list[str] = []
    original_jwt_secret = main.jwt_secret
    original_create_all = main.Base.metadata.create_all
    engine = make_engine("sqlite:///:memory:")

    def jwt_secret() -> str:
        order.append("jwt")
        return original_jwt_secret()

    def configure(environ: Mapping[str, str]) -> None:
        assert environ is os.environ
        assert environ["SETLISTER_LOG_LEVEL"] == "INFO"
        order.append("logging")

    def create_all(bind: Engine) -> None:
        assert bind is engine
        order.append("create_all")
        original_create_all(bind)

    monkeypatch.setenv("SETLISTER_LOG_LEVEL", "INFO")
    if not valid_jwt:
        monkeypatch.delenv("SETLISTER_JWT_SECRET")
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "jwt_secret", jwt_secret)
    monkeypatch.setattr(main, "configure_logging", configure, raising=False)
    monkeypatch.setattr(main.Base.metadata, "create_all", create_all)
    monkeypatch.setattr(main, "add_missing_columns", Mock(return_value=[]))
    monkeypatch.setattr(main, "recover_on_startup", Mock())
    monkeypatch.setattr(main, "recover_monitors_on_startup", Mock())
    monkeypatch.setattr(main, "open_tracking_runtime", Mock(return_value=None))
    monkeypatch.setattr(main, "open_song_recognition", Mock(return_value=None))
    monkeypatch.setattr(main.pipeline, "SONG_RECOGNITION", None)
    monkeypatch.setattr(main.app.state, "tracking", None, raising=False)
    try:
        if valid_jwt:
            with TestClient(main.app) as client:
                assert client.get("/health").status_code == 200
            assert order == ["jwt", "logging", "create_all"]
        else:
            with (
                pytest.raises(RuntimeError, match="SETLISTER_JWT_SECRET must be set"),
                TestClient(main.app),
            ):
                pass
            assert order == ["jwt"]
    finally:
        engine.dispose()
