"""The one place that decides whether a job belongs to the caller (specs/025)."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.db.database import get_db
from setlister.db.models import SourceRecord, UserRecord


def owned_source(missing_detail: str) -> Callable[[int, UserRecord, Session], SourceRecord]:
    """
    Dependency for routes whose path has `{job_id}`. A missing job and someone else's job are
    both a 404 with `missing_detail`, so the answer never says whether the id exists.
    `get_current_user` is resolved first, which keeps 401 ahead of the ownership check.
    """

    def dependency(
        job_id: int,
        user: UserRecord = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> SourceRecord:
        source = db.get(SourceRecord, job_id)
        if source is None or source.user_id != user.id:
            raise HTTPException(status_code=404, detail=missing_detail)
        return source

    return dependency


owned_job = owned_source("no job with that id")
owned_video = owned_source("no video with that id")
