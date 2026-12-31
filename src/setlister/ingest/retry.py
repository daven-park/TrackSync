"""
Retry policy (specs/001 ING-8): retry transient failures a limited number
of times -- a network blip may not recur. Exceptions that won't fix
themselves on retry (a corrupt file, an unsupported codec) should not be
`TransientError` in the first place, so they propagate immediately instead
of wasting attempts (see CONTRIBUTING.md's error message convention).
"""

from __future__ import annotations

import time
from collections.abc import Callable


class TransientError(Exception):
    """A failure worth retrying -- the same input may succeed on a later attempt."""


def retry_with_backoff[T](
    func: Callable[[], T],
    *,
    max_attempts: int = 3,
    retryable_exceptions: tuple[type[Exception], ...] = (TransientError,),
    backoff_seconds: float = 0,
    on_retry: Callable[[int, Exception], None] | None = None,
) -> T:
    for attempt in range(1, max_attempts + 1):
        try:
            return func()
        except retryable_exceptions as error:
            if attempt == max_attempts:
                raise
            if on_retry is not None:
                on_retry(attempt + 1, error)
            if backoff_seconds:
                time.sleep(backoff_seconds)
    raise AssertionError(  # pragma: no cover -- max_attempts >= 1 guarantees a return/raise above
        "unreachable: max_attempts >= 1 guarantees a return or raise above"
    )
