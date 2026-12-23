import pytest

from setlister.recognition.candidates import RecognitionMode, RecognitionStats, SkipReason
from setlister.recognition.runtime import RuntimeReport, RuntimeStatus

pytestmark = pytest.mark.unit

CATALOG = "cd" * 32


def reports() -> dict[RuntimeStatus, RuntimeReport]:
    rows: list[tuple[RuntimeStatus, str | None, float | None, int | None, str | None]] = [
        (RuntimeStatus.OFF, None, None, None, None),
        (RuntimeStatus.RIGHTS_UNCONFIRMED, None, None, None, None),
        (RuntimeStatus.BUNDLE_MISSING, None, None, None, None),
        (RuntimeStatus.PENDING, None, None, None, None),
        (RuntimeStatus.BUNDLE_INVALID, None, 0.5, None, "ValueError"),
        (RuntimeStatus.LOAD_FAILED, None, 1.5, None, "IsolatedRankerError"),
        (RuntimeStatus.READY, "clews_raw@045", 4.0, 1073741824, None),
        (RuntimeStatus.TIMED_OUT, "clews_raw@045", 4.0, 1073741824, None),
    ]
    return {
        status: RuntimeReport(
            status=status,
            model=model,
            load_seconds=seconds,
            memory_bytes_after_load=memory,
            failure=failure,
        )
        for status, model, seconds, memory, failure in rows
    }


def off_stats(candidates: int = 2) -> RecognitionStats:
    return RecognitionStats(
        mode=RecognitionMode.OFF,
        model=None,
        top_k=3,
        candidates=candidates,
        ranked=0,
        skipped={},
        suggestions_saved=0,
        window_seconds=None,
    )


def suggest_stats(
    candidates: int,
    ranked: int,
    skipped: tuple[int, int, int],
    saved: int,
    windows: tuple[float, ...],
) -> RecognitionStats:
    counts = dict.fromkeys(SkipReason, 0)
    counts[SkipReason.NO_WINDOW], counts[SkipReason.EMPTY], counts[SkipReason.FAILED] = skipped
    return RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model="clews_raw@045",
        top_k=3,
        candidates=candidates,
        ranked=ranked,
        skipped=counts,
        suggestions_saved=saved,
        window_seconds=list(windows),
    )


def live_full_stats() -> RecognitionStats:
    return suggest_stats(2, 1, (0, 1, 0), 3, (1.0, 3.0))
