from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.ownership import owned_job
from setlister.api.schemas import ShareOut
from setlister.db.database import get_db
from setlister.db.models import ShareLinkRecord, SourceRecord

router = APIRouter(tags=["shares"])


@router.get("/jobs/{job_id}/share", response_model=ShareOut)
def get_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> ShareOut:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    return ShareOut(token=share.token if share is not None else None)


@router.post("/jobs/{job_id}/share", response_model=ShareOut)
def create_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> ShareOut:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    if share is None:
        share = ShareLinkRecord(source_id=source.id, token=secrets.token_urlsafe(24))
        db.add(share)
        db.commit()
    return ShareOut(token=share.token)


@router.delete("/jobs/{job_id}/share", status_code=204)
def delete_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> Response:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    if share is not None:
        db.delete(share)
        db.commit()
    return Response(status_code=204)
