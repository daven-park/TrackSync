from __future__ import annotations

import datetime
import re
from typing import Annotated, Self

from pydantic import UUID4, AfterValidator, BaseModel, ConfigDict, Field, field_validator, model_validator

from setlister.api import email_auth
from setlister.db.models import (
    InquiryKind,
    MonitorStopReason,
    NotificationKind,
    Platform,
    SegmentLabel,
    SourceStatus,
    TrackKind,
    TrackMethod,
)
from setlister.ingest.channel import normalize_channel_url
from setlister.recognition.bundle import SUGGESTION_CONFIDENCE


def _as_utc(value: datetime.datetime) -> datetime.datetime:
    """SQLite hands back naive UTC; label it so it serializes with a `Z` and browsers read it as UTC."""
    return value.replace(tzinfo=value.tzinfo or datetime.UTC)


UtcDateTime = Annotated[datetime.datetime, AfterValidator(_as_utc)]


class JobCreatedOut(BaseModel):
    """Matches the SongTamLa-front REST contract's `{jobId, status}` shape."""

    model_config = ConfigDict(populate_by_name=True)

    job_id: int = Field(alias="jobId")
    status: str


class YoutubeJobIn(BaseModel):
    url: str


class StatusOut(BaseModel):
    status: str


class NotificationOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    kind: NotificationKind
    job_id: int = Field(alias="jobId")
    job_title: str | None = Field(alias="jobTitle")
    created_at: UtcDateTime = Field(alias="createdAt")
    read: bool


class NotificationListOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    unread_count: int = Field(alias="unreadCount")
    items: list[NotificationOut]


class ShareOut(BaseModel):
    token: str | None


class SharedTrackOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    kind: TrackKind
    start_time: float = Field(alias="startTime")
    end_time: float | None = Field(alias="endTime")
    title: str
    artist: str | None
    note: str | None


class SharedTimelineOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source_title: str | None = Field(alias="sourceTitle")
    platform: Platform | None
    channel_name: str | None = Field(alias="channelName")
    duration_seconds: float | None = Field(alias="durationSeconds")
    tracks: list[SharedTrackOut]


class StepOut(BaseModel):
    label: str
    done: bool


class JobProgressOut(BaseModel):
    done: int
    total: int


class JobStatusOut(BaseModel):
    """Matches the SongTamLa-front REST contract's job-status polling shape."""

    model_config = ConfigDict(populate_by_name=True)

    status: str
    progress_text: str = Field(alias="progressText")
    steps: list[StepOut]
    progress: JobProgressOut | None
    updated_at: UtcDateTime = Field(alias="updatedAt")


class JobSummaryOut(BaseModel):
    """One row of `GET /jobs` (specs/010)."""

    model_config = ConfigDict(populate_by_name=True)

    job_id: int = Field(alias="jobId")
    title: str | None
    platform: Platform | None
    thumbnail_url: str | None = Field(alias="thumbnailUrl")
    status: SourceStatus
    progress: JobProgressOut | None
    track_count: int = Field(alias="trackCount")
    duration_seconds: float | None = Field(alias="durationSeconds")
    created_at: UtcDateTime = Field(alias="createdAt")
    updated_at: UtcDateTime = Field(alias="updatedAt")


class JobListOut(BaseModel):
    total: int
    jobs: list[JobSummaryOut]


class UsageOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    month_seconds: float = Field(alias="monthSeconds")


class JobStatsOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    video_count: int = Field(alias="videoCount")
    song_count: int = Field(alias="songCount")
    active_count: int = Field(alias="activeCount")


class SegmentOut(BaseModel):
    """One classified stretch of the video (specs/015). `model` and `chunk_index` stay out of the response."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    start_time: float = Field(alias="startTime")
    end_time: float = Field(alias="endTime")
    label: SegmentLabel
    confidence: float | None


class TrackSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    title: str
    artist: str
    score: float | None = None
    low_confidence: bool = Field(default=False, alias="lowConfidence")

    @model_validator(mode="after")
    def flag_low_confidence(self) -> Self:
        self.low_confidence = self.score is not None and self.score < SUGGESTION_CONFIDENCE
        return self


class ConfirmSongSuggestionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    suggestion_id: UUID4 = Field(alias="suggestionId")


class TrackOut(BaseModel):
    """One tracklist line (specs/012). Build with `TrackOut.model_validate(track_record)`."""

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    start_time: float = Field(alias="startTime")
    end_time: float | None = Field(alias="endTime")
    title: str | None
    artist: str | None
    note: str | None
    confidence: float | None
    kind: TrackKind
    method: TrackMethod
    suggestions: list[TrackSuggestionOut] = Field(
        default_factory=list, exclude_if=lambda choices: not choices
    )


class TimelineOut(BaseModel):
    """Matches the SongTamLa-front REST contract's timeline shape."""

    model_config = ConfigDict(populate_by_name=True)

    segments: list[SegmentOut]
    source_title: str | None = Field(default=None, alias="sourceTitle")
    platform: str | None = None  # "youtube" | "upload"; None for jobs from before specs/005
    source_url: str | None = Field(default=None, alias="sourceUrl")
    thumbnail_url: str | None = Field(default=None, alias="thumbnailUrl")
    channel_name: str | None = Field(default=None, alias="channelName")
    duration_seconds: float | None = Field(default=None, alias="durationSeconds")
    tracks: list[TrackOut]
    loudness: list[int] | None = None


class SongOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    song_id: str
    title: str
    artist: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    email: str
    email_verified: bool = Field(alias="emailVerified")


class InquiryIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=50)
    email: str = Field(max_length=254)
    kind: InquiryKind
    message: str = Field(min_length=1, max_length=2000)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if re.fullmatch(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value) is None:
            raise ValueError("Invalid email address")
        return value


class InquiryCreatedOut(BaseModel):
    id: int


class SignupIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        email = email_auth.normalize_email(value)
        if email_auth.EMAIL_PATTERN.fullmatch(email) is None:
            raise ValueError("Invalid email address")
        return email

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        problem = email_auth.password_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value


class AuthStatusOut(BaseModel):
    status: str


class ForgotIn(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        email = email_auth.normalize_email(value)
        if email_auth.EMAIL_PATTERN.fullmatch(email) is None:
            raise ValueError("Invalid email address")
        return email


class ResetIn(BaseModel):
    token: str
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        problem = email_auth.password_problem(value)
        if problem is not None:
            raise ValueError(problem)
        return value


class SettingsIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    youtube_channel_url: str | None = Field(alias="youtubeChannelUrl")

    @field_validator("youtube_channel_url")
    @classmethod
    def validate_channel_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = normalize_channel_url(value)
        if normalized is None:
            raise ValueError("invalid YouTube channel URL")
        return normalized


class SettingsOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    youtube_channel_url: str | None = Field(alias="youtubeChannelUrl")


class ChannelVideoOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    video_id: str = Field(alias="videoId")
    title: str | None
    url: str
    thumbnail_url: str | None = Field(alias="thumbnailUrl")
    duration_seconds: float | None = Field(alias="durationSeconds")


class RecentLivesOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    channel_set: bool = Field(alias="channelSet")
    items: list[ChannelVideoOut]


class MonitorStartIn(BaseModel):
    url: str
    consent: bool = Field(default=False, strict=True)


class MonitorOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    job_id: int = Field(alias="jobId")
    url: str
    title: str | None
    channel_name: str | None = Field(alias="channelName")
    thumbnail_url: str | None = Field(alias="thumbnailUrl")
    status: SourceStatus
    started_at: UtcDateTime = Field(alias="startedAt")
    ended_at: UtcDateTime | None = Field(alias="endedAt")
    stop_reason: MonitorStopReason | None = Field(alias="stopReason")
    detected_segments: int = Field(alias="detectedSegments")
    last_detected_seconds: float | None = Field(alias="lastDetectedSeconds")
    max_seconds: int = Field(alias="maxSeconds")


class MonitorListOut(BaseModel):
    items: list[MonitorOut]
