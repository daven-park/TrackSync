from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import NotificationListOut, NotificationOut
from setlister.db.database import get_db
from setlister.db.models import NotificationRecord, SourceRecord, UserRecord

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=NotificationListOut)
def list_notifications(
    user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> NotificationListOut:
    unread = db.scalar(
        select(func.count())
        .select_from(NotificationRecord)
        .where(NotificationRecord.user_id == user.id, NotificationRecord.read_at.is_(None))
    )
    rows = db.execute(
        select(NotificationRecord, SourceRecord.title)
        .join(SourceRecord, SourceRecord.id == NotificationRecord.source_id)
        .where(NotificationRecord.user_id == user.id)
        .order_by(NotificationRecord.created_at.desc(), NotificationRecord.id.desc())
        .limit(20)
    )
    return NotificationListOut(
        unreadCount=unread or 0,
        items=[
            NotificationOut(
                id=notice.id,
                kind=notice.kind,
                jobId=notice.source_id,
                jobTitle=title,
                createdAt=notice.created_at,
                read=notice.read_at is not None,
            )
            for notice, title in rows
        ],
    )


@router.post("/read-all", status_code=204)
def read_all_notifications(
    user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    db.execute(
        update(NotificationRecord)
        .where(NotificationRecord.user_id == user.id, NotificationRecord.read_at.is_(None))
        .values(read_at=datetime.datetime.now(datetime.UTC))
    )
    db.commit()
    return Response(status_code=204)
