"""
iTunes Search API access and the rules for picking the original recording (specs/019).

httpx and the standard library only: the catalog package must stay free of numpy, librosa and the API layer.
"""

from __future__ import annotations

import re

from .models import ItunesTrack

USER_AGENT = "setlister/0.1 (+https://github.com/daven-park/TrackSync)"
API_INTERVAL_SECONDS = 3.0
LOOKUP_BATCH = 200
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
