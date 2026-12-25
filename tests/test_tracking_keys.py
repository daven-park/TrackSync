import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone

import pytest

from setlister.tracking.keys import AnalysisKeyError, analysis_key

pytestmark = pytest.mark.unit


def test_analysis_key_is_stable_and_salted() -> None:
    salt = b"x" * 32
    created_at = datetime(2026, 12, 22)
    same_instant = datetime(2026, 12, 22, 9, tzinfo=timezone(timedelta(hours=9)))
    expected = hmac.new(salt, b"source:1:2026-12-22T00:00:00.000000+00:00", hashlib.sha256).hexdigest()[:32]

    key = analysis_key(salt, 1, created_at)

    assert key == expected
    assert re.fullmatch("[0-9a-f]{32}", key)
    assert analysis_key(salt, 1, created_at) == key
    assert analysis_key(salt, 1, same_instant) == key
    assert analysis_key(b"y" * 32, 1, created_at) != key
    assert analysis_key(salt, 2, created_at) != key
    assert analysis_key(salt, 1, datetime(2026, 12, 22, 0, 0, 0, 1)) != key


@pytest.mark.parametrize(
    ("salt", "source_id", "expected_message"),
    [
        pytest.param(b"x" * 31, 1, "analysis key salt must be at least 32 bytes", id="short-salt"),
        pytest.param(b"x" * 32, 0, "analysis key source id must be a positive integer", id="zero-id"),
        pytest.param(b"x" * 32, -1, "analysis key source id must be a positive integer", id="negative-id"),
        pytest.param(b"x" * 32, True, "analysis key source id must be a positive integer", id="boolean-id"),
    ],
)
def test_analysis_key_rejects_bad_inputs_without_echoing_them(
    salt: bytes, source_id: int, expected_message: str
) -> None:
    with pytest.raises(AnalysisKeyError) as caught:
        analysis_key(salt, source_id, datetime(2026, 12, 22))

    assert str(caught.value) == expected_message
    assert "x" * 31 not in str(caught.value)
