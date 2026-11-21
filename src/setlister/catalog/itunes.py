"""
iTunes Search API access and the rules for picking the original recording (specs/019).

httpx and the standard library only: the catalog package must stay free of numpy, librosa and the API layer.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping, Sequence

import httpx
from pydantic import BaseModel, JsonValue, ValidationError

from .models import ItunesTrack

USER_AGENT = "setlister/0.1 (+https://github.com/daven-park/TrackSync)"
API_INTERVAL_SECONDS = 3.0
LOOKUP_BATCH = 200
CHART_URL = "https://rss.marketingtools.apple.com/api/v2/kr/music/most-played/100/songs.json"
LOOKUP_URL = "https://itunes.apple.com/lookup"
SEARCH_URL = "https://itunes.apple.com/search"
MIN_TRACK_SECONDS = 60.0
# Marks of another recording than the studio original; ignored when the wanted title carries the same mark.
OTHER_VERSIONS = (
    "inst",
    "instrumental",
    "karaoke",
    "mr",
    "remix",
    "sped up",
    "slowed",
    "live",
    "acoustic ver",
    "commentary",
    "語る",
    "남자키",
    "여자키",
    "반주",
)


def _mark_pattern(mark: str) -> str:
    """ASCII marks match whole words (`live` is not in `Alive`); `acoustic ver` also covers `version`."""
    if not mark.isascii():
        return re.escape(mark)
    tail = r"\w*" if mark == "acoustic ver" else ""
    return rf"(?<!\w){re.escape(mark)}{tail}(?!\w)"


_MARK_PATTERNS = {mark: re.compile(_mark_pattern(mark)) for mark in OTHER_VERSIONS}


def _marks(text: str) -> set[str]:
    folded = text.casefold()
    return {mark for mark, pattern in _MARK_PATTERNS.items() if pattern.search(folded)}


def is_other_version(name: str, collection: str, wanted: str) -> bool:
    """True when the track or album name has a mark of another version that the wanted title does not."""
    return bool((_marks(name) | _marks(collection)) - _marks(wanted))


_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_NOT_SONG_CHARACTERS = re.compile(r"[^0-9a-z가-힣぀-ヿ一-鿿]")


def _normalized(text: str) -> str:
    text = _BRACKETS.sub("", text.casefold()).split("feat.", maxsplit=1)[0]
    return _NOT_SONG_CHARACTERS.sub("", text)


def song_key(artist: str, title: str) -> str:
    """One key for a song's spellings: case, brackets, `feat.` tails, spaces and punctuation vanish."""
    return f"{_normalized(artist)}|{_normalized(title)}"


def usable(track: ItunesTrack, wanted: str) -> bool:
    """A track we can index: it has a preview, lasts a minute and is not another version of `wanted`."""
    return (
        track.previewUrl is not None
        and track.trackTimeMillis >= MIN_TRACK_SECONDS * 1000
        and not is_other_version(track.trackName, track.collectionName, wanted)
    )


def _search_terms(artist: str, title: str) -> list[tuple[str, str]]:
    """(artist, title) pairs to search: `(Feat. ...)` and ` / ...` removed, then every bracket removed."""
    title = re.sub(r"\s*/\s.*$", "", title)
    light = (artist, re.sub(r"\s*\(Feat\.[^)]*\)", "", title, flags=re.IGNORECASE))
    bare = (re.sub(r"\s*\([^)]*\)", "", artist).strip(), re.sub(r"\s*\([^)]*\)", "", title).strip())
    return [light] if light == bare else [light, bare]


class ItunesError(Exception):
    """The request failed or the answer was not what the API documents. Never cached as "no such song"."""


class _ChartRow(BaseModel):
    id: str


class _ChartFeed(BaseModel):
    updated: str
    results: list[_ChartRow]


class _Chart(BaseModel):
    feed: _ChartFeed


class _Rows(BaseModel):
    results: list[dict[str, JsonValue]]


class ItunesClient:
    """
    The iTunes endpoints the catalog needs. Requests are `API_INTERVAL_SECONDS` apart (the API allows about
    20 a minute); the sleep is injected so tests only count it. The first request does not wait.
    """

    def __init__(self, http: httpx.Client, sleep: Callable[[float], None] = time.sleep) -> None:
        self._http = http
        self._sleep = sleep
        self._asked = False

    def _get(self, url: str, params: Mapping[str, str] | None = None) -> httpx.Response:
        if self._asked:
            self._sleep(API_INTERVAL_SECONDS)
        self._asked = True
        try:
            response = self._http.get(url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as error:
            raise ItunesError(f"{url}: {error}") from error
        return response

    def _tracks(self, url: str, params: Mapping[str, str]) -> list[ItunesTrack]:
        """The `track` rows of a lookup or search answer, in the order given."""
        try:
            rows = _Rows.model_validate_json(self._get(url, params).content).results
            return [ItunesTrack.model_validate(row) for row in rows if row.get("wrapperType") == "track"]
        except ValidationError as error:
            raise ItunesError(f"{url}: unexpected answer: {error}") from error

    def chart_track_ids(self) -> tuple[str, list[int]]:
        """(when the chart was updated, its song ids best first)."""
        try:
            feed = _Chart.model_validate_json(self._get(CHART_URL).content).feed
        except ValidationError as error:
            raise ItunesError(f"{CHART_URL}: unexpected answer: {error}") from error
        return feed.updated, [int(row.id) for row in feed.results]

    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
        """Track details by id, `LOOKUP_BATCH` at a time, from one country's store (default KR)."""
        tracks: list[ItunesTrack] = []
        for first in range(0, len(ids), LOOKUP_BATCH):
            batch = ",".join(str(track_id) for track_id in ids[first : first + LOOKUP_BATCH])
            tracks += self._tracks(LOOKUP_URL, {"id": batch, "country": country})
        return tracks

    def find_track(self, artist: str, title: str) -> ItunesTrack | None:
        """
        The first usable original of `title` the US store knows (the KR store answers searches with nothing).
        It asks with `(Feat. ...)` and ` / ...` removed first, then with every bracket removed.
        """
        wanted_words = [word for word in re.split(r"\W+", title.casefold()) if len(word) >= 2]
        for term_artist, term_title in _search_terms(artist, title):
            params = {
                "term": f"{term_artist} {term_title}",
                "media": "music",
                "entity": "song",
                "limit": "10",
                "country": "US",
            }
            for track in self._tracks(SEARCH_URL, params):
                if any(word in track.trackName.casefold() for word in wanted_words) and usable(track, title):
                    return track
        return None

    def artist_tracks(self, artist_id: int) -> list[ItunesTrack]:
        """An artist's songs (the first 25 the store returns), remixes and commentaries included."""
        params = {"id": str(artist_id), "entity": "song", "limit": "25", "country": "KR"}
        return self._tracks(LOOKUP_URL, params)

    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
        """Song choices for a human reviewer, retaining album/version and missing-preview metadata."""
        return self._tracks(
            SEARCH_URL,
            {"term": term, "media": "music", "entity": "song", "limit": "20", "country": country},
        )


def default_client() -> ItunesClient:
    return ItunesClient(httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True))
