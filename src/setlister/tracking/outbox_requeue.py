import argparse
import re
import sqlite3
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated, NoReturn
from urllib.parse import quote

from pydantic import AfterValidator, BaseModel, ConfigDict

REQUEUE_BUSY_TIMEOUT_SECONDS = 2.0
ANALYSIS_KEY_PATTERN = re.compile(r"[0-9a-f]{32}")


class RequeueRefusal(StrEnum):
    USAGE = "usage"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    PATH_REFUSED = "path_refused"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    INVALID_STORED_DATA = "invalid_stored_data"
    NOT_FOUND = "not_found"
    NOT_STOPPED = "not_stopped"
    REASON_NOT_ALLOWED = "reason_not_allowed"
    IDENTITY_UNCONFIRMED = "identity_unconfirmed"
    SPOOL_PRESENT = "spool_present"
    BACKUP_FAILED = "backup_failed"
    OUTBOX_BUSY = "outbox_busy"
    STALE_STATE = "stale_state"


class RequeueRefused(Exception):
    def __init__(self, reason: RequeueRefusal, *, backup_name: str | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.backup_name = backup_name


def _validate_key(key: str) -> str:
    if not ANALYSIS_KEY_PATTERN.fullmatch(key):
        raise RequeueRefused(RequeueRefusal.USAGE)
    return key


AnalysisKey = Annotated[str, AfterValidator(_validate_key)]


class RequeueArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    outbox: Path
    analysis_key: AnalysisKey


class _RequeueParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise RequeueRefused(RequeueRefusal.USAGE)


def parse_requeue_args(argv: Sequence[str]) -> RequeueArgs:
    parser = _RequeueParser(prog="outbox_requeue", add_help=False, allow_abbrev=False)
    parser.add_argument("--outbox", action="append", default=[])
    parser.add_argument("--key", action="append", default=[])
    parser.add_argument("--confirm", action="count", default=0)
    args = parser.parse_args(argv)
    if len(args.outbox) != 1 or len(args.key) != 1 or args.confirm != 1:
        raise RequeueRefused(RequeueRefusal.USAGE)
    raw: str = args.outbox[0]
    if not raw or raw.startswith(("sqlite:", "file:")) or "://" in raw:
        raise RequeueRefused(RequeueRefusal.USAGE)
    return RequeueArgs(outbox=Path(raw), analysis_key=args.key[0])


def outbox_read_write_uri(path: Path) -> str:
    posix = path.as_posix()
    if not re.match("/", posix):
        posix = "/" + posix
    return "file:" + quote(posix, safe="/:") + "?mode=rw"


def check_outbox_path(path: Path) -> Path:
    try:
        if path.is_symlink():
            raise RequeueRefused(RequeueRefusal.PATH_REFUSED)
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE)
        if resolved.stat().st_nlink != 1:
            raise RequeueRefused(RequeueRefusal.PATH_REFUSED)
        return resolved
    except (OSError, ValueError):
        raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE) from None


def open_outbox_read_write(path: Path) -> sqlite3.Connection:
    db = None
    try:
        db = sqlite3.connect(
            outbox_read_write_uri(path), uri=True, isolation_level=None, timeout=REQUEUE_BUSY_TIMEOUT_SECONDS
        )
        db.execute("PRAGMA synchronous=FULL")
        db.execute("SELECT count(*) FROM sqlite_master")
        return db
    except sqlite3.Error:
        if db is not None:
            db.close()
        raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE) from None
