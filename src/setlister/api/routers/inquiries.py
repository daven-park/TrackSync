from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from setlister.api.schemas import InquiryCreatedOut, InquiryIn
from setlister.db.database import get_db
from setlister.db.models import InquiryRecord

router = APIRouter(prefix="/inquiries", tags=["inquiries"])


@router.post("", status_code=201, response_model=InquiryCreatedOut)
def create_inquiry(body: InquiryIn, db: Session = Depends(get_db)) -> InquiryCreatedOut:
    inquiry = InquiryRecord(name=body.name, email=body.email, kind=body.kind, message=body.message)
    db.add(inquiry)
    db.commit()
    db.refresh(inquiry)
    return InquiryCreatedOut(id=inquiry.id)
