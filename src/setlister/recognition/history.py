from __future__ import annotations

import argparse
import json
import re
import wave
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import httpx
import numpy as np
import numpy.typing as npt
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.collect import CollectedSetlist, collect, run_yt_dlp
from setlister.catalog.itunes import USER_AGENT, ItunesClient
from setlister.catalog.resolve import ResolvedSong, resolve, resolve_with_side
from setlister.catalog.setlist import SetlistEntry, is_not_song, parse_setlist
from setlister.ingest.channel import recent_streams
from setlister.recognition.extend import Embed
from setlister.recognition.history_eval import Bundle, BundleScore, TrackWindow


@dataclass(frozen=True)
class _CollectArgs:
    channel: str
    limit: int
    tab: Literal["streams", "videos"]
    title: re.Pattern[str] | None
    exclude: list[str]
    out: Path


@dataclass(frozen=True)
class _ResolveArgs:
    setlists: Path
    out: Path


@dataclass(frozen=True)
class _BuildArgs:
    base: Path
    resolved: Path
    output: Path
    check_previews: Path


@dataclass(frozen=True)
class _EvaluateArgs:
    audio: Path
    tracks: Path
    truth: Path
    bundle: list[tuple[str, Path]]
    out: Path


def load_embed(bundle: Path) -> Embed:
    from setlister.recognition.clews import load_embed as load

    return load(bundle)


def run_ffmpeg(command: list[str]) -> None:
    from setlister.recognition.clews import run_ffmpeg as run

    run(command)


def _json_text(value: JsonValue) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def _write_json(path: Path, value: JsonValue) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_text(value) + "\n", encoding="utf-8")


def _collect(args: _CollectArgs) -> None:
    videos = recent_streams(args.channel, args.limit, tab=args.tab)
    if args.title is not None:
        videos = [video for video in videos if video.title is not None and args.title.search(video.title)]
    setlists = collect(run_yt_dlp, videos, set(args.exclude))
    _write_json(args.out / "setlists.json", [asdict(item) for item in setlists])
    print(_json_text({"setlists": len(setlists)}))


def _resolve(args: _ResolveArgs) -> None:
    setlists = TypeAdapter(list[CollectedSetlist]).validate_json(args.setlists.read_bytes())
    counts: Counter[str] = Counter()
    entries: dict[str, SetlistEntry] = {}
    first_setlist: dict[str, int] = {}
    for index, item in enumerate(setlists):
        for entry in item.entries:
            counts[entry.raw] += 1
            entries.setdefault(entry.raw, entry)
            first_setlist.setdefault(entry.raw, index)
    songs: dict[str, ResolvedSong] = {}
    resolved_by_raw: dict[str, ResolvedSong] = {}
    song_counts: Counter[str] = Counter()
    unresolved: list[str] = []
    matches: Counter[str] = Counter()
    not_song = 0
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as http:
        client = ItunesClient(http)
        sides: dict[str, Literal["left", "right", "paren", "title"]] = {}
        for raw, entry in entries.items():
            if is_not_song(entry.raw):
                not_song += 1
                continue
            result = resolve_with_side(entry, client, title_side=None)
            if result is not None:
                resolved_by_raw[raw], sides[raw] = result
        title_sides: list[Literal["left", "right"]] = []
        for item in setlists:
            artist_left = sum(sides.get(entry.raw) == "left" for entry in item.entries)
            artist_right = sum(sides.get(entry.raw) == "right" for entry in item.entries)
            title_sides.append("right" if artist_left > artist_right else "left")
        for raw, entry in entries.items():
            if raw not in resolved_by_raw and not is_not_song(raw):
                song = resolve(entry, client, title_side=title_sides[first_setlist[raw]])
                if song is not None:
                    resolved_by_raw[raw] = song
        for raw in entries:
            if is_not_song(raw):
                continue
            song = resolved_by_raw.get(raw)
            if song is None:
                unresolved.append(raw)
            else:
                matches[song.match] += 1
                songs.setdefault(song.song_id, song)
                song_counts[song.song_id] += counts[raw]
    lines: list[JsonValue] = []
    for item in setlists:
        for index, entry in enumerate(item.entries):
            song = resolved_by_raw.get(entry.raw)
            lines.append(
                {
                    "video_id": item.video_id,
                    "seconds": entry.seconds,
                    "next_seconds": item.entries[index + 1].seconds
                    if index + 1 < len(item.entries)
                    else None,
                    "raw": entry.raw,
                    "song_id": song.song_id if song is not None else None,
                    "match": song.match if song is not None else None,
                }
            )
    _write_json(args.out / "lines.json", lines)
    _write_json(
        args.out / "resolved.json",
        [{**asdict(song), "count": song_counts[song_id]} for song_id, song in songs.items()],
    )
    _write_json(
        args.out / "unresolved.json",
        [{"raw": raw, "count": counts[raw]} for raw in sorted(unresolved, key=lambda raw: -counts[raw])],
    )
    print(
        _json_text(
            {
                "artist": matches["artist"],
                "title": matches["title"],
                "not_song": not_song,
                "unresolved": len(unresolved),
                "resolved": len(songs),
            }
        )
    )


def _download(client: httpx.Client, url: str, destination: Path) -> None:
    response = client.get(url)
    response.raise_for_status()
    destination.write_bytes(response.content)


def _duration(wav: Path) -> float:
    with wave.open(str(wav), "rb") as decoded:
        return decoded.getnframes() / decoded.getframerate()


def _decode(source: Path, destination: Path) -> float:
    run_ffmpeg(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-i",
            str(source),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "22050",
            str(destination),
        ]
    )
    return _duration(destination)


def _build(args: _BuildArgs) -> None:
    from setlister.recognition.extend import build_bundle

    songs = TypeAdapter(list[ResolvedSong]).validate_json(args.resolved.read_bytes())
    previews = TypeAdapter(dict[int, str]).validate_json(args.check_previews.read_bytes())
    embed = load_embed(args.base)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as http:
        report = build_bundle(
            args.base,
            args.output,
            songs,
            embed=embed,
            fetch=lambda url, destination: _download(http, url, destination),
            decode=_decode,
            reference_previews=previews,
        )
    print(_json_text(asdict(report)))


def query_windows(
    audio: Path, tracks: Sequence[TrackWindow], embed: Embed
) -> dict[int, npt.NDArray[np.float32]]:
    queries: dict[int, npt.NDArray[np.float32]] = {}
    with TemporaryDirectory(prefix="tracksync-history-") as temporary:
        for track in tracks:
            clip = Path(temporary) / f"{track.track_id}.wav"
            run_ffmpeg(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-ss",
                    str(track.start),
                    "-t",
                    "20",
                    "-i",
                    str(audio),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "22050",
                    str(clip),
                ]
            )
            if 19.5 <= _duration(clip) <= 20.05:
                queries[track.track_id] = embed(clip, [(0.0, 20.0)])
    return queries


def _read_bundle(root: Path) -> Bundle:
    from setlister.recognition.history_eval import CatalogSong

    data = TypeAdapter(dict[str, JsonValue]).validate_json((root / "catalog.json").read_bytes())
    catalog = TypeAdapter(list[CatalogSong]).validate_python(data["entries"])
    with np.load(root / "references.npz", allow_pickle=False) as archive:
        raw = np.asarray(archive["raw"], dtype=np.float32)
        ids = TypeAdapter(list[str]).validate_python(archive["ids"].tolist())
    return Bundle(catalog, raw, ids)


def _print_scores(scores: Mapping[str, BundleScore]) -> None:
    print("bundle\tsongs\tin_catalog\tartist_confirmed\ttop1\ttop3\tno_track\twrong_max")
    for name, score in scores.items():
        wrong = "-" if score.wrong_max is None else f"{score.wrong_max:.4f}"
        print(
            f"{name}\t{score.songs}\t{score.in_catalog}\t{score.artist_confirmed}\t{score.top1}\t{score.top3}\t{score.no_track}\t{wrong}"
        )
    print("bundle\tthreshold\taccepted_correct\taccepted_wrong")
    for name, score in scores.items():
        for threshold, counts in score.thresholds.items():
            print(f"{name}\t{threshold:g}\t{counts['accepted_correct']}\t{counts['accepted_wrong']}")


def _evaluate(args: _EvaluateArgs) -> None:
    from setlister.recognition.history_eval import evaluate

    tracks = TypeAdapter(list[TrackWindow]).validate_json(args.tracks.read_bytes())
    truth = parse_setlist(args.truth.read_text(encoding="utf-8"))
    references = {name: _read_bundle(root) for name, root in args.bundle}
    queries = query_windows(args.audio, tracks, load_embed(args.bundle[0][1]))
    scores = evaluate(references=references, queries=queries, tracks=tracks, truth=truth)
    document: dict[str, JsonValue] = {name: asdict(score) for name, score in scores.items()}
    _write_json(args.out, document)
    _print_scores(scores)


def _named_bundle(value: str) -> tuple[str, Path]:
    name, separator, directory = value.partition("=")
    if not separator or not name or not directory:
        raise argparse.ArgumentTypeError(f"expected NAME=DIR, got {value!r}")
    return name, Path(directory)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Channel history catalog tools")
    commands = parser.add_subparsers(dest="command", required=True)
    collect_parser = commands.add_parser("collect")
    collect_parser.add_argument("--channel", required=True)
    collect_parser.add_argument("--limit", type=int, required=True)
    collect_parser.add_argument("--tab", choices=("streams", "videos"), default="streams")
    collect_parser.add_argument("--title")
    collect_parser.add_argument("--exclude", nargs="*", default=[])
    collect_parser.add_argument("--out", type=Path, required=True)
    resolve_parser = commands.add_parser("resolve")
    resolve_parser.add_argument("--setlists", type=Path, required=True)
    resolve_parser.add_argument("--out", type=Path, required=True)
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--base", type=Path, required=True)
    build_parser.add_argument("--resolved", type=Path, required=True)
    build_parser.add_argument("--output", type=Path, required=True)
    build_parser.add_argument("--check-previews", type=Path, required=True)
    evaluate_parser = commands.add_parser("evaluate")
    evaluate_parser.add_argument("--audio", type=Path, required=True)
    evaluate_parser.add_argument("--tracks", type=Path, required=True)
    evaluate_parser.add_argument("--truth", type=Path, required=True)
    evaluate_parser.add_argument("--bundle", type=_named_bundle, nargs="+", action="extend", required=True)
    evaluate_parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "collect":
        _collect(TypeAdapter(_CollectArgs).validate_python(vars(args)))
    elif args.command == "resolve":
        _resolve(TypeAdapter(_ResolveArgs).validate_python(vars(args)))
    elif args.command == "build":
        _build(TypeAdapter(_BuildArgs).validate_python(vars(args)))
    else:
        _evaluate(TypeAdapter(_EvaluateArgs).validate_python(vars(args)))


if __name__ == "__main__":
    main()
