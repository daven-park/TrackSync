"""Derive pseudonymous identifiers for tracked analyses."""

import hashlib
import hmac
from datetime import UTC, datetime

ANALYSIS_KEY_LENGTH = 32


class AnalysisKeyError(ValueError):
    """An analysis key input did not meet the contract."""


def analysis_key(salt: bytes, source_id: int, created_at: datetime) -> str:
    if len(salt) < 32:
        raise AnalysisKeyError("analysis key salt must be at least 32 bytes")
    if isinstance(source_id, bool) or source_id < 1:
        raise AnalysisKeyError("analysis key source id must be a positive integer")

    if created_at.utcoffset() is None:
        utc_time = created_at.replace(tzinfo=UTC)
    else:
        utc_time = created_at.astimezone(UTC)

    instant = utc_time.isoformat(timespec="microseconds")
    message = f"source:{source_id}:{instant}".encode()
    return hmac.new(salt, message, hashlib.sha256).hexdigest()[:ANALYSIS_KEY_LENGTH]
