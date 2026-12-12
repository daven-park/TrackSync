"""Metadata-only search assistance; results are never labels or recognition scores."""

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from setlister.catalog.models import CatalogEntry


class SearchMatchKind(StrEnum):
    TEXT = "text"
    SPELLING = "spelling"


class ReviewSearchAlias(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    song_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    artist: str = Field(min_length=1)


class ReviewSearchMatch(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: str
    title: str
    artist: str
    match_kind: SearchMatchKind


class ReviewSearchResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    query: str
    total: int
    matches: list[ReviewSearchMatch]
    metadata_only: Literal[True] = True


def _words(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", text).casefold())
    unaccented = "".join(char for char in folded if not unicodedata.combining(char))
    return re.sub(r"[\W_]+", " ", unicodedata.normalize("NFC", unaccented)).split()


def _one_edit(left: str, right: str) -> bool:
    if abs(len(left) - len(right)) > 1:
        return False
    if len(left) == len(right):
        return sum(a != b for a, b in zip(left, right, strict=True)) == 1
    short, long = sorted((left, right), key=len)
    for index, char in enumerate(short):
        if char != long[index]:
            return short[index:] == long[index + 1 :]
    return True


def _spelling(token: str, words: list[str]) -> bool:
    return (
        len(token) >= 4
        and token.isascii()
        and token.isalpha()
        and any(word.isascii() and word.isalpha() and _one_edit(token, word) for word in words)
    )


def search_review_catalog(
    catalog: Sequence[CatalogEntry],
    query: str,
    limit: int = 60,
    *,
    aliases: Sequence[ReviewSearchAlias] = (),
) -> ReviewSearchResult:
    """Suggest stable canonical IDs using only title/artist, leaving all input declarations untouched."""
    if len(query) > 200:
        raise ValueError("검색어는 200자 이내로 입력해 주세요.")
    if not 1 <= limit <= 60:
        raise ValueError("검색 표시 수는 1~60이어야 해요.")
    catalog_ids = {song.song_id for song in catalog}
    alias_words: dict[str, list[str]] = {}
    for alias in aliases:
        if alias.song_id not in catalog_ids:
            raise ValueError("검색 별칭에 목록 밖 곡이 있어요.")
        alias_words.setdefault(alias.song_id, []).extend(_words(f"{alias.title} {alias.artist}"))
    tokens = _words(query)
    exact: list[ReviewSearchMatch] = []
    spelling: list[ReviewSearchMatch] = []
    for song in catalog:
        words = _words(f"{song.title} {song.artist}") + alias_words.get(song.song_id, [])
        unmatched = [token for token in tokens if not any(token in word for word in words)]
        if not unmatched and (tokens or not query.strip()):
            kind = SearchMatchKind.TEXT
        elif len(unmatched) == 1 and _spelling(unmatched[0], words):
            kind = SearchMatchKind.SPELLING
        else:
            continue
        match = ReviewSearchMatch(song_id=song.song_id, title=song.title, artist=song.artist, match_kind=kind)
        (exact if kind == SearchMatchKind.TEXT else spelling).append(match)
    matches = exact + spelling
    return ReviewSearchResult(query=query, total=len(matches), matches=matches[:limit])
