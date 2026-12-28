"""Opt-in song suggestions using the verified local research bundle."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from setlister.recognition.bundle import verify_named_bundle
from setlister.recognition.candidates import RecognitionMode, SongRanker
from setlister.recognition.isolation import ChildStarter, IsolatedSongRanker, spawn_child
from setlister.recognition.runtime import RecognitionRuntime, RuntimeConfig

MODE_ENV = "SETLISTER_RECOGNITION_MODE"
BUNDLE_ENV = "SETLISTER_RECOGNITION_BUNDLE"
CHECKPOINT_RIGHTS_ENV = "SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS"
CATALOG_RIGHTS_ENV = "SETLISTER_RECOGNITION_CATALOG_RIGHTS"


def load_bundle_ranker(bundle: Path) -> SongRanker:
    from setlister.recognition.clews import load_suggest_ranker

    return load_suggest_ranker(bundle)


def open_song_recognition(
    environ: Mapping[str, str], *, start_child: ChildStarter = spawn_child
) -> RecognitionRuntime | None:
    value = environ.get(MODE_ENV, "off")
    if value == "off":
        return None
    if value != "suggest":
        raise ValueError(f"{MODE_ENV} must be 'off' or 'suggest', got {value!r}")
    bundle = environ.get(BUNDLE_ENV)
    config = RuntimeConfig(
        mode=RecognitionMode.SUGGEST,
        bundle=Path(bundle) if bundle else None,
        checkpoint_rights_confirmed=environ.get(CHECKPOINT_RIGHTS_ENV) == "true",
        catalog_rights_confirmed=environ.get(CATALOG_RIGHTS_ENV) == "true",
    )
    isolated = IsolatedSongRanker(load_bundle_ranker, start_child=start_child)
    return RecognitionRuntime(config, verify=verify_named_bundle, load=isolated.start, release=isolated.close)
