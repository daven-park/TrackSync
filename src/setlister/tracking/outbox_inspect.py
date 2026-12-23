import re
import sqlite3
from pathlib import Path
from urllib.parse import quote

INSPECT_BUSY_TIMEOUT_SECONDS = 2.0


class OutboxUnavailableError(Exception):
    """The outbox could not be opened read-only; the message never carries the path."""


def outbox_read_only_uri(path: Path) -> str:
    posix = path.as_posix()
    if not re.match("/", posix):
        posix = "/" + posix
    return "file:" + quote(posix, safe="/:") + "?mode=ro"


def open_outbox_read_only(path: Path) -> sqlite3.Connection:
    message = "tracking outbox is unavailable"
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise OutboxUnavailableError(message) from None
    except (OSError, ValueError):
        raise OutboxUnavailableError(message) from None

    db = None
    try:
        db = sqlite3.connect(
            outbox_read_only_uri(resolved),
            uri=True,
            isolation_level=None,
            timeout=INSPECT_BUSY_TIMEOUT_SECONDS,
        )
        db.execute("PRAGMA query_only=ON")
        db.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error:
        if db is not None:
            db.close()
        raise OutboxUnavailableError(message) from None
    return db
