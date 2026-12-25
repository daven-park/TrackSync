import multiprocessing
import os
import threading
import time
from pathlib import Path

import pytest

from setlister.catalog.models import Song
from setlister.recognition.candidates import RankedSong, RecognitionMode, SongRanker
from setlister.recognition.isolation import IsolatedRankerError, IsolatedSongRanker, IsolationLimits
from setlister.recognition.runtime import RecognitionRuntime, RecognitionTimeout, RuntimeConfig, RuntimeStatus

pytestmark = pytest.mark.e2e

LIMITS = IsolationLimits(load_timeout_seconds=30, inference_timeout_seconds=0.5, shutdown_grace_seconds=0.5)
SONG = Song(song_id="s1", title="t", artist="a")
AUDIO = Path("sample.wav")


class Echo:
    model = "fixture@100"

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        return [RankedSong(song=SONG, score=start)] if audio == AUDIO else []


class BlockedRank(Echo):
    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        threading.Event().wait()
        return []


class CrashOnRank(Echo):
    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        os._exit(3)


def load_echo(bundle: Path) -> SongRanker:
    return Echo()


def load_blocked_rank(bundle: Path) -> SongRanker:
    return BlockedRank()


def load_blocked_load(bundle: Path) -> SongRanker:
    threading.Event().wait()
    return Echo()


def load_crash_on_rank(bundle: Path) -> SongRanker:
    return CrashOnRank()


def verify_empty_bundle(bundle: Path) -> None:
    pass


def assert_reaped(isolated: IsolatedSongRanker) -> None:
    assert not isolated.alive
    assert multiprocessing.active_children() == []


def test_spawned_child_round_trips(tmp_path: Path) -> None:
    isolated = IsolatedSongRanker(load_echo, LIMITS)
    try:
        isolated.start(tmp_path)
        assert isolated.model == "fixture@100"
        assert isolated.rank(AUDIO, 0.75) == [RankedSong(song=SONG, score=0.75)]
    finally:
        isolated.close()
        assert_reaped(isolated)


def test_blocked_inference_is_killed_within_bound(tmp_path: Path) -> None:
    isolated = IsolatedSongRanker(load_blocked_rank, LIMITS)
    try:
        isolated.start(tmp_path)
        started = time.monotonic()
        with pytest.raises(RecognitionTimeout):
            isolated.rank(AUDIO, 0.75)
        assert time.monotonic() - started <= 0.5 + 3 * 0.5 + 2
        assert_reaped(isolated)
    finally:
        isolated.close()
        assert_reaped(isolated)


def test_blocked_load_is_killed_within_bound(tmp_path: Path) -> None:
    limits = LIMITS.model_copy(update={"load_timeout_seconds": 5.0})
    isolated = IsolatedSongRanker(load_blocked_load, limits)
    try:
        started = time.monotonic()
        with pytest.raises(RecognitionTimeout):
            isolated.start(tmp_path)
        assert time.monotonic() - started <= 5 + 3 * 0.5 + 2
        assert_reaped(isolated)
    finally:
        isolated.close()
        assert_reaped(isolated)


def test_crashed_child_is_reported_and_reaped(tmp_path: Path) -> None:
    isolated = IsolatedSongRanker(load_crash_on_rank, LIMITS)
    try:
        isolated.start(tmp_path)
        with pytest.raises(IsolatedRankerError, match="^child_lost$"):
            isolated.rank(AUDIO, 0.75)
        assert_reaped(isolated)
        with pytest.raises(IsolatedRankerError, match="^closed$"):
            isolated.rank(AUDIO, 0.75)
    finally:
        isolated.close()
        assert_reaped(isolated)


def test_runtime_times_out_and_reaps_child(tmp_path: Path) -> None:
    isolated = IsolatedSongRanker(load_blocked_rank, LIMITS)
    runtime = RecognitionRuntime(
        RuntimeConfig(
            mode=RecognitionMode.SUGGEST,
            bundle=tmp_path,
            checkpoint_rights_confirmed=True,
            catalog_rights_confirmed=True,
            window_timeout_seconds=5,
        ),
        verify=verify_empty_bundle,
        load=isolated.start,
        release=isolated.close,
    )
    try:
        ranker, policy = runtime.prepare()
        assert policy.mode is RecognitionMode.SUGGEST
        assert ranker is not None
        with pytest.raises(RecognitionTimeout):
            ranker.rank(AUDIO, 0.75)
        assert runtime.status is RuntimeStatus.TIMED_OUT
        assert_reaped(isolated)
        subsequent = runtime.prepare()
        assert subsequent.ranker is None
        assert subsequent.policy.mode is RecognitionMode.OFF
    finally:
        runtime.close()
        isolated.close()
        assert_reaped(isolated)
