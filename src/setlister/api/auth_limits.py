"""Single-worker proxy deployment. Only the ASGI server interprets forwarded headers."""

from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

MAX_KEYS = 10000
_counts: dict[tuple[str, str], int] = {}
_window = -1
_lock = Lock()


def limit_auth(request: Request) -> None:
    global _window
    route = request.scope["route"].name
    key = (request.client.host if request.client else "unknown", route)
    with _lock:
        now = monotonic()
        window = int(now // 60)
        if window != _window:
            _counts.clear()
            _window = window
        count = _counts.get(key, 0)
        if count >= (10 if route in {"login", "reset_password"} else 5) or (
            count == 0 and len(_counts) >= MAX_KEYS
        ):
            raise HTTPException(429, "too many requests", headers={"Retry-After": str(ceil(60 - now % 60))})
        _counts[key] = count + 1
