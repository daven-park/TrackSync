from __future__ import annotations

import argparse
import json
import logging
import re
import time
import wave
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import httpx
import numpy as np
import numpy.typing as npt
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.charts import (
    KY_CHART_URL,
    KY_PERIODS,
    REQUEST_INTERVAL_SECONDS,
    TJ_CHART_URL,
    TJ_GENRES,
    ChartRow,
    chart_setlist,
    ky_chart_rows,
    month_ranges,
    tj_chart_rows,
)
from setlister.catalog.collect import CollectedSetlist, RunYtDlp, collect, run_yt_dlp
from setlister.catalog.itunes import USER_AGENT, ItunesClient, ItunesError, usable
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong, TrackSource, resolve, resolve_with_side
from setlister.catalog.setlist import SetlistEntry, is_not_song, parse_setlist, song_names
from setlister.ingest.channel import ChannelVideo, recent_streams
from setlister.recognition.extend import Decode, Embed, Fetch, preview_windows
from setlister.recognition.history_eval import Bundle, BundleScore, TrackWindow
from setlister.recognition.verify import (
    Verdict,
    alternatives,
    best_score,
    judge,
    pick_replacement,
    span_for,
    window_starts,
)

logger = logging.getLogger(__name__)
ChartRequest = Callable[[str, str, Mapping[str, str] | None], bytes]


@dataclass(frozen=True)
class _CollectArgs:
    channel: str
    limit: int
    tab: Literal["streams", "videos"]
    title: re.Pattern[str] | None
    exclude: list[str]
    out: Path
    video: list[str]


@dataclass(frozen=True)
class _ResolveArgs:
    setlists: Path
    out: Path
    origin: Literal["channel", "chart", "artist"] = "channel"


@dataclass(frozen=True)
class _ChartsArgs:
    out: Path
    tj_from: date
    no_ky: bool
    no_itunes: bool


@dataclass(frozen=True)
class _BuildArgs:
    base: Path
    resolved: list[Path]
    output: Path
    check_previews: Path


@dataclass(frozen=True)
class _ArtistsArgs:
    resolved: list[Path]
    out: Path
    per_artist: int


@dataclass(frozen=True)
class _EvaluateArgs:
    audio: Path
    tracks: Path
    truth: Path
    bundle: list[tuple[str, Path]]
    out: Path


@dataclass(frozen=True)
class _VerifyArgs:
    setlists: Path
    lines: Path
    resolved: Path
    base: Path
    audio_dir: Path
    out: Path
    all: bool
    yt_dlp_arg: list[str]


@dataclass(frozen=True)
class _VerifyLine:
    video_id: str
    seconds: float
    next_seconds: float | None
    raw: str
    song_id: str | None
    match: str | None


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
    if args.video:
        videos = [
            ChannelVideo(video_id, None, f"https://www.youtube.com/watch?v={video_id}", None, None)
            for video_id in args.video
        ]
    else:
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
            if args.origin != "chart" and is_not_song(entry.raw):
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
            if raw not in resolved_by_raw and not (args.origin != "chart" and is_not_song(raw)):
                song = resolve(entry, client, title_side=title_sides[first_setlist[raw]])
                if song is not None:
                    resolved_by_raw[raw] = song
        for raw in entries:
            if args.origin != "chart" and is_not_song(raw):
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
        [
            {**asdict(song), "origin": args.origin, "count": song_counts[song_id]}
            for song_id, song in songs.items()
        ],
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

    songs = [
        song
        for path in args.resolved
        for song in TypeAdapter(list[ResolvedSong]).validate_json(path.read_bytes())
    ]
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


def _chart_request(http: httpx.Client, method: str, url: str, data: Mapping[str, str] | None) -> bytes:
    response = http.request(method, url, data=data)
    response.raise_for_status()
    return response.content


def _chart_month(value: str) -> date:
    return date.fromisoformat(f"{value}-01")


def _charts(
    args: _ChartsArgs,
    *,
    request: ChartRequest | None,
    sleep: Callable[[float], None] | None,
    today: date | None,
) -> None:
    sleep = sleep if sleep is not None else time.sleep
    today = today if today is not None else date.today()
    asked = False
    rows: list[ChartRow] = []
    counts: dict[str, int] = {"tj": 0, "ky": 0, "itunes": 0}

    def pause() -> None:
        nonlocal asked
        if asked:
            sleep(REQUEST_INTERVAL_SECONDS)
        asked = True

    def add(source: str, load: Callable[[], list[ChartRow]]) -> None:
        pause()
        try:
            found = load()
        except (httpx.HTTPError, ValueError, KeyError, ItunesError) as exc:
            logger.warning("차트 요청을 건너뜁니다: %s (%s)", source, exc)
            return
        counts[source] += len(found)
        rows.extend(found)

    with httpx.Client(headers={"User-Agent": USER_AGENT}) as http:
        request = (
            request
            if request is not None
            else lambda method, url, data: _chart_request(http, method, url, data)
        )
        for start, end in month_ranges(args.tj_from, today):
            for genre in TJ_GENRES:
                data = {
                    "chartType": "TOP",
                    "searchStartDate": start,
                    "searchEndDate": end,
                    "strType": genre,
                }

                def tj_rows(data: Mapping[str, str] = data) -> list[ChartRow]:
                    return tj_chart_rows(request("POST", TJ_CHART_URL, data))

                add("tj", tj_rows)
        if not args.no_ky:
            for period in KY_PERIODS:
                url = f"{KY_CHART_URL}?period={period}"

                def ky_rows(url: str = url) -> list[ChartRow]:
                    return ky_chart_rows(request("GET", url, None).decode("utf-8"))

                add("ky", ky_rows)
        if not args.no_itunes:
            client = ItunesClient(http, sleep=sleep)

            def itunes_rows() -> list[ChartRow]:
                _, ids = client.chart_track_ids()
                pause()
                return [
                    ChartRow(track.trackName, track.artistName)
                    for track in client.lookup_tracks(ids, country="KR")
                ]

            add("itunes", itunes_rows)
    setlist = chart_setlist(rows)
    _write_json(args.out / "setlists.json", [asdict(setlist)])
    print(_json_text({**counts, "unique": len(setlist.entries)}))


def _artists(args: _ArtistsArgs) -> None:
    ids = [
        song.itunes_track_id
        for path in args.resolved
        for song in TypeAdapter(list[ResolvedSong]).validate_json(path.read_bytes())
        if song.match == "artist"
    ]
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as http:
        client = ItunesClient(http)
        artist_ids = list(dict.fromkeys(track.artistId for track in client.lookup_tracks(ids, country="US")))
        tracks: list[tuple[ItunesTrack, str]] = []
        for artist_id in artist_ids:
            tracks.extend(
                [
                    (track, track.previewUrl)
                    for track in client.artist_tracks(artist_id)
                    if track.artistId == artist_id and isinstance(track.previewUrl, str) and usable(track, "")
                ][: args.per_artist]
            )
        american = {
            track.trackId: track
            for track in client.lookup_tracks([track.trackId for track, _ in tracks], country="US")
        }
    songs: list[ResolvedSong] = []
    for track, preview in tracks:
        us = american.get(track.trackId, track)
        songs.append(
            ResolvedSong(
                f"it{track.trackId}",
                track.trackName,
                track.artistName,
                track.trackId,
                track.trackTimeMillis / 1000,
                preview,
                "artist",
                us.trackName or track.trackName,
                us.artistName or track.artistName,
                origin="artist",
            )
        )
    _write_json(args.out / "resolved.json", [asdict(song) for song in songs])
    print(_json_text({"artists": len(artist_ids), "songs": len(songs)}))


def _completed_audio(directory: Path, video_id: str) -> Path | None:
    return next(
        (
            path
            for path in sorted(directory.glob(f"{video_id}.*"))
            if path.is_file()
            and not any(marker in path.name for marker in (".part", ".ytdl", ".temp."))
            and path.stat().st_size > 0
        ),
        None,
    )


def _video_audio(video_id: str, args: _VerifyArgs, run: RunYtDlp) -> Path | None:
    existing = _completed_audio(args.audio_dir, video_id)
    if existing is not None:
        return existing
    try:
        run(
            [
                "yt-dlp",
                "-f",
                "bestaudio[ext=m4a]/bestaudio",
                "-o",
                str(args.audio_dir / f"{video_id}.%(ext)s"),
                *args.yt_dlp_arg,
                "--",
                f"https://www.youtube.com/watch?v={video_id}",
            ]
        )
        downloaded = _completed_audio(args.audio_dir, video_id)
        if downloaded is None:
            raise FileNotFoundError("완성된 오디오 파일이 없습니다")
        return downloaded
    except Exception as exc:
        logger.warning("영상 오디오를 받지 못했습니다: %s (%s)", video_id, exc)
        return None


def _verification_query(
    line: _VerifyLine, audio: Path, work: Path, embed: Embed, ffmpeg: Callable[[list[str]], None]
) -> npt.NDArray[np.float32] | None:
    start, length = span_for(line.seconds, line.next_seconds)
    clip = work / "query.wav"
    ffmpeg(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-ss",
            str(start),
            "-t",
            str(length),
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
    actual_length = _duration(clip)
    if actual_length < 1.0:
        logger.warning("검증 구간이 너무 짧아 건너뜁니다: %s %s", line.video_id, line.seconds)
        return None
    return np.asarray(embed(clip, window_starts(actual_length)), dtype=np.float32)


def _verify(
    args: _VerifyArgs,
    *,
    run: RunYtDlp | None,
    ffmpeg: Callable[[list[str]], None] | None,
    embed: Embed | None,
    client: TrackSource | None,
    fetch: Fetch | None,
    decode: Decode | None,
) -> None:
    TypeAdapter(list[CollectedSetlist]).validate_json(args.setlists.read_bytes())
    lines = TypeAdapter(list[_VerifyLine]).validate_json(args.lines.read_bytes())
    rows = TypeAdapter(list[dict[str, JsonValue]]).validate_json(args.resolved.read_bytes())
    songs = TypeAdapter(list[ResolvedSong]).validate_python(rows)
    run = run if run is not None else run_yt_dlp
    ffmpeg = ffmpeg if ffmpeg is not None else run_ffmpeg
    embed = embed if embed is not None else load_embed(args.base)
    decode = decode if decode is not None else _decode
    args.audio_dir.mkdir(parents=True, exist_ok=True)
    audio_by_video: dict[str, Path | None] = {}
    verified: list[JsonValue] = []
    report: list[JsonValue] = []
    summary = {"verified": 0, "unclear": 0, "replaced": 0, "dropped": 0, "skipped": 0}
    with (
        httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as http,
        TemporaryDirectory(prefix="tracksync-verify-") as temporary,
    ):
        client = client if client is not None else ItunesClient(http)
        fetch = fetch if fetch is not None else lambda url, destination: _download(http, url, destination)
        work = Path(temporary)

        def reference(song: ResolvedSong) -> npt.NDArray[np.float32]:
            source, wav = work / "preview", work / "preview.wav"
            fetch(song.preview_url, source)
            return np.asarray(embed(wav, preview_windows(decode(source, wav))), dtype=np.float32)

        for row, song in zip(rows, songs, strict=True):
            if not args.all and song.match != "title":
                verified.append(row)
                continue
            queries: list[npt.NDArray[np.float32]] = []
            for line in lines:
                if line.song_id != song.song_id:
                    continue
                if line.video_id not in audio_by_video:
                    audio_by_video[line.video_id] = _video_audio(line.video_id, args, run)
                audio = audio_by_video[line.video_id]
                if audio is not None:
                    query = _verification_query(line, audio, work, embed, ffmpeg)
                    if query is not None:
                        queries.append(query)
            scores: list[float] = []
            if queries:
                try:
                    vectors = reference(song)
                    scores = [best_score(query, vectors) for query in queries]
                except Exception as exc:
                    logger.warning("곡 미리듣기 검증을 건너뜁니다: %s (%s)", song.song_id, exc)
            verdict = judge(scores)
            replacement: tuple[ResolvedSong, float] | None = None
            if verdict == Verdict.WRONG:
                try:
                    candidates = alternatives(
                        song_names(song.title) + [song.us_title], client, song.itunes_track_id
                    )
                except ItunesError as exc:
                    logger.warning("대체 후보 조회를 건너뜁니다: %s (%s)", song.song_id, exc)
                    candidates = []
                scored = []
                for candidate in candidates:
                    try:
                        vectors = reference(candidate)
                        score = max(best_score(query, vectors) for query in queries)
                    except Exception as exc:
                        logger.warning("대체 후보 미리듣기를 건너뜁니다: %s (%s)", candidate.song_id, exc)
                        continue
                    scored.append((candidate, score))
                replacement = pick_replacement(scored)
                if replacement is None:
                    summary["dropped"] += 1
                else:
                    summary["replaced"] += 1
                    verified.append({**row, **asdict(replacement[0])})
            else:
                summary[verdict.value] += 1
                verified.append(row)
            report.append(
                {
                    "song_id": song.song_id,
                    "title": song.title,
                    "artist": song.artist,
                    "verdict": verdict.value,
                    "scores": [score for score in scores],
                    "replacement": replacement[0].song_id if replacement is not None else None,
                    "replacement_score": replacement[1] if replacement is not None else None,
                }
            )
    _write_json(args.out / "verified.json", verified)
    _write_json(args.out / "verify-report.json", report)
    print(_json_text({key: value for key, value in summary.items()}))


def main(
    argv: Sequence[str] | None = None,
    *,
    run: RunYtDlp | None = None,
    ffmpeg: Callable[[list[str]], None] | None = None,
    embed: Embed | None = None,
    client: TrackSource | None = None,
    fetch: Fetch | None = None,
    decode: Decode | None = None,
    request: ChartRequest | None = None,
    sleep: Callable[[float], None] | None = None,
    today: date | None = None,
) -> None:
    parser = argparse.ArgumentParser(description="Channel history catalog tools")
    commands = parser.add_subparsers(dest="command", required=True)
    collect_parser = commands.add_parser("collect")
    collect_parser.add_argument("--channel", default="")
    collect_parser.add_argument("--video", action="append", default=[])
    collect_parser.add_argument("--limit", type=int)
    collect_parser.add_argument("--tab", choices=("streams", "videos"), default="streams")
    collect_parser.add_argument("--title")
    collect_parser.add_argument("--exclude", nargs="*", default=[])
    collect_parser.add_argument("--out", type=Path, required=True)
    resolve_parser = commands.add_parser("resolve")
    resolve_parser.add_argument("--setlists", type=Path, required=True)
    resolve_parser.add_argument("--out", type=Path, required=True)
    resolve_parser.add_argument("--origin", choices=("channel", "chart", "artist"), default="channel")
    charts_parser = commands.add_parser("charts")
    charts_parser.add_argument("--out", type=Path, required=True)
    charts_parser.add_argument("--tj-from", type=_chart_month, required=True)
    charts_parser.add_argument("--no-ky", action="store_true")
    charts_parser.add_argument("--no-itunes", action="store_true")
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--base", type=Path, required=True)
    build_parser.add_argument("--resolved", type=Path, action="append", required=True)
    build_parser.add_argument("--output", type=Path, required=True)
    build_parser.add_argument("--check-previews", type=Path, required=True)
    artists_parser = commands.add_parser("artists")
    artists_parser.add_argument("--resolved", type=Path, action="append", required=True)
    artists_parser.add_argument("--out", type=Path, required=True)
    artists_parser.add_argument("--per-artist", type=int, default=25)
    evaluate_parser = commands.add_parser("evaluate")
    evaluate_parser.add_argument("--audio", type=Path, required=True)
    evaluate_parser.add_argument("--tracks", type=Path, required=True)
    evaluate_parser.add_argument("--truth", type=Path, required=True)
    evaluate_parser.add_argument("--bundle", type=_named_bundle, nargs="+", action="extend", required=True)
    evaluate_parser.add_argument("--out", type=Path, required=True)
    verify_parser = commands.add_parser("verify")
    for flag in ("setlists", "lines", "resolved", "base", "audio-dir", "out"):
        verify_parser.add_argument(f"--{flag}", type=Path, required=True)
    verify_parser.add_argument("--all", action="store_true")
    verify_parser.add_argument("--yt-dlp-arg", action="append", default=[])
    args = parser.parse_args(argv)
    if args.command == "collect":
        if not args.video and not args.channel:
            parser.error("--channel 또는 --video 중 하나가 필요합니다")
        if not args.video and args.limit is None:
            parser.error("--channel일 때 --limit이 필요합니다")
        args.limit = args.limit if args.limit is not None else 0
        _collect(TypeAdapter(_CollectArgs).validate_python(vars(args)))
    elif args.command == "resolve":
        _resolve(TypeAdapter(_ResolveArgs).validate_python(vars(args)))
    elif args.command == "build":
        _build(TypeAdapter(_BuildArgs).validate_python(vars(args)))
    elif args.command == "charts":
        _charts(
            TypeAdapter(_ChartsArgs).validate_python(vars(args)), request=request, sleep=sleep, today=today
        )
    elif args.command == "artists":
        _artists(TypeAdapter(_ArtistsArgs).validate_python(vars(args)))
    elif args.command == "verify":
        _verify(
            TypeAdapter(_VerifyArgs).validate_python(vars(args)),
            run=run,
            ffmpeg=ffmpeg,
            embed=embed,
            client=client,
            fetch=fetch,
            decode=decode,
        )
    else:
        _evaluate(TypeAdapter(_EvaluateArgs).validate_python(vars(args)))


if __name__ == "__main__":
    main()
