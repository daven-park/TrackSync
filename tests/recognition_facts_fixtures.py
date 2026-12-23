import pytest

from setlister.recognition.runtime import RuntimeReport, RuntimeStatus

pytestmark = pytest.mark.unit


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
