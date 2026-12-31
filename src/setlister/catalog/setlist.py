from __future__ import annotations

import re
from dataclasses import dataclass

_LINE = re.compile(r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+(.+?)\s*$")
_SYMBOLS = str.maketrans("", "", "★☆♥♡")
_ARTIST_TAIL = re.compile(r"(?:\s*외\s*\d+명|\.?\s*ver\.?)$", re.I)
NOT_SONG = re.compile(r"\b(?:OP|ED|OST)\b|오프닝|엔딩", re.IGNORECASE)


def song_names(text: str) -> list[str]:
    """피처링·대괄호를 제거하고 괄호 밖 이름 다음에 별칭을 순서대로 반환한다."""
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r"\(\s*feat\b\.?[^()]*\)", "", text, flags=re.IGNORECASE)
    aliases = re.findall(r"\(([^()]*)\)", text)
    outside = re.sub(r"\([^()]*\)", "", text)
    names = [re.sub(r"\.ver\b", "", name, flags=re.IGNORECASE).strip() for name in [outside, *aliases]]
    return list(dict.fromkeys(name for name in names if name))


def is_not_song(text: str) -> bool:
    return NOT_SONG.search(text) is not None


@dataclass(frozen=True)
class SetlistEntry:
    seconds: int
    title: str
    artist: str | None
    raw: str


def is_songlike(entry: SetlistEntry) -> bool:
    return entry.artist is not None or " - " in entry.raw


def _parts(value: str) -> tuple[str, str | None]:
    start = value.find("(")
    if start != -1:
        depth = 0
        for index in range(start, len(value)):
            if value[index] == "(":
                depth += 1
            elif value[index] == ")":
                depth -= 1
                if depth == 0:
                    artist = value[start + 1 : index].strip()
                    artist = _ARTIST_TAIL.sub("", artist).strip()
                    return value[:start].strip(), artist or None
    return value.split(" - ", 1)[0].strip(), None


def parse_setlist(text: str) -> list[SetlistEntry]:
    entries: list[SetlistEntry] = []
    for line in text.splitlines():
        match = _LINE.fullmatch(line)
        if match is None:
            continue
        hours, minutes, seconds, value = match.groups()
        raw = value.translate(_SYMBOLS).strip()
        title, artist = _parts(raw)
        if title:
            time = int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)
            entries.append(SetlistEntry(time, title, artist, raw))
    return sorted(entries, key=lambda entry: entry.seconds)
