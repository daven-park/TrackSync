"""
Spec 017 spike: compare the librosa heuristic with PANNs CNN14 on three live-stream VODs.

    uv run --with torch==2.15.0 --with panns-inference==0.1.1 \\
        python scripts/spike_017.py [--video A|B|C] [--skip-download]

Steps per video: chapters (yt-dlp) -> original song lengths (iTunes, then MusicBrainz; cached in the manifest)
-> weak labels CSV -> audio (yt-dlp, gitignored; each 600 s chunk is decoded to 32 kHz mono by ffmpeg) -> both
classifiers over the chunks with timing -> metrics -> data/spike-017/results.json.

Outside mypy and coverage on purpose (specs/017): torch and panns-inference are not project dependencies.
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

from setlister.db.models import SegmentLabel
from setlister.pipeline.segment_eval import (
    CandidateRule,
    Chapter,
    TuningCell,
    WeakLabelRules,
    candidate_metrics,
    choose_setting,
    frame_metrics,
    read_labels_csv,
    weak_labels,
    write_labels_csv,
)
from setlister.segmentation.audioset import AudioSetThresholds, labels_from_audioset
from setlister.segmentation.frames import spans_from_frame_labels
from setlister.segmentation.heuristic import HEURISTIC_MODEL, heuristic_classifier
from setlister.segmentation.panns import (
    PANNS_MODEL,
    PANNS_MUSIC_IS_SINGING,
    PANNS_SMOOTH_SECONDS,
    PANNS_THRESHOLDS,
    frame_labels,
)
from setlister.segmentation.spans import SegmentSpan, candidate_spans, merge_segments, to_source_spans

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "spike-017"
MANIFEST = DATA / "manifest.json"
RESULTS = DATA / "results.json"
AUDIO = DATA / "audio"
LABELS = DATA / "labels"

CHUNK_SECONDS = 600
SAMPLE_RATE = 32000
PANNS_WINDOW_SECONDS = 30
MIN_FREE_BYTES = 500 * 1024 * 1024
FFMPEG = "/opt/homebrew/bin/ffmpeg"
USER_AGENT = "setlister-spike/0.1 (+https://github.com/daven-park/TrackSync)"
# Words that mark another recording than the studio original; skipped unless the chapter title has them too.
OTHER_VERSIONS = ("inst", "karaoke", "live", "remix", "acoustic", "cover", "mr ", "piano")


# ---------- manifest and durations ----------


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text())


def save_manifest(manifest: dict) -> None:
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")


def http_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def search_terms(artist: str, title: str) -> list[tuple[str, str]]:
    """(artist, title) pairs to try: `(Feat. ..)` and ` / ..` removed first, then all parentheses."""
    title = re.sub(r"\s*/\s.*$", "", title)
    light = (artist, re.sub(r"\s*\(Feat\.[^)]*\)", "", title, flags=re.I))
    bare = (re.sub(r"\s*\([^)]*\)", "", artist).strip(), re.sub(r"\s*\([^)]*\)", "", title).strip())
    return [light] if light == bare else [light, bare]


def plausible(name: str, title: str, query_title: str) -> bool:
    folded = name.casefold()
    tokens = [t for t in re.split(r"\W+", query_title.casefold()) if len(t) >= 2]
    if not tokens or not any(token in folded for token in tokens):
        return False
    return not any(word in folded and word not in title.casefold() for word in OTHER_VERSIONS)


def itunes_seconds(artist: str, title: str, chapter_title: str) -> float | None:
    """KR storefront first (the spec); it sometimes answers nothing at all, so the US one is the fallback."""
    for country in ("KR", "US"):
        query = urllib.parse.urlencode(
            {"term": f"{artist} {title}", "media": "music", "entity": "song", "limit": 8, "country": country},
            quote_via=urllib.parse.quote_plus,
        )
        rows = http_json(f"https://itunes.apple.com/search?{query}").get("results", [])
        lengths = [
            row["trackTimeMillis"] / 1000
            for row in rows
            if row.get("trackTimeMillis", 0) >= 60_000
            and plausible(row.get("trackName", ""), chapter_title, title)
        ]
        if lengths:
            return min(lengths)
    return None


def musicbrainz_seconds(artist: str, title: str, chapter_title: str) -> float | None:
    query = urllib.parse.urlencode(
        {"query": f'recording:"{title}" AND artist:"{artist}"', "fmt": "json", "limit": 8},
        quote_via=urllib.parse.quote_plus,
    )
    rows = http_json(f"https://musicbrainz.org/ws/2/recording/?{query}").get("recordings", [])
    lengths = [
        row["length"] / 1000
        for row in rows
        if row.get("score") == 100
        and row.get("length", 0) >= 60_000
        and plausible(row.get("title", ""), chapter_title, title)
    ]
    return min(lengths) if lengths else None


class LookupFailed(Exception):
    """A source errored out (not "no match"), so the miss must not be cached."""


def lookup_duration(artist_raw: str, title_raw: str, chapter_title: str) -> float | None:
    for artist, title in search_terms(artist_raw, title_raw):
        for source in (itunes_seconds, musicbrainz_seconds):
            try:
                seconds = source(artist, title, chapter_title)
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
                raise LookupFailed(f"{source.__name__}: {error}") from error
            time.sleep(1.1)  # MusicBrainz allows one request a second; iTunes is happy with it too
            if seconds is not None:
                return seconds
    return None


def fill_durations(manifest: dict, entry: dict, chapters: list[Chapter], rules: WeakLabelRules) -> None:
    """
    Looks up every song chapter's original length once; the manifest caches hits and real misses. A chapter
    that repeats an earlier chapter's artist and title (`... | A/S`, `... | 목 풀린 ver.`) reuses its length.
    """
    song = re.compile(rules.song_pattern)
    known: dict[str, float] = entry["durations"]
    missing: list[str] = entry.setdefault("durationsNotFound", [])

    def parse(title: str) -> tuple[str, str] | None:
        found = song.match(title)
        return (found["artist"].strip(), found["title"].strip()) if found else None

    for chapter in chapters:
        key = parse(chapter.title)
        if key is None or chapter.title in known or chapter.title in missing:
            continue
        same_song = [seconds for title, seconds in known.items() if parse(title) == key]
        try:
            seconds = same_song[0] if same_song else lookup_duration(*key, chapter.title)
        except LookupFailed as error:
            print(f"    lookup failed for {chapter.title!r}: {error}; will retry next run")
            continue
        if seconds is None:
            missing.append(chapter.title)
            print(f"    no length for {chapter.title!r}")
        else:
            known[chapter.title] = seconds
            print(f"    {seconds:6.1f}s  {chapter.title}")
        save_manifest(manifest)  # after every lookup, so a crash never loses the network work


# ---------- chapters and audio ----------


def load_chapters(video_id: str) -> list[Chapter]:
    cache = AUDIO / f"{video_id}.info.json"
    if not cache.exists():
        AUDIO.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "yt_dlp",
                "--dump-single-json",
                "--skip-download",
                f"https://www.youtube.com/watch?v={video_id}",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cache.write_text(result.stdout)
    info = json.loads(cache.read_text())
    return [Chapter(start=c["start_time"], end=c["end_time"], title=c["title"]) for c in info["chapters"]]


def free_bytes() -> int:
    return shutil.disk_usage(ROOT).free


def find_audio(video_id: str) -> Path | None:
    """The downloaded audio (any container) or None. Info, chunk and result files are not audio."""
    found = [p for p in AUDIO.glob(f"{video_id}.*") if p.suffix not in (".json", ".wav", ".part", ".ytdl")]
    return found[0] if found else None


def ensure_audio(video_id: str) -> Path:
    """
    Downloads the best audio stream once and keeps it as it is. Chunks are decoded from it with ffmpeg one at
    a time, so a 2 hour video never needs a 500 MB FLAC copy next to the download (the disk is tight).
    """
    existing = find_audio(video_id)
    if existing:
        return existing
    if free_bytes() < MIN_FREE_BYTES:
        sys.exit(
            f"stop: {free_bytes() // 2**20} MB free, need {MIN_FREE_BYTES // 2**20} MB to download {video_id}"
        )
    AUDIO.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--no-progress",
        "-f",
        "bestaudio",
        "-o",
        str(AUDIO / "%(id)s.%(ext)s"),
    ]
    subprocess.run([*command, f"https://www.youtube.com/watch?v={video_id}"], check=True)
    downloaded = find_audio(video_id)
    if downloaded is None:
        sys.exit(f"yt-dlp left no audio file for {video_id}")
    return downloaded


# ---------- classifiers over 600 s chunks ----------


def chunk_starts(duration: float) -> list[float]:
    return [float(start) for start in range(0, int(duration) + (duration % 1 > 0), CHUNK_SECONDS)]


def write_chunk(source: Path, start: float, target: Path) -> None:
    """Decodes [start, start + 600) of `source` into a 32 kHz mono 16-bit WAV."""
    command = [FFMPEG, "-y", "-v", "error", "-ss", str(start), "-t", str(CHUNK_SECONDS), "-i", str(source)]
    subprocess.run(
        [*command, "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", str(target)], check=True
    )


def spans_to_json(spans: list[SegmentSpan]) -> list[dict]:
    return [s.model_dump(mode="json") for s in spans]


def part_path(video_id: str, kind: str, start: float) -> Path:
    return AUDIO / f"{video_id}.{kind}.{int(start):05d}.json"


def parts_done(video_id: str, starts: list[float]) -> bool:
    return all(part_path(video_id, k, s).exists() for k in ("heuristic", "panns") for s in starts)


def run_heuristic(
    video_id: str, source: Path, chunk_path: Path, starts: list[float]
) -> tuple[list[SegmentSpan], float]:
    """Each chunk is saved as it finishes, so an interrupted run resumes at the next chunk."""
    spans: list[SegmentSpan] = []
    total = 0.0
    for start in starts:
        part = part_path(video_id, "heuristic", start)
        if not part.exists():
            write_chunk(source, start, chunk_path)
            began = time.perf_counter()
            chunk_spans = heuristic_classifier(str(chunk_path))
            seconds = time.perf_counter() - began
            part.write_text(json.dumps({"spans": spans_to_json(chunk_spans), "seconds": seconds}))
            print(f"    heuristic {start:7.0f}s  {seconds:6.1f}s")
        saved = json.loads(part.read_text())
        spans += to_source_spans([SegmentSpan(**s) for s in saved["spans"]], start)
        total += saved["seconds"]
    return spans, total


def run_panns(
    video_id: str, source: Path, chunk_path: Path, starts: list[float]
) -> tuple[np.ndarray, list[str], float]:
    """Per-second max-pooled AudioSet probabilities of the file, the class names and the inference seconds."""
    from panns_inference import (
        SoundEventDetection,
        labels,
    )  # here, because torch is only installed for this run

    detector = None
    pooled: list[np.ndarray] = []
    total = 0.0
    window = PANNS_WINDOW_SECONDS * SAMPLE_RATE
    for start in starts:
        part = part_path(video_id, "panns", start)
        if not part.exists():
            detector = detector or SoundEventDetection(checkpoint_path=None, device="cpu")
            write_chunk(source, start, chunk_path)
            began = time.perf_counter()
            samples, rate = sf.read(chunk_path, dtype="float32")
            assert rate == SAMPLE_RATE
            rows: list[np.ndarray] = []
            for offset in range(0, len(samples), window):
                piece = samples[offset : offset + window]
                seconds = int(np.ceil(len(piece) / SAMPLE_RATE))
                frames = detector.inference(piece[None, :])[0][: seconds * 100]  # (frames, 527), 100 a second
                rows.append(np.maximum.reduceat(frames, np.arange(0, len(frames), 100), axis=0))
            elapsed = time.perf_counter() - began
            part.write_text(json.dumps({"probs": np.concatenate(rows).round(4).tolist(), "seconds": elapsed}))
            print(f"    panns {start:7.0f}s  {elapsed:6.1f}s")
        saved = json.loads(part.read_text())
        pooled.append(np.asarray(saved["probs"], dtype=np.float32))
        total += saved["seconds"]
    return np.concatenate(pooled), list(labels), total


# ---------- metrics, results, decision ----------


def model_result(truth, spans: list[SegmentSpan], seconds: float, duration: float) -> dict:
    return {
        "frame": frame_metrics(truth, spans).model_dump(mode="json"),
        "candidates": candidate_metrics(truth, spans).model_dump(mode="json"),
        "secondsPer600s": seconds / duration * CHUNK_SECONDS,
        "inferenceSeconds": seconds,
        "audioSeconds": duration,
    }


def pooled(results: dict[str, dict[str, dict]]) -> dict[str, dict]:
    """The three videos together, per model: counts are summed, then the rates are taken."""
    out: dict[str, dict] = {}
    for model in {m for per_video in results.values() for m in per_video}:
        parts = [per_video[model] for per_video in results.values() if model in per_video]
        songs = sum(p["candidates"]["songs"] for p in parts)
        hits = sum(p["candidates"]["songs_hit"] for p in parts)
        false = sum(p["candidates"]["false_candidates"] for p in parts)
        talk_hours = sum(p["candidates"]["talk_hours"] for p in parts)
        sung = sum(sum(p["frame"]["confusion"]["singing"].values()) for p in parts)
        predicted = sum(row["singing"] for p in parts for row in p["frame"]["confusion"].values())
        right = sum(p["frame"]["confusion"]["singing"]["singing"] for p in parts)
        out[model] = {
            "songs": songs,
            "songs_hit": hits,
            "recall": hits / songs if songs else None,
            "false_candidates": false,
            "talk_hours": talk_hours,
            "false_per_talk_hour": false / talk_hours if talk_hours else None,
            "singing_precision": right / predicted if predicted else None,
            "singing_recall": right / sung if sung else None,
            "secondsPer600s": sum(p["inferenceSeconds"] for p in parts)
            / sum(p["audioSeconds"] for p in parts)
            * CHUNK_SECONDS,
        }
    return out


def decide(pooled_results: dict[str, dict]) -> dict:
    """R7: among models with <= 1.0 false candidates per talk hour, the best recall; ties go to the faster."""
    eligible = {
        model: r
        for model, r in pooled_results.items()
        if r["false_per_talk_hour"] is not None and r["false_per_talk_hour"] <= 1.0
    }
    if not eligible:
        return {"passed": False, "chosen": None}
    chosen = max(eligible, key=lambda m: (eligible[m]["recall"] or 0.0, -eligible[m]["secondsPer600s"]))
    return {"passed": True, "chosen": chosen, "eligible": sorted(eligible)}


def update_results(video_id: str, per_model: dict[str, dict], thresholds: AudioSetThresholds) -> None:
    data = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    runs: list[dict] = data.setdefault("runs", [])
    key = thresholds.model_dump()
    run = next((r for r in runs if r["thresholds"] == key), None)
    if run is None:
        run = {
            "thresholds": key,
            "heuristicParams": {"flatness_max": 0.2, "harmonic_min": 0.6},
            "results": {},
        }
        runs.append(run)
    run["results"][video_id] = per_model
    run["pooled"] = pooled(run["results"])
    run["decision"] = decide(run["pooled"])
    if (
        key == AudioSetThresholds().model_dump()
    ):  # the top-level entries are always the contract's default run
        data[video_id] = per_model
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def update_holdout(video_id: str, per_model: dict[str, dict]) -> None:
    """The held-out video is reported on its own (specs/018 R8): nothing is tuned or decided on it."""
    data = json.loads(RESULTS.read_text())
    data.setdefault("holdout", {})[video_id] = {
        "mapping": {
            "model": PANNS_MODEL,
            "thresholds": PANNS_THRESHOLDS.model_dump(),
            "smoothSeconds": PANNS_SMOOTH_SECONDS,
            "musicIsSinging": PANNS_MUSIC_IS_SINGING,
        },
        "results": per_model,
    }
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# ---------- supplementary rescoring from cached probabilities (no network, no inference) ----------


def cached_probabilities(video_id: str, starts: list[float]) -> np.ndarray:
    parts = [json.loads(part_path(video_id, "panns", s).read_text()) for s in starts]
    return np.concatenate([np.asarray(part["probs"], dtype=np.float32) for part in parts])


def overlap(start: float, end: float, spans: list) -> float:
    return sum(max(0.0, min(end, s.end) - max(start, s.start)) for s in spans)


def cell_stats(truth: list, candidates: list[SegmentSpan]) -> dict:
    songs = [t for t in truth if t.label == SegmentLabel.SINGING]
    talk = [t for t in truth if t.label == SegmentLabel.TALK]
    hits = sum(overlap(s.start, s.end, candidates) >= (s.end - s.start) / 2 for s in songs)
    false = sum(overlap(c.start, c.end, talk) >= (c.end - c.start) / 2 for c in candidates)
    hours = sum(t.end - t.start for t in talk) / 3600
    return {"songs": len(songs), "songs_hit": hits, "false_candidates": false, "talk_hours": hours}


def rates(stats: dict) -> dict:
    songs, hours = stats["songs"], stats["talk_hours"]
    return stats | {
        "recall": stats["songs_hit"] / songs if songs else None,
        "false_per_talk_hour": stats["false_candidates"] / hours if hours else None,
    }


def load_inputs(manifest: dict, only: str | None = None) -> dict[str, tuple[np.ndarray, list]]:
    """Cached per-second probabilities and weak labels of every video in the manifest that has both."""
    inputs: dict[str, tuple[np.ndarray, list]] = {}
    for entry in manifest["videos"]:
        video_id = entry["videoId"]
        if (only is not None and entry["id"] != only) or entry.get("role") == "holdout":
            continue  # the held-out video must never take part in picking a setting
        starts = chunk_starts(float(entry["durationSeconds"]))
        if not all(part_path(video_id, "panns", s).exists() for s in starts):
            continue
        inputs[video_id] = (
            cached_probabilities(video_id, starts),
            read_labels_csv(LABELS / f"{video_id}.csv"),
        )
    return inputs


def audioset_class_names() -> list[str]:
    """The 527 AudioSet names in model order; the CSV is the file `panns_inference.labels` reads."""
    with (Path.home() / "panns_data" / "class_labels_indices.csv").open(newline="") as file:
        return [row["display_name"] for row in csv.DictReader(file)]


def score_cell(
    inputs: dict[str, tuple[np.ndarray, list]],
    class_names: list[str],
    rule: str,
    thresholds: AudioSetThresholds,
    smooth_seconds: int,
    gap: float,
) -> tuple[dict[str, dict], dict]:
    """One grid cell: the candidates 015 would make from the cached probabilities, per video and pooled."""
    per_video: dict[str, dict] = {}
    for video_id, (probs, truth) in inputs.items():
        frame_labels, confidences = labels_from_audioset(
            probs, class_names, thresholds, smooth_seconds=smooth_seconds
        )
        if rule == "music-present":
            music_on = (SegmentLabel.SINGING, SegmentLabel.HUMMING, SegmentLabel.BGM)
            frame_labels = [SegmentLabel.SINGING if x in music_on else x for x in frame_labels]
        spans = spans_from_frame_labels(
            frame_labels, hop_seconds=1.0, model=PANNS_MODEL, confidences=confidences
        )
        per_video[video_id] = cell_stats(truth, candidate_spans(merge_segments(spans, gap=gap)))
    total = {
        k: sum(v[k] for v in per_video.values())
        for k in ("songs", "songs_hit", "false_candidates", "talk_hours")
    }
    return {v: rates(s) for v, s in per_video.items()}, rates(total)


def rescore(manifest: dict) -> None:
    """
    Two candidate rules over small grids, from the cached per-second probabilities. "singing-only" is what 015
    consumes today. "music-present" folds singing, humming and bgm spans into one label, because PANNs hardly
    reacts to these streamers' singing but its Music class separates music from talk. Chapters labeled bgm are
    not graded either way: they are neither songs nor talk.
    """
    inputs = load_inputs(manifest)
    class_names = audioset_class_names()
    grids = [
        ("singing-only", {"singing": s, "music": 0.5}, gap) for s in (0.05, 0.07) for gap in (2, 10, 20)
    ] + [("music-present", {"singing": 0.3, "music": m}, gap) for m in (0.3, 0.5, 0.7) for gap in (2, 10)]
    cells = []
    for rule, params, gap in grids:
        thresholds = AudioSetThresholds(singing=params["singing"], music=params["music"])
        per_video, total = score_cell(inputs, class_names, rule, thresholds, 1, gap)
        cells.append(
            {
                "rule": rule,
                "singingThreshold": params["singing"],
                "musicThreshold": params["music"],
                "mergeGapSeconds": gap,
                "videos": per_video,
                "pooled": total,
            }
        )
        print(
            f"  {rule:13} sing={params['singing']} music={params['music']} gap={gap:2}: "
            f"recall={total['recall']:.2f} false/h={total['false_per_talk_hour']:.2f}"
        )
    data = json.loads(RESULTS.read_text())
    data["supplementary"] = {
        "note": "offline rescoring of cached PANNs probabilities; not R7 runs (spec 017 R7 amendment)",
        "cells": cells,
    }
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


# specs/018 R1 grid: 2 x 3 x 3 x 3 x 3 = 162 cells; humming 0.3 and music 0.5 stay fixed.
TUNE_RULES: tuple[CandidateRule, ...] = ("singing-only", "music-present")
TUNE_SINGING = (0.03, 0.05, 0.07)
TUNE_SPEECH = (0.1, 0.2, 0.3)
TUNE_SMOOTH_SECONDS = (1, 5, 9)
TUNE_MERGE_GAPS = (2, 5, 10)


def tune(manifest: dict) -> None:
    """Scores the R1 grid on the cached probabilities, lets `choose_setting` pick one, writes `tuning`."""
    inputs = load_inputs(manifest, only=None)
    class_names = audioset_class_names()
    cells: list[dict] = []
    scored: list[TuningCell] = []
    for rule, singing, speech, smooth, gap in itertools.product(
        TUNE_RULES, TUNE_SINGING, TUNE_SPEECH, TUNE_SMOOTH_SECONDS, TUNE_MERGE_GAPS
    ):
        thresholds = AudioSetThresholds(singing=singing, speech=speech)
        per_video, total = score_cell(inputs, class_names, rule, thresholds, smooth, gap)
        cells.append(
            {
                "rule": rule,
                "singing": singing,
                "speech": speech,
                "smoothSeconds": smooth,
                "mergeGapSeconds": gap,
                "videos": per_video,
                "pooled": total,
            }
        )
        scored.append(
            TuningCell(
                rule=rule,
                singing=singing,
                speech=speech,
                smooth_seconds=smooth,
                merge_gap_seconds=gap,
                recall=total["recall"],
                false_per_talk_hour=total["false_per_talk_hour"],
            )
        )
    choice = choose_setting(scored)
    cell = choice.cell
    data = json.loads(RESULTS.read_text())
    data["tuning"] = {
        "note": "R1 grid over cached PANNs probabilities (A, B, C pooled); bgm chapters are not graded",
        "cells": cells,
        "chosen": {
            "rule": cell.rule,
            "singing": cell.singing,
            "speech": cell.speech,
            "smoothSeconds": cell.smooth_seconds,
            "mergeGapSeconds": cell.merge_gap_seconds,
            "recall": cell.recall,
            "false_per_talk_hour": cell.false_per_talk_hour,
        },
        "targetMet": choice.target_met,
    }
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(cells)} cells")
    for rule in TUNE_RULES:
        best = max(
            (c for c in scored if c.rule == rule and (c.false_per_talk_hour or 0) <= 1.0),
            key=lambda c: c.recall or 0,
            default=None,
        )
        print(f"  best within 1.0 false/h for {rule}: {best}")
    print(f"CHOSEN {cell} target_met={choice.target_met}")


# ---------- main ----------


def process(
    manifest: dict, entry: dict, thresholds: AudioSetThresholds, skip_download: bool, keep_audio: bool
) -> None:
    video_id = entry["videoId"]
    print(f"== {entry['id']} {video_id} {entry['title']}")
    rules = WeakLabelRules.model_validate(entry["rules"])
    chapters = load_chapters(video_id)
    fill_durations(manifest, entry, chapters, rules)
    LABELS.mkdir(parents=True, exist_ok=True)
    label_path = LABELS / f"{video_id}.csv"
    write_labels_csv(label_path, weak_labels(chapters, rules, entry["durations"]))
    truth = read_labels_csv(label_path)
    print(f"  {len(truth)} labeled spans -> {label_path.relative_to(ROOT)}")

    duration = float(entry["durationSeconds"])
    starts = chunk_starts(duration)
    source = find_audio(video_id)
    if not parts_done(video_id, starts) and not (skip_download and source):
        source = ensure_audio(video_id)
    chunk_path = AUDIO / f"{video_id}.chunk.wav"
    heuristic_spans, heuristic_seconds = run_heuristic(video_id, source, chunk_path, starts)
    probs, class_names, panns_seconds = run_panns(video_id, source, chunk_path, starts)
    chunk_path.unlink(missing_ok=True)
    if not keep_audio and source:
        source.unlink()  # results are cached per chunk; the audio can be fetched again

    holdout = entry.get("role") == "holdout"
    if holdout:  # the production mapping of specs/018 R3, not the 017 thresholds
        labels, confidences = frame_labels(probs, class_names)
    else:
        labels, confidences = labels_from_audioset(probs, class_names, thresholds)
    panns_spans = spans_from_frame_labels(labels, hop_seconds=1.0, model=PANNS_MODEL, confidences=confidences)
    per_model = {
        HEURISTIC_MODEL: model_result(truth, heuristic_spans, heuristic_seconds, duration),
        PANNS_MODEL: model_result(truth, panns_spans, panns_seconds, duration),
    }
    if holdout:
        update_holdout(video_id, per_model)
    else:
        update_results(video_id, per_model, thresholds)
    for model, result in per_model.items():
        c, f = result["candidates"], result["frame"]
        print(
            f"  {model}: precision={f['singing_precision']} recall={f['singing_recall']} "
            f"candidate recall={c['recall']} false/talk-hour={c['false_per_talk_hour']} "
            f"s/600s={result['secondsPer600s']:.1f}"
        )


def main() -> None:
    defaults = AudioSetThresholds()
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", choices=["A", "B", "C", "D"])
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument(
        "--rescore", action="store_true", help="rescore cached probabilities; no network, no inference"
    )
    parser.add_argument(
        "--tune", action="store_true", help="specs/018 R1: grid over cached probabilities, writes `tuning`"
    )
    parser.add_argument(
        "--keep-audio", action="store_true", help="do not delete the audio after the video is done"
    )
    for name in ("singing", "humming", "music", "speech"):
        parser.add_argument(f"--{name}", type=float, default=getattr(defaults, name))
    args = parser.parse_args()
    thresholds = AudioSetThresholds(
        singing=args.singing, humming=args.humming, music=args.music, speech=args.speech
    )

    manifest = load_manifest()
    if args.rescore:
        rescore(manifest)
        return
    if args.tune:
        tune(manifest)
        return
    for entry in manifest["videos"]:
        if args.video == entry["id"] or (args.video is None and entry.get("role") != "holdout"):
            process(manifest, entry, thresholds, args.skip_download, args.keep_audio)
    save_manifest(manifest)


if __name__ == "__main__":
    main()
