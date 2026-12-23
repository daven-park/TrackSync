import argparse
import os
import sqlite3
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NoReturn, TextIO
from urllib.parse import quote

from pydantic import ValidationError
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from setlister.pipeline.analysis_snapshot import read_analysis_snapshot
from setlister.pipeline.backfill_plan import (
    BackfillRefusal,
    BackfillRefused,
    backfill_plan,
    render_dry_run,
    render_refusal,
)
from setlister.tracking.config import TrackingConfigError, load_tracking_config
from setlister.tracking.keys import analysis_key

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


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise BackfillRefused(BackfillRefusal.USAGE)


EXIT_CODES: dict[BackfillRefusal | None, int] = {
    None: 0,  # ready
    BackfillRefusal.NOT_TERMINAL: 2,
    BackfillRefusal.CLASSIFIER_UNDETERMINED: 3,
    BackfillRefusal.UNMERGED_SEGMENTS: 4,
    BackfillRefusal.INVALID_STORED_DATA: 5,
    BackfillRefusal.DATABASE_UNAVAILABLE: 6,
    BackfillRefusal.TRACKING_DISABLED: 7,
    BackfillRefusal.TRACKING_CONFIG_INVALID: 7,
    BackfillRefusal.CLOCK_BEFORE_TERMINAL: 8,
    BackfillRefusal.REGISTRATION_NOT_ENABLED: 10,
    BackfillRefusal.USAGE: 64,
}


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    now_ms: Callable[[], int] | None = None,
    stdout: TextIO | None = None,
) -> int:
    output = stdout if stdout is not None else sys.stdout
    parser = _Parser(add_help=False, allow_abbrev=False)
    parser.add_argument("--source-id", type=int, required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--dry-run", action="store_true")
    try:
        args = parser.parse_args(argv)
        source_id: int = args.source_id
        database: str = args.database
        if (
            source_id < 1
            or source_id > 9223372036854775807
            or database.startswith(("sqlite:", "file:"))
            or "://" in database
        ):
            raise BackfillRefused(BackfillRefusal.USAGE)
        if not args.dry_run:
            raise BackfillRefused(BackfillRefusal.REGISTRATION_NOT_ENABLED)

        try:
            config = load_tracking_config(environ if environ is not None else os.environ)
        except TrackingConfigError:
            raise BackfillRefused(BackfillRefusal.TRACKING_CONFIG_INVALID) from None
        if config is None:
            raise BackfillRefused(BackfillRefusal.TRACKING_DISABLED)

        try:
            engine = open_read_only(Path(database))
        except DatabaseUnavailableError:
            raise BackfillRefused(BackfillRefusal.DATABASE_UNAVAILABLE) from None
        try:
            registered_ms = now_ms() if now_ms is not None else time.time_ns() // 1_000_000
            try:
                with sessionmaker(bind=engine, autoflush=False)() as session:
                    snapshot = read_analysis_snapshot(session, source_id)
            except SQLAlchemyError:
                raise BackfillRefused(BackfillRefusal.DATABASE_UNAVAILABLE) from None
            except ValidationError:
                raise BackfillRefused(BackfillRefusal.INVALID_STORED_DATA) from None
            if snapshot is None:
                raise BackfillRefused(BackfillRefusal.NOT_TERMINAL)

            key = analysis_key(config.salt, source_id, snapshot.created_at)
            plan = backfill_plan(snapshot, analysis_key=key, registered_ms=registered_ms)
            output.write(render_dry_run(plan).decode("ascii"))
            return EXIT_CODES[None]
        finally:
            engine.dispose()
    except BackfillRefused as exc:
        output.write(render_refusal(exc.reason).decode("ascii"))
        return EXIT_CODES[exc.reason]


if __name__ == "__main__":
    raise SystemExit(main())
