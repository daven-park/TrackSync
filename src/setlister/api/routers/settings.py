from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import ChannelVideoOut, RecentLivesOut, SettingsIn, SettingsOut
from setlister.db.database import get_db
from setlister.db.models import UserRecord, UserSettingsRecord
from setlister.ingest.channel import ChannelReadError, recent_streams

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


@router.get("/recent-lives", response_model=RecentLivesOut)
def get_recent_lives(
    user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> RecentLivesOut:
    settings = db.get(UserSettingsRecord, user.id)
    if settings is None or settings.youtube_channel_url is None:
        return RecentLivesOut(channelSet=False, items=[])
    try:
        videos = recent_streams(settings.youtube_channel_url)
    except ChannelReadError as exc:
        raise HTTPException(status_code=502, detail="could not read the channel") from exc
    return RecentLivesOut(channelSet=True, items=[ChannelVideoOut.model_validate(video) for video in videos])
