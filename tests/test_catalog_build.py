import json

import pytest

from setlister.catalog.build import Found, artist_finds, assemble_catalog, load_overrides, main, stream_songs
from setlister.catalog.itunes import ItunesError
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


def _track(track_id, name, artist, artist_id, **fields):
    return ItunesTrack.model_validate(
        {
            "trackId": track_id,
            "trackName": name,
            "artistName": artist,
            "artistId": artist_id,
            "trackTimeMillis": 200_000,
            "previewUrl": f"https://audio.example/{track_id}.m4a",
        }
        | fields
    )


class FakeClient:
    """Answers like iTunes from a small fixed world and records every call it gets."""

    def __init__(self, fail_on=None):
        self.calls: list[tuple] = []
        self.fail_on = fail_on
        self.search = {
            ("IU", "Good Day"): _track(1, "Good Day", "IU", 100),
            ("BTS", "Dynamite"): _track(2, "Dynamite", "BTS", 200),
            ("Nobody", "Nothing"): None,
            ("Jay", "Wrong"): _track(41, "Wrong", "Jay", 410),  # a wrong match an override replaces
            ("KR", "Only"): None,
        }
        self.store = {
            11: _track(11, "Hype Boy", "NewJeans", 300),
            12: _track(12, "Palette", "IU", 100, collectionName="Palette (Sped Up) - Single"),
            32: _track(32, "Only Here", "KR", 320),
        }  # 13 is not in the KR store
        self.us_store = {
            31: _track(31, "Good Day", "IU", 100),
            33: _track(33, "No Preview", "IU", 100, previewUrl=None),
        }  # what search finds, the KR store lacks
        self.artists = {
            100: [self.search[("IU", "Good Day")], _track(21, "Love Poem", "IU", 100)],
            200: [self.search[("BTS", "Dynamite")], _track(22, "Butter", "BTS", 200)],
            300: [self.store[11], *(_track(n, f"Song {n}", "NewJeans", 300) for n in (23, 24, 25, 26))],
            320: [self.store[32]],
        }

    def chart_track_ids(self):
        self.calls.append(("chart",))
        return "2026-11-16T05:00:00.000Z", [13, 12, 11]

    def lookup_tracks(self, ids, country="KR"):
        if country == "US":
            self.calls.append(("lookup", tuple(ids), "US"))
            return [self.us_store[i] for i in ids if i in self.us_store]
        self.calls.append(("lookup", tuple(ids)))
        return [self.store[i] for i in reversed(ids) if i in self.store]  # not in chart order

    def find_track(self, artist, title):
        self.calls.append(("find", artist, title))
        if (artist, title) == self.fail_on:
            raise ItunesError("503")
        return self.search[(artist, title)]

    def artist_tracks(self, artist_id):
        self.calls.append(("artist", artist_id))
        return self.artists[artist_id]


NO_OVERRIDES = "chapter,itunes_track_id,note\n"
SONG_PATTERN = r"^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \|.*)?$"


def _inputs(tmp_path, *, durations=None, overrides=NO_OVERRIDES):
    manifest = {
        "videos": [
            {
                "rules": {"song_pattern": SONG_PATTERN},
                "durations": durations or {"IU - Good Day": 210.0},
                "durationsNotFound": ["Nobody - Nothing"],
            }
        ]
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    (tmp_path / "seed.csv").write_text("song_id,title,artist\ns001,Dynamite,BTS\n")
    (tmp_path / "overrides.csv").write_text(overrides)
    return [
        "--manifest", str(tmp_path / "manifest.json"),
        "--seed", str(tmp_path / "seed.csv"),
        "--overrides", str(tmp_path / "overrides.csv"),
        "--out", str(tmp_path / "catalog.csv"),
        "--cache", str(tmp_path / "build"),
    ]  # fmt: skip


@pytest.fixture
def inputs(tmp_path):
    return _inputs(tmp_path)


def test_main_writes_catalog_and_meta_then_reuses_the_cache(tmp_path, inputs):
    first = FakeClient()

    main(inputs, client=first)

    rows = (tmp_path / "catalog.csv").read_text().splitlines()
    assert rows[0] == "song_id,title,artist,itunes_track_id,duration_seconds,origin"
    assert rows[1:] == [
        "it1,Good Day,IU,1,200.0,stream",
        "s001,Dynamite,BTS,2,200.0,seed",
        "it11,Hype Boy,NewJeans,11,200.0,chart",  # the sped-up album's track is left out
        "it21,Love Poem,IU,21,200.0,artist",
        "it22,Butter,BTS,22,200.0,artist",
        "it23,Song 23,NewJeans,23,200.0,artist",
        "it24,Song 24,NewJeans,24,200.0,artist",
        "it25,Song 25,NewJeans,25,200.0,artist",  # three per artist
    ]
    meta = json.loads((tmp_path / "catalog.meta.json").read_text())
    assert meta["chartUpdated"] == "2026-11-16T05:00:00.000Z"
    assert meta["counts"] == {"stream": 1, "seed": 1, "chart": 1, "artist": 5, "channel": 0}
    assert meta["total"] == 8
    assert meta["notFound"] == [{"origin": "stream", "artist": "Nobody", "title": "Nothing"}]
    assert meta["builtAt"].endswith("+00:00")
    assert ("lookup", (13, 12, 11)) in first.calls
    assert [call for call in first.calls if call[0] == "artist"] == [
        ("artist", 100),
        ("artist", 200),
        ("artist", 300),
    ]

    second = FakeClient()
    main(inputs, client=second)

    assert second.calls == []  # everything came from data/catalog-build
    assert (tmp_path / "catalog.csv").read_text().splitlines()[1:] == rows[1:]


def test_main_does_not_cache_a_failed_lookup_and_resumes_after_it(tmp_path, inputs):
    with pytest.raises(ItunesError):
        main(inputs, client=FakeClient(fail_on=("BTS", "Dynamite")))

    assert not (tmp_path / "catalog.csv").exists()

    resumed = FakeClient()
    main(inputs, client=resumed)

    finds = [call for call in resumed.calls if call[0] == "find"]
    assert finds == [("find", "BTS", "Dynamite")]  # Good Day and Nothing were already answered
    assert (tmp_path / "catalog.csv").exists()


def test_main_stops_asking_for_artists_at_the_target_size(tmp_path, inputs, monkeypatch):
    monkeypatch.setattr("setlister.catalog.build.TARGET_SIZE", 3)
    client = FakeClient()

    main(inputs, client=client)

    assert len((tmp_path / "catalog.csv").read_text().splitlines()) == 1 + 3
    assert [
        call for call in client.calls if call[0] == "artist"
    ] == []  # stream, seed and chart already fill it


def test_load_overrides_reads_ids_and_none(tmp_path):
    path = tmp_path / "overrides.csv"
    path.write_text(
        "chapter,itunes_track_id,note\n"
        "IU - Good Day,31,right song\n"
        '"윤종신, 성시경 - 내일 할 일",32,comma in the key\n'
        "Nobody - Nothing,none,not on iTunes\n"
    )

    assert load_overrides(path) == {
        "IU - Good Day": 31,
        "윤종신, 성시경 - 내일 할 일": 32,
        "Nobody - Nothing": None,
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        pytest.param("chapter,id,note\n", "row 1", id="wrong-columns"),
        pytest.param("chapter,itunes_track_id,note\nA - B,x,\n", "row 2", id="not-an-id"),
        pytest.param("chapter,itunes_track_id,note\nA - B,none\n", "row 2", id="short-row"),
        pytest.param("chapter,itunes_track_id,note\nA - B,1,\nA - B,none,\n", "row 3", id="duplicate"),
    ],
)
def test_load_overrides_rejects_bad_files_with_the_row_number(tmp_path, text, message):
    path = tmp_path / "overrides.csv"
    path.write_text(text)

    with pytest.raises(ValueError, match=message):
        load_overrides(path)


def test_main_applies_overrides_instead_of_searching_and_caches_them(tmp_path):
    args = _inputs(
        tmp_path,
        durations={"IU - Good Day": 210.0, "Jay - Wrong": 180.0, "KR - Only": 200.0},
        overrides=(
            "chapter,itunes_track_id,note\n"
            "IU - Good Day,31,the search found another recording\n"
            "Jay - Wrong,none,not on iTunes\n"
            "KR - Only,32,only the KR store has it\n"
        ),
    )
    first = FakeClient()

    main(args, client=first)

    assert (tmp_path / "catalog.csv").read_text().splitlines()[1:] == [
        "it31,Good Day,IU,31,200.0,stream",
        "it32,Only Here,KR,32,200.0,stream",
        "s001,Dynamite,BTS,2,200.0,seed",
        "it11,Hype Boy,NewJeans,11,200.0,chart",
        "it21,Love Poem,IU,21,200.0,artist",
        "it22,Butter,BTS,22,200.0,artist",
        "it23,Song 23,NewJeans,23,200.0,artist",
        "it24,Song 24,NewJeans,24,200.0,artist",
        "it25,Song 25,NewJeans,25,200.0,artist",
    ]
    meta = json.loads((tmp_path / "catalog.meta.json").read_text())
    assert meta["notFound"] == [
        {"origin": "stream", "artist": "Jay", "title": "Wrong"},  # `none` is a decision, still not found
        {"origin": "stream", "artist": "Nobody", "title": "Nothing"},
    ]
    assert [call for call in first.calls if call[0] == "find"] == [
        ("find", "Nobody", "Nothing"),  # the overridden songs are never searched
        ("find", "BTS", "Dynamite"),
    ]
    # Ids are asked of the US store first, and only what it lacks of the KR store.
    assert [call for call in first.calls if call[0] == "lookup"][:2] == [
        ("lookup", (31, 32), "US"),
        ("lookup", (32,)),
    ]

    second = FakeClient()
    main(args, client=second)

    assert second.calls == []  # overrides.json and the other caches answer everything


@pytest.mark.parametrize(
    ("override", "message"),
    [
        pytest.param("Ghost - Song,31,a typo in the key", "Ghost - Song", id="chapter-not-in-the-stream"),
        pytest.param("IU - Good Day,999,in no store", "999", id="id-in-neither-store"),
        pytest.param("IU - Good Day,33,no preview", "33", id="track-without-a-preview"),
    ],
)
def test_main_stops_on_an_override_it_cannot_use(tmp_path, override, message):
    args = _inputs(tmp_path, overrides=f"chapter,itunes_track_id,note\n{override}\n")

    with pytest.raises(ValueError, match=message):
        main(args, client=FakeClient())

    assert not (tmp_path / "catalog.csv").exists()


def test_artist_finds_keep_only_the_expanded_artists_own_tracks():
    own = _track(1, "Own Song", "HoneyWorks", 7)
    cover = _track(2, "Kawaikutegomen (feat. HoneyWorks & capi) [Cover]", "影翁", 8)
    other_version = _track(3, "Own Song (Instrumental)", "HoneyWorks", 7)
    second = _track(4, "Second Song", "HoneyWorks", 7)

    finds = artist_finds([own, cover, other_version, second], 7)

    assert finds == [Found(own, CatalogOrigin.ARTIST, None), Found(second, CatalogOrigin.ARTIST, None)]
