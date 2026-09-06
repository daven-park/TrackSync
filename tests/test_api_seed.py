import pytest
from sqlalchemy.orm import sessionmaker

from setlister.api import seed as seed_module
from setlister.api.database import make_engine
from setlister.api.models import SongRecord

pytestmark = pytest.mark.integration


def _patch_engine(monkeypatch):
    test_engine = make_engine("sqlite:///:memory:")
    test_session_local = sessionmaker(bind=test_engine)
    monkeypatch.setattr(seed_module, "engine", test_engine)
    monkeypatch.setattr(seed_module, "SessionLocal", test_session_local)
    return test_session_local


def test_seed_loads_catalog_into_database(tmp_path, monkeypatch):
    catalog_path = tmp_path / "catalog.csv"
    catalog_path.write_text("song_id,title,artist\ns001,Test Title,Test Artist\n")
    test_session_local = _patch_engine(monkeypatch)

    count = seed_module.seed(catalog_path)

    assert count == 1
    with test_session_local() as session:
        song = session.get(SongRecord, "s001")
        assert song is not None
        assert song.title == "Test Title"


def test_main_prints_seed_count(tmp_path, monkeypatch, capsys):
    catalog_path = tmp_path / "catalog.csv"
    catalog_path.write_text("song_id,title,artist\ns001,Test Title,Test Artist\n")
    _patch_engine(monkeypatch)
    monkeypatch.setattr(seed_module, "DEFAULT_CATALOG", catalog_path)

    seed_module.main()

    assert "Seeded 1 songs" in capsys.readouterr().out
