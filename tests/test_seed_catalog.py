import pytest
from pydantic import ValidationError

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


def test_load_seed_catalog_rejects_row_missing_a_column(tmp_path):
    csv_path = tmp_path / "catalog.csv"
    csv_path.write_text("song_id,title\ns001,Test Title\n")  # no artist column

    with pytest.raises(ValidationError, match="artist"):
        load_seed_catalog(csv_path)


def test_load_seed_catalog_rejects_row_with_unexpected_extra_column(tmp_path):
    csv_path = tmp_path / "catalog.csv"
    csv_path.write_text("song_id,title,artist,bogus\ns001,Test Title,Test Artist,huh\n")

    with pytest.raises(ValidationError, match="bogus"):
        load_seed_catalog(csv_path)
