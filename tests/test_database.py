from unittest.mock import patch

import pytest

from setlister.api.database import get_db, make_engine

pytestmark = pytest.mark.unit


def test_make_engine_with_non_sqlite_url_skips_sqlite_only_options():
    # A real postgres/mysql driver isn't installed (and shouldn't need to be,
    # per CONTRIBUTING.md's lean-infra stance) -- mock the create_engine
    # boundary to verify our branching logic instead of a real DBAPI.
    with patch("setlister.api.database.create_engine") as mock_create_engine:
        make_engine("postgresql://user:pass@localhost/db")

    mock_create_engine.assert_called_once_with("postgresql://user:pass@localhost/db")


def test_get_db_yields_a_session_and_closes_it_afterwards():
    gen = get_db()

    session = next(gen)
    assert session is not None

    with pytest.raises(StopIteration):
        next(gen)
