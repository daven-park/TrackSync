from __future__ import annotations

import logging
import os

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from setlister.api.mailer import send_mail
from setlister.api.schemas import InquiryCreatedOut, InquiryIn
from setlister.db.database import get_db
from setlister.db.models import InquiryRecord

router = APIRouter(prefix="/inquiries", tags=["inquiries"])
logger = logging.getLogger(__name__)


@router.post("", status_code=201, response_model=InquiryCreatedOut)
def create_inquiry(body: InquiryIn, db: Session = Depends(get_db)) -> InquiryCreatedOut:
    inquiry = InquiryRecord(name=body.name, email=body.email, kind=body.kind, message=body.message)
    db.add(inquiry)
    db.commit()
    db.refresh(inquiry)
    operator = os.environ.get("SETLISTER_OPERATOR_EMAIL")
    if operator:
        try:
            send_mail(
                operator,
                f"[TrackSync 문의] {body.kind} · {body.name}",
                f"보낸 사람: {body.name} <{body.email}>\n종류: {body.kind}\n\n{body.message}\n",
            )
        except Exception:
            logger.warning("failed to send inquiry notification")
    return InquiryCreatedOut(id=inquiry.id)
