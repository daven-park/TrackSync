from __future__ import annotations

from collections.abc import Sequence

import pytest

from setlister.catalog.itunes import ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong, attempts, resolve
from setlister.catalog.setlist import SetlistEntry, parse_setlist

pytestmark = pytest.mark.unit


class FakeTrackSource:
    def __init__(
        self,
        searches: dict[str, list[ItunesTrack] | ItunesError],
        korean: list[ItunesTrack] | ItunesError | None = None,
    ) -> None:
        self.searches = searches
        self.korean = [] if korean is None else korean
        self.search_calls: list[tuple[str, str]] = []
        self.lookup_calls: list[tuple[list[int], str]] = []

    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
        self.search_calls.append((term, country))
        answer = self.searches.get(term, [])
        if isinstance(answer, ItunesError):
            raise answer
        return answer

    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
        self.lookup_calls.append((list(ids), country))
        if isinstance(self.korean, ItunesError):
            raise self.korean
        return self.korean


def _track(
    title: str = "Drama",
    artist: str = "IU",
    preview: str | None = "https://audio.example.test/p.m4a",
    *,
    track_id: int = 12,
    duration: int = 185500,
    collection: str = "",
) -> ItunesTrack:
    return ItunesTrack(
        trackId=track_id,
        trackName=title,
        artistName=artist,
        artistId=7,
        trackTimeMillis=duration,
        collectionName=collection,
        previewUrl=preview,
    )


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        (SetlistEntry(0, "Drama", "IU", "Drama(IU)"), [(["Drama"], ["IU"]), (["Drama"], [])]),
        (SetlistEntry(0, "A", None, "A - B  C"), [(["B"], ["A"]), (["A"], ["B"]), (["B"], [])]),
        (SetlistEntry(0, "A", None, "A - B"), [(["B"], ["A"]), (["A"], ["B"]), (["A"], [])]),
        (SetlistEntry(0, "제목만", None, "제목만"), [(["제목만"], [])]),
        (SetlistEntry(0, "A", None, "A - B / C"), [(["B"], ["A"]), (["A"], ["B"]), (["A"], [])]),
        (SetlistEntry(0, "A", None, "A - B - C"), [(["B"], ["A"]), (["A"], ["B"]), (["A"], [])]),
        (SetlistEntry(0, "A(B)", "C(D)", ""), [(["A", "B"], ["C", "D"]), (["A", "B"], [])]),
        (SetlistEntry(0, "", None, ""), []),
        (SetlistEntry(0, "", "가수", "(가수)"), []),
        (SetlistEntry(0, "A", None, "A - "), [(["A"], []), (["A"], [])]),
    ],
)
def test_attempts_follow_the_contract_order(
    entry: SetlistEntry, expected: list[tuple[list[str], list[str]]]
) -> None:
    assert attempts(entry) == expected


def test_rejects_a_title_match_by_another_artist() -> None:
    (entry,) = parse_setlist("00:01 10cm - 사랑은 은하수 다방에서  채현찌")
    wrong_title = _track("10cm", "June", track_id=1)
    wrong_artist = _track("사랑은 은하수 다방에서", "다른 가수", track_id=2)
    correct = _track("사랑은 은하수 다방에서", "10CM")
    client = FakeTrackSource(
        {
            "10cm 사랑은 은하수 다방에서": [wrong_title, wrong_artist, correct],
            "사랑은 은하수 다방에서": [correct, wrong_title],
        }
    )
    result = resolve(entry, client)
    assert result is not None
    assert (result.song_id, result.artist, result.match) == ("it12", "10CM", "artist")
    assert client.search_calls == [("10cm 사랑은 은하수 다방에서", "US"), ("사랑은 은하수 다방에서", "US")]
    assert client.lookup_calls == [([1, 2, 12], "KR")]


@pytest.mark.parametrize("us_title", ["On the Street", "거리에서"])
def test_checks_the_artist_with_korean_store_names(us_title: str) -> None:
    (entry,) = parse_setlist("00:01 거리에서(이문세)")
    client = FakeTrackSource(
        {"이문세 거리에서": [_track(us_title, "Lee Moon Sae")]},
        [_track("거리에서", "이문세")],
    )
    assert resolve(entry, client) == ResolvedSong(
        "it12",
        "거리에서",
        "이문세",
        12,
        185.5,
        "https://audio.example.test/p.m4a",
        "artist",
        us_title,
        "Lee Moon Sae",
    )
    assert client.lookup_calls == [([12], "KR")]


@pytest.mark.parametrize(
    ("raw", "title"),
    [("좋아 좋아 - 김진우", "좋아 좋아"), ("가수 - 제목  부른사람", "제목")],
)
def test_falls_back_to_a_title_match(raw: str, title: str) -> None:
    (entry,) = parse_setlist(f"00:01 {raw}")
    client = FakeTrackSource({title: [_track(title, "별개이름")]})
    result = resolve(entry, client)
    assert result is not None
    assert result.title == title and result.match == "title"
    assert client.search_calls[-1] == (title, "US")


@pytest.mark.parametrize("korean", [[], ItunesError("lookup failed"), [_track("", "")]])
def test_skips_search_errors_and_missing_korean_names(korean: list[ItunesTrack] | ItunesError) -> None:
    (entry,) = parse_setlist("00:01 Drama(IU)")
    client = FakeTrackSource({"IU Drama": ItunesError("search failed"), "Drama": [_track()]}, korean)
    result = resolve(entry, client)
    assert result is not None
    assert (result.title, result.artist, result.us_title, result.us_artist) == ("Drama", "IU", "Drama", "IU")
    assert result.match == "artist"
    assert client.search_calls == [("IU Drama", "US"), ("Drama", "US")]


@pytest.mark.parametrize(
    "answer",
    [
        [],
        ItunesError("search failed"),
        [_track(title="다른 제목")],
        [_track(preview=None)],
        [_track(duration=1000)],
        [_track(collection="Live album")],
    ],
)
def test_returns_none_when_nothing_matches(answer: list[ItunesTrack] | ItunesError) -> None:
    (entry,) = parse_setlist("00:01 Drama")
    client = FakeTrackSource({"Drama": answer})
    assert resolve(entry, client) is None
    assert client.search_calls == [("Drama", "US")]
    if not answer or isinstance(answer, ItunesError):
        assert client.lookup_calls == []


def test_search_terms_are_limited_and_aliases_can_match() -> None:
    entry = SetlistEntry(0, "A(B)", "C(D)(E)", "")
    client = FakeTrackSource({"D B": [_track("B", "D")]})
    result = resolve(entry, client)
    assert result is not None and result.match == "artist"
    assert client.search_calls == [(term, "US") for term in ["C A", "C B", "D A", "D B"]]


def test_reverses_the_artist_and_title_before_falling_back() -> None:
    (entry,) = parse_setlist("00:01 Drama - IU")
    result = resolve(entry, FakeTrackSource({"IU Drama": [_track()]}))
    assert result is not None and result.match == "artist"
