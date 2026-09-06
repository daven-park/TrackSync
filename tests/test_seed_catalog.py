import pytest

from setlister.catalog.seed_catalog import load_seed_catalog

pytestmark = pytest.mark.unit


def test_load_seed_catalog_parses_csv_rows(tmp_path):
    csv_path = tmp_path / "catalog.csv"
    csv_path.write_text("song_id,title,artist\ns001,Test Title,Test Artist\n")

    songs = load_seed_catalog(csv_path)

    assert len(songs) == 1
    assert songs[0].song_id == "s001"
    assert songs[0].title == "Test Title"
    assert songs[0].artist == "Test Artist"
