from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import SettingsIn, SettingsOut
from setlister.db.database import get_db
from setlister.db.models import UserRecord, UserSettingsRecord

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def get_settings(user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)) -> SettingsOut:
    settings = db.get(UserSettingsRecord, user.id)
    return SettingsOut(youtubeChannelUrl=settings.youtube_channel_url if settings is not None else None)


@router.put("", response_model=SettingsOut)
def save_settings(
    body: SettingsIn, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> SettingsOut:
    settings = db.merge(UserSettingsRecord(user_id=user.id, youtube_channel_url=body.youtube_channel_url))
    db.commit()
    return SettingsOut(youtubeChannelUrl=settings.youtube_channel_url)
