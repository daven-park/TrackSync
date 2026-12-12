import pytest
from sqlalchemy.orm import sessionmaker

from setlister.api import seed as seed_module
from setlister.db.database import make_engine
from setlister.db.models import SongRecord

pytestmark = pytest.mark.integration


def _patch_engine(monkeypatch):
    test_engine = make_engine("sqlite:///:memory:")
    test_session_local = sessionmaker(bind=test_engine)
    monkeypatch.setattr(seed_module, "engine", test_engine)
    monkeypatch.setattr(seed_module, "SessionLocal", test_session_local)
    return test_session_local


CATALOG = (
    "song_id,title,artist,itunes_track_id,duration_seconds,origin\n"
    "s001,Test Title,Test Artist,1,200.0,seed\n"
    "it2,Other Title,Other Artist,2,180.5,chart\n"
)


def test_seed_loads_catalog_into_database(tmp_path, monkeypatch):
    catalog_path = tmp_path / "catalog.csv"
    catalog_path.write_text(CATALOG)
    test_session_local = _patch_engine(monkeypatch)

    first = seed_module.seed(catalog_path)
    second = seed_module.seed(catalog_path)  # merge, not insert: running it again changes nothing

    assert (first, second) == (2, 2)
    with test_session_local() as session:
        song = session.get(SongRecord, "s001")
        assert song is not None
        assert song.title == "Test Title"
        assert session.query(SongRecord).count() == 2
        other = session.get(SongRecord, "it2")
        assert other is not None
        assert (other.title, other.artist) == ("Other Title", "Other Artist")


def test_main_prints_seed_count(tmp_path, monkeypatch, capsys):
    catalog_path = tmp_path / "catalog.csv"
    catalog_path.write_text(CATALOG)
    _patch_engine(monkeypatch)
    monkeypatch.setattr(seed_module, "DEFAULT_CATALOG", catalog_path)

    seed_module.main()

    assert "Seeded 2 songs" in capsys.readouterr().out
