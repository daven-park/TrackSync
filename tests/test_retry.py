from unittest.mock import patch

import pytest

from setlister.ingest.retry import TransientError, retry_with_backoff

pytestmark = pytest.mark.unit


def test_retry_with_backoff_succeeds_after_transient_failures():
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) < 3:
            raise TransientError("temporary")
        return "ok"

    result = retry_with_backoff(flaky, max_attempts=5)

    assert result == "ok"
    assert len(attempts) == 3


def test_retry_with_backoff_raises_after_exhausting_attempts():
    def always_fails():
        raise TransientError("still broken")

    with pytest.raises(TransientError, match="still broken"):
        retry_with_backoff(always_fails, max_attempts=3)


def test_retry_with_backoff_does_not_retry_non_retryable_exceptions():
    calls = []

    def permanently_broken():
        calls.append(1)
        raise ValueError("corrupt file")

    with pytest.raises(ValueError, match="corrupt file"):
        retry_with_backoff(permanently_broken, max_attempts=5, retryable_exceptions=(TransientError,))

    assert len(calls) == 1


def test_retry_with_backoff_sleeps_between_retries():
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) < 2:
            raise TransientError("temporary")
        return "ok"

    with patch("time.sleep") as mock_sleep:
        result = retry_with_backoff(flaky, max_attempts=3, backoff_seconds=0.5)

    assert result == "ok"
    mock_sleep.assert_called_once_with(0.5)
