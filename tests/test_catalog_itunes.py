import httpx
import pytest

from setlister.catalog.itunes import (
    API_INTERVAL_SECONDS,
    USER_AGENT,
    ItunesClient,
    ItunesError,
    default_client,
    is_other_version,
    song_key,
    usable,
)
from setlister.catalog.models import ItunesTrack

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("name", "collection", "wanted", "expected"),
    [
        pytest.param("Hype Boy", "NewJeans", "Hype Boy", False, id="plain"),
        pytest.param("Hype Boy (Inst.)", "NewJeans", "Hype Boy", True, id="inst"),
        pytest.param("Hype Boy - Instrumental", "NewJeans", "Hype Boy", True, id="instrumental"),
        pytest.param("Hype Boy (Karaoke Version)", "", "Hype Boy", True, id="karaoke"),
        pytest.param("Hype Boy (MR)", "", "Hype Boy", True, id="mr-as-a-word"),
        pytest.param("Mr. Taxi", "", "Mr. Taxi", False, id="mr-in-the-wanted-title"),
        pytest.param("Smr Song", "", "Smr Song", False, id="mr-inside-a-word-is-not-a-flag"),
        pytest.param("Hype Boy (Remix)", "", "Hype Boy", True, id="remix"),
        pytest.param("Hype Boy (Sped Up)", "", "Hype Boy", True, id="sped-up"),
        pytest.param("Hype Boy", "Hype Boy (Slowed + Reverb) - Single", "Hype Boy", True, id="album-name"),
        pytest.param("Hype Boy (Live)", "", "Hype Boy", True, id="live"),
        pytest.param("Alive", "", "Hype Boy", False, id="live-inside-a-word-is-not-a-flag"),
        pytest.param("Hype Boy (Acoustic Ver.)", "", "Hype Boy", True, id="acoustic-ver"),
        pytest.param("Hype Boy (Acoustic Version)", "", "Hype Boy", True, id="acoustic-version"),
        pytest.param("Hype Boy (Commentary)", "", "Hype Boy", True, id="commentary"),
        pytest.param("Hype Boy 語る", "", "Hype Boy", True, id="cjk-commentary-needs-no-word-boundary"),
        pytest.param("벚꽃엔딩 (G 남자키)", "", "벚꽃엔딩", True, id="male-key-backing-track"),
        pytest.param("벚꽃엔딩 (여자키)", "", "벚꽃엔딩", True, id="female-key-backing-track"),
        pytest.param(
            "벚꽃엔딩", "원곡가수의 키별 엘프반주곡 제06집", "벚꽃엔딩", True, id="accompaniment-album"
        ),
        pytest.param("벚꽃엔딩 (남자키)", "", "벚꽃엔딩 (남자키)", False, id="wanted-has-the-key-mark"),
        pytest.param("Karaoke", "Jang Beom June 3rd", "Karaoke", False, id="a-song-named-karaoke"),
        pytest.param("Hype Boy (Remix)", "", "Hype Boy (Remix)", False, id="wanted-has-the-mark-too"),
        pytest.param("Love (Live)", "", "love live", False, id="wanted-title-mentions-live"),
        pytest.param(
            "Hype (Acoustic Version)", "", "Hype (Acoustic Ver.)", False, id="same-mark-spelled-longer"
        ),
    ],
)
def test_is_other_version_flags_versions_the_wanted_title_lacks(name, collection, wanted, expected):
    assert is_other_version(name, collection, wanted) is expected


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        pytest.param(("IU", "Good Day"), ("iu", "good day (feat. X)"), True, id="case-and-feat-in-brackets"),
        pytest.param(("BLACKPINK", "Kill This Love"), ("blackpink", "Kill  This  Love!"), True, id="spaces"),
        pytest.param(("IU", "Good Day"), ("IU", "Good Day feat. Someone"), True, id="feat-without-brackets"),
        pytest.param(
            ("YENA (최예나)", "캐치 캐치"), ("yena", "캐치캐치"), True, id="hangul-and-artist-brackets"
        ),
        pytest.param(("Vaundy", "踊り子 (무희)"), ("vaundy", "踊り子"), True, id="kanji-and-kana-kept"),
        pytest.param(("IU", "Good Day"), ("IU", "Palette"), False, id="other-title"),
        pytest.param(("IU", "Good Day"), ("BTS", "Good Day"), False, id="other-artist"),
        pytest.param(("A B", "C"), ("A", "B C"), False, id="artist-title-boundary-is-kept"),
    ],
)
def test_song_key_ignores_case_brackets_and_features(left, right, same):
    assert (song_key(*left) == song_key(*right)) is same


def _track(**fields) -> ItunesTrack:
    base = {
        "trackId": 1,
        "trackName": "Hype Boy",
        "artistName": "NewJeans",
        "artistId": 9,
        "collectionName": "NewJeans 1st EP",
        "trackTimeMillis": 179_000,
        "previewUrl": "https://audio.example/p.m4a",
    }
    return ItunesTrack.model_validate(base | fields)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        pytest.param({}, True, id="usable"),
        pytest.param({"previewUrl": None}, False, id="no-preview"),
        pytest.param({"trackTimeMillis": 59_999}, False, id="too-short"),
        pytest.param({"trackTimeMillis": 60_000}, True, id="exactly-a-minute"),
        pytest.param({"trackName": "Hype Boy (Inst.)"}, False, id="other-version"),
    ],
)
def test_usable_needs_a_preview_a_minute_and_the_original(fields, expected):
    assert usable(_track(**fields), "Hype Boy") is expected


CHART_URL = "https://rss.marketingtools.apple.com/api/v2/kr/music/most-played/100/songs.json"


def _client(responder, sleeps=None):
    """An ItunesClient over a fake transport; `requests` collects what it asked for."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return responder(request)

    http = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": USER_AGENT})
    return ItunesClient(http, sleep=(sleeps if sleeps is not None else []).append), requests


def _row(track_id: int, **fields) -> dict:
    return {
        "wrapperType": "track",
        "trackId": track_id,
        "trackName": f"Song {track_id}",
        "artistName": "Artist",
        "artistId": 7,
        "trackTimeMillis": 180_000,
        "previewUrl": f"https://audio.example/{track_id}.m4a",
        "unusedField": "ignored",
    } | fields


def test_chart_track_ids_reads_the_kr_feed_in_order():
    feed = {
        "feed": {
            "updated": "2026-11-16T05:00:00.000Z",
            "results": [{"id": str(100 + n), "artistId": "1"} for n in range(100)],
        }
    }
    client, requests = _client(lambda request: httpx.Response(200, json=feed))

    updated, ids = client.chart_track_ids()

    assert updated == "2026-11-16T05:00:00.000Z"
    assert ids == list(range(100, 200))
    assert [str(request.url) for request in requests] == [CHART_URL]
    assert requests[0].headers["User-Agent"] == "setlister/0.1 (+https://github.com/daven-park/TrackSync)"


def test_lookup_tracks_batches_ids_and_waits_between_requests():
    def responder(request: httpx.Request) -> httpx.Response:
        ids = [int(n) for n in request.url.params["id"].split(",")]
        artist_row = {"wrapperType": "artist", "artistName": "Artist"}  # not a track: dropped
        return httpx.Response(200, json={"resultCount": len(ids), "results": [artist_row, *map(_row, ids)]})

    sleeps: list[float] = []
    client, requests = _client(responder, sleeps)

    tracks = client.lookup_tracks(list(range(450)))

    assert [track.trackId for track in tracks] == list(range(450))  # response order is kept
    assert [len(request.url.params["id"].split(",")) for request in requests] == [200, 200, 50]
    assert {request.url.params["country"] for request in requests} == {"KR"}
    assert {request.url.host for request in requests} == {"itunes.apple.com"}
    assert sleeps == [API_INTERVAL_SECONDS] * 2  # no wait before the first request
    assert API_INTERVAL_SECONDS == 3.0
    assert {request.headers["User-Agent"] for request in requests} == {USER_AGENT}


def test_lookup_tracks_uses_the_given_country():
    client, requests = _client(lambda request: httpx.Response(200, json={"results": [_row(1)]}))

    client.lookup_tracks([1], country="US")

    assert requests[0].url.params["country"] == "US"


def test_artist_tracks_asks_for_songs_of_one_artist_in_the_kr_store():
    def responder(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"results": [{"wrapperType": "artist"}, _row(1), _row(2)]})

    client, requests = _client(responder)

    tracks = client.artist_tracks(7)

    assert [track.trackId for track in tracks] == [1, 2]
    assert dict(requests[0].url.params) == {"id": "7", "entity": "song", "limit": "25", "country": "KR"}


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(httpx.Response(503, text="busy"), id="http-error"),
        pytest.param(httpx.Response(200, text="<html>not json</html>"), id="not-json"),
        pytest.param(httpx.Response(200, json={"unexpected": 1}), id="unexpected-shape"),
        pytest.param(
            httpx.Response(200, json={"results": [{"wrapperType": "track", "trackId": "x"}]}), id="bad-row"
        ),
    ],
)
def test_a_failed_or_malformed_response_raises_itunes_error(response):
    client, _ = _client(lambda request: response)

    with pytest.raises(ItunesError):
        client.lookup_tracks([1])


def test_a_chart_without_a_feed_raises_itunes_error():
    client, _ = _client(lambda request: httpx.Response(200, json={"errors": []}))

    with pytest.raises(ItunesError, match="unexpected answer"):
        client.chart_track_ids()


def test_a_transport_failure_raises_itunes_error():
    def responder(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no network", request=request)

    client, _ = _client(responder)

    with pytest.raises(ItunesError, match="no network"):
        client.artist_tracks(1)


def test_default_client_sends_the_contract_user_agent_and_follows_redirects():
    client = default_client()

    assert client._http.headers["User-Agent"] == USER_AGENT
    assert client._http.follow_redirects is True
    assert client._http.timeout == httpx.Timeout(30)


def _search_answer(*rows):
    return httpx.Response(200, json={"results": list(rows)})


def test_find_track_picks_the_first_usable_match_from_the_us_store():
    rows = [
        _row(1, trackName="Hype Boy (Inst.)"),
        _row(2, trackName="Hype Boy", trackTimeMillis=30_000),
        _row(3, trackName="Cookie"),  # shares no word with the wanted title
        _row(4, trackName="Hype Boy", previewUrl=None),
        _row(5, trackName="Hype Boy"),
        _row(6, trackName="Hype Boy"),
    ]
    client, requests = _client(lambda request: _search_answer(*rows))

    track = client.find_track("NewJeans", "Hype Boy")

    assert track is not None
    assert track.trackId == 5
    assert len(requests) == 1
    assert requests[0].url.host == "itunes.apple.com"
    assert requests[0].url.path == "/search"
    assert dict(requests[0].url.params) == {
        "term": "NewJeans Hype Boy",
        "media": "music",
        "entity": "song",
        "limit": "10",
        "country": "US",
    }


def test_find_track_retries_without_brackets_and_returns_none():
    terms: list[str] = []

    def responder(request: httpx.Request) -> httpx.Response:
        terms.append(request.url.params["term"])
        found = "(" not in request.url.params["term"] and "Feat" not in request.url.params["term"]
        return _search_answer(_row(8, trackName="Rainy Day")) if found else _search_answer()

    sleeps: list[float] = []
    client, _ = _client(responder, sleeps)

    track = client.find_track("YENA (최예나)", "Rainy Day (Feat. Someone) / -1key")
    nothing = client.find_track("YENA (최예나)", "Nothing Like It (Remix)")

    assert track is not None and track.trackId == 8
    assert terms[:2] == [
        "YENA (최예나) Rainy Day",
        "YENA Rainy Day",
    ]  # " / ..." and Feat. go first, then brackets
    assert nothing is None
    assert terms[2:] == ["YENA (최예나) Nothing Like It (Remix)", "YENA Nothing Like It"]
    assert len(sleeps) == 3  # one wait before each request except the very first


def test_search_tracks_returns_song_choices():
    sleeps: list[float] = []
    client, requests = _client(
        lambda request: _search_answer(_row(1), _row(2, previewUrl=None, collectionName="다른 앨범")), sleeps
    )
    rows = client.search_tracks("윤하 혜성", country="JP")
    assert [row.trackId for row in rows] == [1, 2]
    assert rows[1].previewUrl is None and rows[1].collectionName == "다른 앨범"
    assert dict(requests[0].url.params) == {
        "term": "윤하 혜성",
        "media": "music",
        "entity": "song",
        "limit": "20",
        "country": "JP",
    }
    client.search_tracks("Artist Song")
    assert requests[1].url.params["country"] == "US"
    assert sleeps == [API_INTERVAL_SECONDS]
    empty, _ = _client(lambda request: _search_answer())
    assert empty.search_tracks("not found") == []


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, content=b"bad json")])
def test_search_tracks_preserves_upstream_errors(response: httpx.Response):
    client, _ = _client(lambda request: response)
    with pytest.raises(ItunesError):
        client.search_tracks("song")
