from __future__ import annotations

import pytest

from setlister.catalog.itunes import ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong, candidates, resolve
from setlister.catalog.setlist import SetlistEntry, parse_setlist

pytestmark = pytest.mark.unit


class FakeFindTrack:
    def __init__(self, answers: list[ItunesTrack | ItunesError | None]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, str]] = []

    def find_track(self, artist: str, title: str) -> ItunesTrack | None:
        self.calls.append((artist, title))
        answer = self.answers.pop(0) if self.answers else None
        if isinstance(answer, ItunesError):
            raise answer
        return answer


def _track(
    title: str = "Drama", artist: str = "IU", preview: str | None = "https://audio.example.test/p.m4a"
) -> ItunesTrack:
    return ItunesTrack(
        trackId=12, trackName=title, artistName=artist, artistId=7, trackTimeMillis=185500, previewUrl=preview
    )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Drama(IU) - 공주님", [("IU", "Drama"), ("", "Drama")]),
        (
            "사자보이즈 - soda pop  채현찌",
            [("사자보이즈", "soda pop"), ("soda pop", "사자보이즈"), ("", "사자보이즈"), ("", "soda pop")],
        ),
        (
            "밤의 여왕 아리아 - 탬기세",
            [
                ("밤의 여왕 아리아", "탬기세"),
                ("탬기세", "밤의 여왕 아리아"),
                ("", "밤의 여왕 아리아"),
                ("", "탬기세"),
            ],
        ),
        ("제목만", [("", "제목만")]),
        ("같음 - 같음", [("같음", "같음"), ("", "같음")]),
    ],
)
def test_candidates_follow_contract_order(raw: str, expected: list[tuple[str, str]]) -> None:
    (entry,) = parse_setlist(f"00:01 {raw}")
    assert candidates(entry) == expected


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        (SetlistEntry(0, "", None, ""), []),
        (SetlistEntry(0, "", "가수", "(가수)"), []),
        (SetlistEntry(0, "왼쪽", None, "왼쪽 - "), [("", "왼쪽")]),
        (SetlistEntry(0, "오른쪽", None, " - 오른쪽"), [("", "오른쪽")]),
    ],
)
def test_candidates_skip_empty_titles(entry: SetlistEntry, expected: list[tuple[str, str]]) -> None:
    assert candidates(entry) == expected


def test_accepts_a_title_and_artist_match() -> None:
    (entry,) = parse_setlist("17:49 Drama(IU) - 공주님")
    client = FakeFindTrack([_track("Drama (feat. 가수)", "IU 아이유")])
    assert resolve(entry, client) == ResolvedSong(
        "it12", "Drama (feat. 가수)", "IU 아이유", 12, 185.5, "https://audio.example.test/p.m4a", "artist"
    )
    assert client.calls == [("IU", "Drama")]


def test_can_reverse_an_artist_title_line() -> None:
    (entry,) = parse_setlist("00:01 사자보이즈 - soda pop  채현찌")
    client = FakeFindTrack([None, _track("사자보이즈", "soda pop")])
    result = resolve(entry, client)
    assert result is not None
    assert result.match == "artist"
    assert client.calls == [("사자보이즈", "soda pop"), ("soda pop", "사자보이즈")]


@pytest.mark.parametrize(
    "first",
    [
        None,
        ItunesError("fixture failure"),
        _track(artist="다른 가수"),
        _track(title="다른 제목"),
        _track(preview=None),
    ],
)
def test_tries_the_next_candidate_after_a_miss_or_error(first: ItunesTrack | ItunesError | None) -> None:
    (entry,) = parse_setlist("00:01 Drama(IU) - 공주님")
    client = FakeFindTrack([first, _track(artist="다른 가수")])
    result = resolve(entry, client)
    assert result is not None
    assert result.artist == "다른 가수"
    assert result.match == "title"
    assert client.calls == [("IU", "Drama"), ("", "Drama")]


def test_accepts_only_the_normalized_candidate_title() -> None:
    (entry,) = parse_setlist("00:01 To. X")
    client = FakeFindTrack([_track("To X [Live]")])
    result = resolve(entry, client)
    assert result is not None
    assert result.match == "title"
    assert client.calls == [("", "To. X")]


@pytest.mark.parametrize(
    "answer", [None, ItunesError("fixture failure"), _track(title="다른 제목"), _track(preview=None)]
)
def test_returns_none_when_no_candidate_is_accepted(answer: ItunesTrack | ItunesError | None) -> None:
    (entry,) = parse_setlist("00:01 제목만")
    client = FakeFindTrack([answer])
    assert resolve(entry, client) is None
    assert client.calls == [("", "제목만")]
