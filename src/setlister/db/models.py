from __future__ import annotations

import datetime
from enum import StrEnum

from pydantic import JsonValue
from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from setlister.db.database import Base


class SourceStatus(StrEnum):
    """Source.status -- see docs/erd.md for the transition order."""

    RECORDING = "recording"  # 087: a live monitor is still recording -- never in _PIPELINE_STAGES
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    EXTRACTING_AUDIO = "extracting_audio"
    SEGMENTING = "segmenting"
    DONE = "done"
    PARTIAL = "partial"
    FAILED = "failed"


class NotificationKind(StrEnum):
    STREAM_SONG = "stream_song"  # 087
    JOB_DONE = "job_done"
    JOB_PARTIAL = "job_partial"
    JOB_FAILED = "job_failed"


class MonitorStopReason(StrEnum):
    ENDED = "ended"
    STOPPED = "stopped"
    LIMIT = "limit"
    INTERRUPTED = "interrupted"


class InquiryKind(StrEnum):
    STUDIO = "studio"
    ENTERPRISE = "enterprise"
    OTHER = "other"


class AuthTokenPurpose(StrEnum):
    VERIFY = "verify"
    RESET = "reset"


class ChunkStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class Platform(StrEnum):
    YOUTUBE = "youtube"
    UPLOAD = "upload"


class TrackKind(StrEnum):
    SONG = "song"
    CHAPTER = "chapter"


class TrackMethod(StrEnum):
    """Track.method -- who made the track (docs/erd.md `tracks`)."""

    MANUAL = "manual"
    SEGMENT = "segment"
    EMBEDDING = "embedding"


class SegmentLabel(StrEnum):
    """Segment.label -- what the classifier heard (docs/contracts/domains/segmentation.md)."""

    SINGING = "singing"
    HUMMING = "humming"
    TALK = "talk"
    BGM = "bgm"


class CorrectionAction(StrEnum):
    """TrackCorrection.action -- what the user did to a machine-made track (docs/erd.md)."""

    UPDATE = "update"
    DELETE = "delete"


def _str_enum[E: StrEnum](enum_class: type[E]) -> Enum:
    """Stored as the enum's values in a plain VARCHAR, so existing rows and DB tools see ordinary strings."""
    return Enum(enum_class, native_enum=False, values_callable=lambda e: [m.value for m in e])


class SongRecord(Base):
    __tablename__ = "songs"

    song_id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    artist: Mapped[str]


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    google_sub: Mapped[str] = mapped_column(unique=True, index=True)
    email: Mapped[str]
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourceRecord(Base):
    """A submitted video/upload and its overall processing status (specs/001 ING-1)."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[SourceStatus] = mapped_column(_str_enum(SourceStatus))
    # Video metadata (specs/005) -- nullable: jobs from before 005 have none,
    # and an upload's duration is only known once it has been chunked.
    title: Mapped[str | None] = mapped_column(default=None)
    platform: Mapped[Platform | None] = mapped_column(_str_enum(Platform), default=None)
    source_url: Mapped[str | None] = mapped_column(default=None)
    duration_seconds: Mapped[float | None] = mapped_column(default=None)
    # Thumbnail/channel (specs/028) -- nullable: pre-028 jobs and uploads have neither.
    thumbnail_url: Mapped[str | None] = mapped_column(default=None)
    channel_name: Mapped[str | None] = mapped_column(default=None)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ChunkRecord(Base):
    """One audio chunk of a Source, tracked so processing can resume per-chunk."""

    __tablename__ = "chunks"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    chunk_index: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[ChunkStatus] = mapped_column(_str_enum(ChunkStatus))
    attempt_count: Mapped[int] = mapped_column(default=0)
    audio_path: Mapped[str]
    # Position in the original timeline (specs/001 ING-9) -- nullable because
    # older/test-fixture chunks may not carry it; real chunks from
    # ingest/pipeline.py always do (populated from ingest/ffmpeg.py's Chunk).
    start_time: Mapped[float | None] = mapped_column(default=None)
    end_time: Mapped[float | None] = mapped_column(default=None)


class TrackRecord(Base):
    """One line of a job's tracklist (specs/012). `title is None` marks a candidate with no song name yet."""

    __tablename__ = "tracks"
    __table_args__ = (Index("ix_tracks_source_id_start_time", "source_id", "start_time"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    start_time: Mapped[float]
    end_time: Mapped[float | None] = mapped_column(default=None)
    title: Mapped[str | None] = mapped_column(default=None)
    artist: Mapped[str | None] = mapped_column(default=None)
    kind: Mapped[TrackKind] = mapped_column(
        _str_enum(TrackKind), default=TrackKind.SONG, server_default="song"
    )
    note: Mapped[str | None] = mapped_column(default=None)  # specs/026, trim 후 1~200자, 빈 값은 NULL
    confidence: Mapped[float | None] = mapped_column(default=None)
    method: Mapped[TrackMethod] = mapped_column(_str_enum(TrackMethod))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ShareLinkRecord(Base):
    """A job's public read-only link (specs/081). At most one per job; revoking deletes the row."""

    __tablename__ = "share_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), unique=True)
    token: Mapped[str] = mapped_column(unique=True, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NotificationRecord(Base):
    """One in-app notice for a user (specs/083)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    kind: Mapped[NotificationKind] = mapped_column(_str_enum(NotificationKind))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class SourceLoudnessRecord(Base):
    """1-second loudness (0..100) of a job's audio, saved before the audio is deleted (specs/082)."""

    __tablename__ = "source_loudness"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    values: Mapped[list[int]] = mapped_column(JSON)


class TrackSuggestionRecord(Base):
    """One locally ranked song for an untitled segment track (specs/071)."""

    __tablename__ = "track_song_suggestions"

    id: Mapped[str] = mapped_column(primary_key=True)
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id"), index=True)
    song_id: Mapped[str]
    title: Mapped[str]
    artist: Mapped[str]
    rank: Mapped[int]
    score: Mapped[float | None]


class SegmentRecord(Base):
    """One classified stretch of a Source's audio, in video seconds (specs/015)."""

    __tablename__ = "segments"
    __table_args__ = (Index("ix_segments_source_id_start_time", "source_id", "start_time"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    # The chunk whose classifier run produced this row; None once finalizing has merged rows across chunks.
    chunk_index: Mapped[int | None] = mapped_column(default=None)
    start_time: Mapped[float]
    end_time: Mapped[float]
    label: Mapped[SegmentLabel] = mapped_column(_str_enum(SegmentLabel))
    confidence: Mapped[float | None] = mapped_column(default=None)
    model: Mapped[str]  # "name@version" of the classifier (CONTRIBUTING.md 3.1)


class TrackCorrectionRecord(Base):
    """
    A user's edit or deletion of a machine-made track, kept as label data (specs/016).

    `track_id` is NULL once the track is gone: SQLite reuses deleted ids and does not enforce foreign keys,
    so every code path that deletes a track clears it itself (tracklist/service.py).
    """

    __tablename__ = "track_corrections"

    id: Mapped[int] = mapped_column(primary_key=True)
    track_id: Mapped[int | None] = mapped_column(ForeignKey("tracks.id"), default=None)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[CorrectionAction] = mapped_column(_str_enum(CorrectionAction))
    # Full track values (tracklist.schemas.TrackSnapshot). JSON columns come back untyped: validate on read.
    before_json: Mapped[dict[str, JsonValue]] = mapped_column(JSON)
    after_json: Mapped[dict[str, JsonValue] | None] = mapped_column(JSON, default=None)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class InquiryRecord(Base):
    """A pricing-page inquiry (specs/084). Stored only; mail notice comes with specs/085."""

    __tablename__ = "inquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    email: Mapped[str]
    kind: Mapped[InquiryKind] = mapped_column(_str_enum(InquiryKind))
    message: Mapped[str]
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PasswordCredentialRecord(Base):
    """Email + password sign-in for a user (specs/085). One per user; the email is stored lower-cased."""

    __tablename__ = "password_credentials"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    password_hash: Mapped[str]
    verified_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuthTokenRecord(Base):
    """A one-time email link (specs/085). Only the SHA-256 of the token is kept."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[AuthTokenPurpose] = mapped_column(_str_enum(AuthTokenPurpose))
    token_hash: Mapped[str] = mapped_column(unique=True, index=True)
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class UserSettingsRecord(Base):
    """Per-user settings (specs/086). Kept apart from `users` so old databases need no column change."""

    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    youtube_channel_url: Mapped[str | None] = mapped_column(default=None)


class StreamMonitorRecord(Base):
    """A live-stream recording that becomes an ordinary job when it stops (specs/087)."""

    __tablename__ = "stream_monitors"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    consented_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    stop_requested: Mapped[bool] = mapped_column(default=False)
    stop_reason: Mapped[MonitorStopReason | None] = mapped_column(_str_enum(MonitorStopReason), default=None)
    detected_segments: Mapped[int] = mapped_column(default=0)
    last_detected_seconds: Mapped[float | None] = mapped_column(default=None)
    ended_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
