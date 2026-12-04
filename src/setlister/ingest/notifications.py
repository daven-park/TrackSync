from __future__ import annotations

from sqlalchemy.orm import Session

from setlister.db.models import NotificationKind, NotificationRecord, SourceRecord, SourceStatus

KIND_FOR_STATUS = {
    SourceStatus.DONE: NotificationKind.JOB_DONE,
    SourceStatus.PARTIAL: NotificationKind.JOB_PARTIAL,
    SourceStatus.FAILED: NotificationKind.JOB_FAILED,
}


def notify_job_finished(session: Session, source: SourceRecord) -> None:
    """Add (not commit) the owner's notice for a source that just reached a terminal status (specs/083)."""
    kind = KIND_FOR_STATUS.get(source.status)
    if kind is not None:
        session.add(NotificationRecord(user_id=source.user_id, source_id=source.id, kind=kind))
