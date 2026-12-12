import math

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.public_timeline import timeline_candidates

pytestmark = pytest.mark.unit


def song(identity: str, title: str) -> CatalogEntry:
    return CatalogEntry(
        song_id=identity,
        title=title,
        artist="artist",
        itunes_track_id=1,
        duration_seconds=180,
        origin=CatalogOrigin.SEED,
    )


def test_public_timeline_requires_unique_complete_title() -> None:
    catalog = [
        song("a", "Candy"),
        song("b", "TOMBOY"),
        song("c", "TOMBOY"),
        song("d", "Butter"),
        song("empty", "..."),
    ]
    text = "header\n0:00 Candy - artist\n03:00 TOMBOY\n06:00 Candy (Live)\n09:00 Butter\n12:00 not Candy\n"
    hints = timeline_candidates("abcdefghijk", text, 1080, catalog)
    assert [(x.start, x.end, x.candidate_song_id) for x in hints] == [(0, 180, "a"), (540, 720, "d")]
    assert hints[0].title == "Candy - artist"
    assert timeline_candidates("abcdefghijk", "0:00 Candy\n03:00 Butter", 600, catalog) == ()
    assert (
        timeline_candidates("abcdefghijk", "0:00 Candy - Butter\n03:00 unknown\n06:00 unknown", 900, catalog)
        == ()
    )
    assert timeline_candidates("abcdefghijk", "0:00 Candy\n0:30 unknown\n1:00 Butter", 2000, catalog) == ()
    hours = timeline_candidates(
        "abcdefghijk", "1:00:00 artist – Candy\n1:03:00 unknown\n1:06:00 unknown", 4200, catalog
    )
    assert hours[0].start == 3600 and hours[0].candidate_song_id == "a"


@pytest.mark.parametrize(
    "fault", ["zero", "nan", "inf", "seconds", "minutes", "duplicate", "reverse", "beyond"]
)
def test_public_timeline_rejects_invalid_timestamps(fault: str) -> None:
    text = "0:00 Candy\n03:00 unknown\n06:00 unknown"
    duration = 900.0
    if fault in ("zero", "nan", "inf"):
        duration = {"zero": 0.0, "nan": math.nan, "inf": math.inf}[fault]
    else:
        text = {
            "seconds": "0:60 Candy",
            "minutes": "1:60:00 Candy",
            "duplicate": "0:00 Candy\n0:00 Candy",
            "reverse": "1:00 Candy\n0:00 Candy",
            "beyond": "15:00 Candy",
        }[fault]
    with pytest.raises(ValueError):
        timeline_candidates("abcdefghijk", text, duration, [song("a", "Candy")])
