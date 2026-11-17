import json

import pytest

from setlister.catalog.answers import AnswerRow, VideoChapters, answer_key, main
from setlister.catalog.models import CatalogEntry, CatalogOrigin, ItunesTrack
from setlister.catalog.seed_catalog import write_catalog

pytestmark = pytest.mark.unit

SONG_PATTERN = r"^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \|.*)?$"
MASHUP = "박재범, Zion. T (Feat. 에리스) - All I Wanna Do × Click Me(Remix ver.)"


def _track(track_id: int, name: str, artist: str) -> ItunesTrack:
    return ItunesTrack(trackId=track_id, trackName=name, artistName=artist, artistId=track_id)


def _entry(song_id: str, track_id: int) -> CatalogEntry:
    return CatalogEntry(
        song_id=song_id,
        title="t",
        artist="a",
        itunes_track_id=track_id,
        duration_seconds=200.0,
        origin=CatalogOrigin.STREAM,
    )


CATALOG = [_entry("s003", 1), _entry("it2", 2), _entry("it3", 3)]
RESOLVED = {
    ("IU", "Good Day"): _track(1, "Good Day", "IU"),  # a seed song: the catalog row has the seed's id
    ("BTS", "Dynamite"): _track(2, "Dynamite", "BTS"),
    ("Nobody", "Nothing"): None,
    ("페노메코", "걘 아니야 Pt.2"): _track(3, "Actually, Pt. 2", "PENOMECO"),
    ("박재범, Zion. T (Feat. 에리스)", "All I Wanna Do × Click Me(Remix ver.)"): _track(
        9, "All I Wanna Do", "Jay Park"
    ),
}
VIDEOS = [
    VideoChapters(
        "vidA",
        SONG_PATTERN,
        [
            (0, 100, "방송 시작"),  # talk: not a song chapter
            (100, 200, "IU - Good Day"),
            (200, 260, "IU - Good Day / -1key"),  # the same song a key lower
            (260, 300, "BTS - Dynamite | A/S"),
            (300, 400, "마무리"),
            (400, 500, "Nobody - Nothing"),
            (500, 600, f"{MASHUP}"),
        ],
    ),
    VideoChapters(
        "vidD",
        SONG_PATTERN,
        [
            (10.5, 20, "페노메코 - 걘?아니야 Pt.2"),  # a typo of the next chapter's title
            (20, 30, "페노메코 - 걘 아니야 Pt.2"),
            (30, 40, "아기 상어"),  # no artist: not a song chapter
        ],
    ),
]


def test_answer_key_maps_song_chapters_to_catalog_ids():
    assert answer_key(VIDEOS, RESOLVED, CATALOG) == [
        AnswerRow(video_id="vidA", start=100, end=200, chapter="IU - Good Day", song_id="s003"),
        AnswerRow(video_id="vidA", start=200, end=260, chapter="IU - Good Day / -1key", song_id="s003"),
        AnswerRow(video_id="vidA", start=260, end=300, chapter="BTS - Dynamite | A/S", song_id="it2"),
        AnswerRow(video_id="vidA", start=400, end=500, chapter="Nobody - Nothing", song_id="none"),
        AnswerRow(video_id="vidA", start=500, end=600, chapter=MASHUP, song_id="skip"),
        AnswerRow(video_id="vidD", start=10.5, end=20, chapter="페노메코 - 걘?아니야 Pt.2", song_id="it3"),
        AnswerRow(video_id="vidD", start=20, end=30, chapter="페노메코 - 걘 아니야 Pt.2", song_id="it3"),
    ]


@pytest.mark.parametrize(
    ("resolved", "catalog", "message"),
    [
        pytest.param(
            RESOLVED,
            CATALOG[:1],
            "BTS - Dynamite.*track 2 is not in the catalog",
            id="resolved-song-not-in-the-catalog",
        ),
        pytest.param(
            {("IU", "Good Day"): RESOLVED[("IU", "Good Day")]},
            CATALOG,
            "BTS - Dynamite.*not among the resolved",
            id="unresolved",
        ),
    ],
)
def test_answer_key_refuses_a_chapter_it_cannot_map(resolved, catalog, message):
    with pytest.raises(ValueError, match=message):
        answer_key(VIDEOS[:1], resolved, catalog)


class FakeClient:
    def __init__(self):
        self.calls = []

    def find_track(self, artist, title):
        self.calls.append(("find", artist, title))
        return None

    def lookup_tracks(self, ids, country="KR"):
        self.calls.append(("lookup", tuple(ids), country))
        return [
            ItunesTrack(trackId=31, trackName="Good Day", artistName="IU", artistId=1, previewUrl="https://p")
        ]


class NoNetwork:
    def find_track(self, artist, title):
        raise AssertionError("the cache should answer")

    lookup_tracks = find_track


def test_main_writes_the_answer_csv_from_cached_answers(tmp_path):
    manifest = {
        "videos": [
            {
                "videoId": "vidA",
                "rules": {"song_pattern": SONG_PATTERN},
                "durations": {"IU - Good Day": 200.0},
                "durationsNotFound": ["Nobody - Nothing"],
            }
        ]
    }
    chapters = [
        {"start_time": 0, "end_time": 100, "title": "방송 시작"},
        {"start_time": 100, "end_time": 200, "title": "IU - Good Day"},
        {"start_time": 200, "end_time": 300, "title": "Nobody - Nothing"},
    ]
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "vidA.info.json").write_text(json.dumps({"id": "vidA", "chapters": chapters}))
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    (tmp_path / "overrides.csv").write_text("chapter,itunes_track_id,note\nIU - Good Day,31,pinned\n")
    write_catalog(tmp_path / "catalog.csv", [_entry("it31", 31)])
    args = [
        "--manifest", str(tmp_path / "manifest.json"),
        "--audio", str(tmp_path / "audio"),
        "--cache", str(tmp_path / "build"),
        "--overrides", str(tmp_path / "overrides.csv"),
        "--catalog", str(tmp_path / "catalog.csv"),
        "--out", str(tmp_path / "answers.csv"),
    ]  # fmt: skip
    expected = [
        "video_id,start,end,chapter,song_id",
        "vidA,100.000,200.000,IU - Good Day,it31",
        "vidA,200.000,300.000,Nobody - Nothing,none",
    ]

    main(args, client=FakeClient())

    assert (tmp_path / "answers.csv").read_text().splitlines() == expected

    (tmp_path / "answers.csv").unlink()
    main(args, client=NoNetwork())  # the first run left every answer in the cache

    assert (tmp_path / "answers.csv").read_text().splitlines() == expected
