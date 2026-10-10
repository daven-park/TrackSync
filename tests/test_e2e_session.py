from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api import e2e_session
from setlister.api.auth import decode_session_token
from setlister.db.database import make_engine
from setlister.db.models import UserRecord

pytestmark = pytest.mark.unit


def _configure(monkeypatch: pytest.MonkeyPatch, db_path: Path) -> None:
    monkeypatch.setenv("SETLISTER_DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("SETLISTER_JWT_SECRET", "unit-test-only-secret-0123456789abcdef")


def test_cli_refuses_to_run_without_e2e_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    db_path = tmp_path / "e2e.db"
    _configure(monkeypatch, db_path)
    monkeypatch.delenv("SETLISTER_E2E", raising=False)

    exit_code = e2e_session.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "SETLISTER_E2E=1" in captured.err
    assert captured.out == ""
    assert not db_path.exists()


def test_cli_seeds_one_user_and_prints_a_valid_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    db_path = tmp_path / "e2e.db"
    _configure(monkeypatch, db_path)
    monkeypatch.setenv("SETLISTER_E2E", "1")

    assert e2e_session.main() == 0
    first_token = capsys.readouterr().out.strip()
    assert e2e_session.main() == 0
    second_token = capsys.readouterr().out.strip()

    with Session(make_engine(f"sqlite:///{db_path}")) as session:
        users = session.scalars(select(UserRecord)).all()
    assert [(user.google_sub, user.email) for user in users] == [("e2e-user", "e2e@example.com")]
    assert decode_session_token(first_token) == users[0].id
    assert decode_session_token(second_token) == users[0].id


@pytest.mark.parametrize("missing", ["SETLISTER_DATABASE_URL", "SETLISTER_JWT_SECRET"])
def test_cli_refuses_without_explicit_database_url_and_jwt_secret(
    missing: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    db_path = tmp_path / "e2e.db"
    _configure(monkeypatch, db_path)
    monkeypatch.setenv("SETLISTER_E2E", "1")
    monkeypatch.delenv(missing)

    exit_code = e2e_session.main()

    captured = capsys.readouterr()
    assert exit_code == 1
    assert missing in captured.err
    assert captured.out == ""
    assert not db_path.exists()
