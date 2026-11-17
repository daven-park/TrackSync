"""
Assembling the reference catalog from its sources (specs/019): pure rules, and `main` for the I/O.

Standard library, httpx and pydantic only: no numpy, librosa or API layer.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, TypeAdapter

from .itunes import ItunesClient, default_client, song_key, usable
from .models import CatalogEntry, CatalogOrigin, ItunesTrack, Song
from .seed_catalog import load_seed_catalog, write_catalog

TARGET_SIZE = 400
PER_ARTIST = 3


class SongRules(BaseModel):
    model_config = ConfigDict(extra="ignore")

    song_pattern: str


class Video(BaseModel):
    model_config = ConfigDict(extra="ignore")

    videoId: str = ""
    rules: SongRules
    durations: dict[str, float] = {}
    durationsNotFound: list[str] = []


class Manifest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    videos: list[Video]


def parse_song_chapter(pattern: re.Pattern[str], chapter: str) -> tuple[str, str] | None:
    """(artist, title) of a song chapter, None for any other. `Title / -1key` is the plain song."""
    found = pattern.match(chapter)
    if found is None:
        return None
    return found["artist"].strip(), re.sub(r"\s*/\s.*$", "", found["title"]).strip()


def stream_songs(manifest: Mapping[str, object]) -> list[tuple[str, str]]:
    """
    The songs streamers sang in the 017/018 spike videos, as (artist, title). A video's song chapters are the
    titles in its manifest `durations` (original length found) and `durationsNotFound` that match its
    `song_pattern`; other chapters do not match. A key-shifted take (`Title / -1key`) is the same song as the
    plain one, and a song sung twice is listed once.
    """
    songs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for video in Manifest.model_validate(manifest).videos:
        pattern = re.compile(video.rules.song_pattern)
        for chapter in (*video.durations, *video.durationsNotFound):
            if (song := parse_song_chapter(pattern, chapter)) and (key := song_key(*song)) not in seen:
                seen.add(key)
                songs.append(song)
    return songs


class Found(NamedTuple):
    """A song a source turned up: the iTunes track, its origin and, for a seed song, the seed's own row."""

    track: ItunesTrack
    origin: CatalogOrigin
    seed: Song | None


def assemble_catalog(
    found: Sequence[Found], *, target_size: int = TARGET_SIZE, per_artist: int = PER_ARTIST
) -> list[CatalogEntry]:
    """
    Catalog entries from the sources' finds, in the order given, until `target_size`. A song already in (same
    iTunes id or same `song_key`) is not added again; when the repeat is a seed song, the entry already there
    takes the seed's id and spelling, so a seed song always keeps its `s0xx` id. `artist` finds are limited to
    `per_artist` per iTunes artist.
    """
    entries: list[CatalogEntry] = []
    where: dict[int | str, int] = {}  # iTunes track id and song key -> index in `entries`
    per_artist_taken: dict[int, int] = {}
    for item in found:
        if len(entries) >= target_size:
            break
        track = item.track
        key = song_key(track.artistName, track.trackName)
        index = where.get(track.trackId, where.get(key))
        if index is not None:
            if item.seed is not None:
                entries[index] = entries[index].model_copy(
                    update={
                        "song_id": item.seed.song_id,
                        "title": item.seed.title,
                        "artist": item.seed.artist,
                    }
                )
            continue
        if item.origin == CatalogOrigin.ARTIST:
            if per_artist_taken.get(track.artistId, 0) >= per_artist:
                continue
            per_artist_taken[track.artistId] = per_artist_taken.get(track.artistId, 0) + 1
        seed = item.seed
        where[track.trackId] = where[key] = len(entries)
        entries.append(
            CatalogEntry(
                song_id=seed.song_id if seed else f"it{track.trackId}",
                title=seed.title if seed else track.trackName,
                artist=seed.artist if seed else track.artistName,
                itunes_track_id=track.trackId,
                duration_seconds=track.trackTimeMillis / 1000,
                origin=item.origin,
            )
        )
    return entries


OVERRIDE_COLUMNS = ("chapter", "itunes_track_id", "note")


def load_overrides(path: str | Path) -> dict[str, int | None]:
    """
    The human-reviewed answers for stream songs (specs/032 R1): chapter key -> iTunes track id, or None when
    the song is not on iTunes (`none`). A bad header, row, value or repeated chapter raises a `ValueError`
    naming the row (1 is the header).
    """
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if tuple(rows[0] if rows else ()) != OVERRIDE_COLUMNS:
        raise ValueError(f"row 1: expected the columns {','.join(OVERRIDE_COLUMNS)}")
    overrides: dict[str, int | None] = {}
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(OVERRIDE_COLUMNS):
            raise ValueError(f"row {number}: expected {len(OVERRIDE_COLUMNS)} columns, got {len(row)}")
        chapter, track_id, _note = row
        if chapter in overrides:
            raise ValueError(f"row {number}: {chapter!r} is already overridden")
        if track_id != "none" and not track_id.isdecimal():
            raise ValueError(f"row {number}: itunes_track_id must be a number or none, got {track_id!r}")
        overrides[chapter] = None if track_id == "none" else int(track_id)
    return overrides


class _ChartCache(BaseModel):
    updated: str
    tracks: list[ItunesTrack]


_FINDS = TypeAdapter(
    dict[str, ItunesTrack | None]
)  # "what a search answered": a track, or null for "nothing usable"
_TRACKS = TypeAdapter(list[ItunesTrack])
_BY_ID = TypeAdapter(dict[int, ItunesTrack])


def artist_finds(tracks: Sequence[ItunesTrack], artist_id: int) -> list[Found]:
    """
    The `artist` finds of one expanded artist: its usable tracks whose `artistId` is that artist, in order.
    An artist's track list also holds other singers' covers that feature it; those are not its songs (033).
    """
    return [Found(t, CatalogOrigin.ARTIST, None) for t in tracks if t.artistId == artist_id and usable(t, "")]


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _chart(cache: Path, client: ItunesClient) -> _ChartCache:
    """The KR chart with its tracks in chart order; ids the KR store does not know are dropped."""
    if cache.exists():
        return _ChartCache.model_validate_json(cache.read_bytes())
    updated, ids = client.chart_track_ids()
    by_id = {track.trackId: track for track in client.lookup_tracks(ids)}
    chart = _ChartCache(updated=updated, tracks=[by_id[i] for i in ids if i in by_id])
    _write(cache, chart.model_dump_json(indent=1).encode())
    return chart


def _artist_tracks(cache: Path, client: ItunesClient, artist_id: int) -> list[ItunesTrack]:
    path = cache / "artists" / f"{artist_id}.json"
    if path.exists():
        return _TRACKS.validate_json(path.read_bytes())
    tracks = client.artist_tracks(artist_id)
    _write(path, _TRACKS.dump_json(tracks, indent=1))
    return tracks


def _find_all(
    cache: Path, wanted: Mapping[str, tuple[str, str]], client: ItunesClient
) -> dict[str, ItunesTrack | None]:
    """`find_track` for each key -> (artist, title); cached answers are reused, new ones saved at once."""
    answers = _FINDS.validate_json(cache.read_bytes()) if cache.exists() else {}
    for key, (artist, title) in wanted.items():
        if key not in answers:
            answers[key] = client.find_track(artist, title)
            _write(cache, _FINDS.dump_json(answers, indent=1))
    return {key: answers[key] for key in wanted}


def _override_tracks(cache: Path, ids: Sequence[int], client: ItunesClient) -> dict[int, ItunesTrack]:
    """
    The iTunes tracks of the override ids. The US store is asked first (the stream songs were found there, so
    their names match), the KR store for the ids it lacks. Answers are cached by track id.
    """
    known = _BY_ID.validate_json(cache.read_bytes()) if cache.exists() else {}
    for country in ("US", "KR"):
        if left := [i for i in ids if i not in known]:
            known |= {t.trackId: t for t in client.lookup_tracks(left, country=country)}
            _write(cache, _BY_ID.dump_json(known, indent=1))
    return known


def stream_tracks(
    cache: Path,
    wanted: Mapping[str, tuple[str, str]],
    overrides: Mapping[str, int | None],
    client: ItunesClient,
) -> dict[str, ItunesTrack | None]:
    """
    The iTunes track for each stream song key (artist - title): the override's track when the song has one
    (`None` for `none`), otherwise what the search finds. Overridden songs are not searched. An override for a
    song that is not in `wanted`, or for an id without a track and preview, is a `ValueError`: a human decided
    it, so it is never guessed around.
    """
    if unknown := [key for key in overrides if key not in wanted]:
        raise ValueError(f"overrides for songs that are not streamer songs: {unknown}")
    searched = _find_all(
        cache / "stream.json", {key: pair for key, pair in wanted.items() if key not in overrides}, client
    )
    ids = [i for key, i in overrides.items() if key in wanted and i is not None]
    pinned = _override_tracks(cache / "overrides.json", ids, client)
    if lost := [i for i in ids if i not in pinned or pinned[i].previewUrl is None]:
        raise ValueError(f"override ids not found in the US or KR store, or without a preview: {lost}")
    tracks: dict[str, ItunesTrack | None] = {}
    for key in wanted:
        if key not in overrides:
            tracks[key] = searched[key]
        elif (track_id := overrides[key]) is None:
            tracks[key] = None
        else:
            tracks[key] = pinned[track_id]
    return tracks


def main(argv: Sequence[str] | None = None, *, client: ItunesClient | None = None) -> None:
    """
    Build `data/catalog.csv` and `data/catalog.meta.json`: streamer songs, seed songs, the KR chart, then more
    songs of the same artists, until `TARGET_SIZE`. Every iTunes answer is cached under `--cache`, so a run
    that stops (or fails on a request) continues from there and a finished one needs no network.
    """
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("data/spike-017/manifest.json"))
    parser.add_argument("--seed", type=Path, default=Path("data/catalog_seed.csv"))
    parser.add_argument("--overrides", type=Path, default=Path("data/catalog_stream_overrides.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/catalog.csv"))
    parser.add_argument("--cache", type=Path, default=Path("data/catalog-build"))
    args = parser.parse_args(argv)
    itunes = client or default_client()

    streamed = {
        f"{artist} - {title}": (artist, title)
        for artist, title in stream_songs(json.loads(args.manifest.read_text()))
    }
    seeds = {song.song_id: song for song in load_seed_catalog(args.seed)}
    stream_found = stream_tracks(args.cache, streamed, load_overrides(args.overrides), itunes)
    seed_found = _find_all(
        args.cache / "seed.json", {i: (s.artist, s.title) for i, s in seeds.items()}, itunes
    )

    chart = _chart(args.cache / "chart.json", itunes)

    found = [Found(t, CatalogOrigin.STREAM, None) for t in stream_found.values() if t is not None]
    found += [Found(t, CatalogOrigin.SEED, seeds[i]) for i, t in seed_found.items() if t is not None]
    found += [Found(t, CatalogOrigin.CHART, None) for t in chart.tracks if usable(t, "")]
    artist_ids = list(dict.fromkeys(item.track.artistId for item in found))
    catalog = assemble_catalog(found, target_size=TARGET_SIZE, per_artist=PER_ARTIST)
    for artist_id in artist_ids:
        if len(catalog) >= TARGET_SIZE:
            break
        found += artist_finds(_artist_tracks(args.cache, itunes, artist_id), artist_id)
        catalog = assemble_catalog(found, target_size=TARGET_SIZE, per_artist=PER_ARTIST)

    write_catalog(args.out, catalog)
    not_found = [
        {"origin": "stream", "artist": artist, "title": title}
        for key, (artist, title) in streamed.items()
        if stream_found[key] is None
    ] + [
        {"origin": "seed", "artist": song.artist, "title": song.title}
        for i, song in seeds.items()
        if seed_found[i] is None
    ]
    meta = {
        "builtAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "chartUpdated": chart.updated,
        "counts": {origin.value: sum(e.origin == origin for e in catalog) for origin in CatalogOrigin},
        "total": len(catalog),
        "notFound": not_found,
    }
    args.out.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(catalog)} songs -> {args.out} ({meta['counts']}), {len(not_found)} not found")


if __name__ == "__main__":
    main()
