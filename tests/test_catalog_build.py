import pytest

from setlister.catalog.build import Found, assemble_catalog, stream_songs
from setlister.catalog.models import CatalogEntry, CatalogOrigin, ItunesTrack, Song

pytestmark = pytest.mark.unit

# The 017 manifest's shape: per video a song pattern and the chapters whose original length was (not) found.
MANIFEST = {
    "videos": [
        {
            "id": "A",
            "rules": {"song_pattern": r"^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \|.*)?$"},
            "durations": {
                "도경수(D.O.) - Popcorn": 181.0,
                "도경수(D.O.) - Popcorn / -1key": 181.0,  # the same song a key lower
                "YENA (최예나) - 캐치 캐치 | A/S": 200.0,
                "마무리": 1.0,  # talk: does not match the song pattern
            },
            "durationsNotFound": ["NAO(나오) - Bad blood"],
        },
        {
            "id": "C",
            "rules": {"song_pattern": "(?!)"},  # a video without song chapters
            "durations": {"새벽 저챗": 1.0},
        },
        {
            "id": "D",
            "rules": {"song_pattern": r"^(?:PJX 3인 싱크룸|앵콜) \| \S+ (?P<title>.+?) - (?P<artist>.+)$"},
            "durations": {
                "PJX 3인 싱크룸 | 💛🩷 Make Up (Feat. Crush) - 샘김": 207.5,
                "앵콜 | 👽👽👽 Rain Drop - 아이유": 227.4,
                "PJX 3인 싱크룸 | 💙 Popcorn - 도경수(D.O.)": 181.0,  # sung in another video too
            },
            "durationsNotFound": ["앵콜 | 💛 Missing Song - 누군가"],
        },
    ]
}


def test_stream_songs_parses_song_chapters_in_order_once():
    assert stream_songs(MANIFEST) == [
        ("도경수(D.O.)", "Popcorn"),
        ("YENA (최예나)", "캐치 캐치"),
        ("NAO(나오)", "Bad blood"),
        ("샘김", "Make Up (Feat. Crush)"),
        ("아이유", "Rain Drop"),
        ("누군가", "Missing Song"),
    ]


STREAM, SEED, CHART, ARTIST = (
    CatalogOrigin.STREAM,
    CatalogOrigin.SEED,
    CatalogOrigin.CHART,
    CatalogOrigin.ARTIST,
)


def _found(track_id, origin, *, artist_id=1, artist="Artist", title=None, seed=None, millis=180_000):
    track = ItunesTrack(
        trackId=track_id,
        trackName=title or f"Song {track_id}",
        artistName=artist,
        artistId=artist_id,
        trackTimeMillis=millis,
        previewUrl="https://audio.example/p.m4a",
    )
    return Found(track, origin, seed)


def test_assemble_catalog_dedupes_keeps_seed_ids_and_caps():
    found = [
        _found(1, STREAM, artist_id=10, artist="IU", title="Good Day"),
        _found(2, STREAM, artist_id=20, artist="BTS", title="Dynamite", millis=199_950),
        # The seed lists Good Day too: still one song, now with the seed's id and spelling.
        _found(
            1,
            SEED,
            artist_id=10,
            artist="IU",
            title="Good Day",
            seed=Song(song_id="s003", title="좋은날", artist="아이유"),
        ),
        _found(
            3,
            SEED,
            artist_id=30,
            artist="NewJeans",
            title="Attention",
            seed=Song(song_id="s004", title="Attention", artist="NewJeans"),
        ),
        _found(4, CHART, artist_id=40, artist="aespa", title="Supernova"),
        _found(
            99, CHART, artist_id=20, artist="bts", title="Dynamite (feat. Someone)"
        ),  # the same song by key: skipped
        *(_found(100 + n, ARTIST, artist_id=50, artist="Crush") for n in range(5)),  # only 3 per artist
        _found(200, ARTIST, artist_id=40, artist="aespa", title="Next Level"),
        _found(100, ARTIST, artist_id=60, artist="Late"),  # trackId 100 is in already
    ]

    catalog = assemble_catalog(found, target_size=400, per_artist=3)

    assert catalog == [
        CatalogEntry(
            song_id="s003",
            title="좋은날",
            artist="아이유",
            itunes_track_id=1,
            duration_seconds=180.0,
            origin=STREAM,
        ),
        CatalogEntry(
            song_id="it2",
            title="Dynamite",
            artist="BTS",
            itunes_track_id=2,
            duration_seconds=199.95,
            origin=STREAM,
        ),
        CatalogEntry(
            song_id="s004",
            title="Attention",
            artist="NewJeans",
            itunes_track_id=3,
            duration_seconds=180.0,
            origin=SEED,
        ),
        CatalogEntry(
            song_id="it4",
            title="Supernova",
            artist="aespa",
            itunes_track_id=4,
            duration_seconds=180.0,
            origin=CHART,
        ),
        *(
            CatalogEntry(
                song_id=f"it{100 + n}",
                title=f"Song {100 + n}",
                artist="Crush",
                itunes_track_id=100 + n,
                duration_seconds=180.0,
                origin=ARTIST,
            )
            for n in range(3)
        ),
        CatalogEntry(
            song_id="it200",
            title="Next Level",
            artist="aespa",
            itunes_track_id=200,
            duration_seconds=180.0,
            origin=ARTIST,
        ),
    ]


def test_assemble_catalog_stops_at_the_target_size():
    found = [_found(n, CHART, artist_id=n) for n in range(10)]

    catalog = assemble_catalog(found, target_size=4)

    assert [entry.itunes_track_id for entry in catalog] == [0, 1, 2, 3]
