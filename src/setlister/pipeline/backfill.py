import sqlite3
from pathlib import Path
from urllib.parse import quote

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

READ_BUSY_TIMEOUT_SECONDS = 2.0


class DatabaseUnavailableError(Exception):
    """The app database could not be opened read-only; the message never carries the path."""


def read_only_uri(path: Path) -> str:
    posix = path.as_posix()
    if not posix.startswith("/"):
        posix = "/" + posix
    return "file:" + quote(posix, safe="/:") + "?mode=ro"


def open_read_only(path: Path) -> Engine:
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise DatabaseUnavailableError("database is unavailable")
    except (OSError, ValueError):
        raise DatabaseUnavailableError("database is unavailable") from None

    def creator() -> sqlite3.Connection:
        db = sqlite3.connect(
            read_only_uri(resolved), uri=True, isolation_level=None, timeout=READ_BUSY_TIMEOUT_SECONDS
        )
        db.execute("PRAGMA query_only=ON")
        return db

    def begin(conn: Connection) -> None:
        conn.exec_driver_sql("BEGIN")

    engine = create_engine("sqlite://", creator=creator, poolclass=NullPool)
    event.listen(engine, "begin", begin)
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT count(*) FROM sqlite_master")
    except (SQLAlchemyError, sqlite3.Error):
        engine.dispose()
        raise DatabaseUnavailableError("database is unavailable") from None
    return engine
