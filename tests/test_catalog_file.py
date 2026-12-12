import pytest
from pydantic import ValidationError

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.catalog.seed_catalog import CATALOG_COLUMNS, load_catalog, write_catalog

pytestmark = pytest.mark.unit

ENTRIES = [
    CatalogEntry(
        song_id="s001",
        title="Dynamite, Pt. 1",  # a comma: the file must quote it
        artist="BTS",
        itunes_track_id=1,
        duration_seconds=199.0,
        origin=CatalogOrigin.SEED,
    ),
    CatalogEntry(
        song_id="it2",
        title="Hype Boy",
        artist="NewJeans",
        itunes_track_id=2,
        duration_seconds=179.4,
        origin=CatalogOrigin.CHART,
    ),
]


def test_catalog_round_trips_through_csv(tmp_path):
    path = tmp_path / "catalog.csv"

    write_catalog(path, ENTRIES)

    assert path.read_text().splitlines()[0] == "song_id,title,artist,itunes_track_id,duration_seconds,origin"
    assert tuple(path.read_text().splitlines()[0].split(",")) == CATALOG_COLUMNS
    assert "it2,Hype Boy,NewJeans,2,179.4,chart" in path.read_text().splitlines()
    assert load_catalog(path) == ENTRIES


@pytest.mark.parametrize(
    ("text", "row"),
    [
        pytest.param("song_id,title,artist\ns001,A,B\n", 1, id="missing-columns-in-header"),
        pytest.param(
            "song_id,title,artist,itunes_track_id,duration_seconds,origin,extra\n", 1, id="extra-column"
        ),
        pytest.param(
            "song_id,title,artist,itunes_track_id,duration_seconds,origin\n"
            "s001,A,B,1,100.0,seed\ns002,C,D,2,100.0\n",
            3,
            id="short-row",
        ),
    ],
)
def test_load_catalog_rejects_wrong_columns_with_the_row_number(tmp_path, text, row):
    path = tmp_path / "catalog.csv"
    path.write_text(text)

    with pytest.raises(ValueError, match=f"row {row}"):
        load_catalog(path)


def test_load_catalog_rejects_bad_values(tmp_path):
    path = tmp_path / "catalog.csv"
    path.write_text(
        "song_id,title,artist,itunes_track_id,duration_seconds,origin\ns001,A,B,1,100.0,somewhere\n"
    )

    with pytest.raises(ValidationError, match="origin"):
        load_catalog(path)
