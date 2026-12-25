from __future__ import annotations

from datetime import UTC, datetime
from pathlib import PurePath

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user, require_verified_user
from setlister.api.ownership import owned_job
from setlister.api.schemas import (
    JobCreatedOut,
    JobListOut,
    JobProgressOut,
    JobStatsOut,
    JobStatusOut,
    JobSummaryOut,
    StepOut,
    UsageOut,
    YoutubeJobIn,
)
from setlister.db.database import get_db
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    Platform,
    SourceRecord,
    SourceStatus,
    TrackKind,
    TrackRecord,
    UserRecord,
)
from setlister.ingest import pipeline
from setlister.ingest.analysis_queue import enqueue
from setlister.ingest.orchestrator import configured_processor
from setlister.ingest.pipeline import run_upload_job, run_youtube_job
from setlister.ingest.size_check import FREE_TIER_MAX_BYTES, YoutubeProbeError, probe_youtube
from setlister.ingest.youtube_metadata import lookup_title
from setlister.ingest.youtube_url import canonical_playback_url

router = APIRouter(prefix="/jobs", tags=["jobs"])

UPLOAD_READ_CHUNK_SIZE = 1024 * 1024  # 1MB
JOB_LIST_DEFAULT_LIMIT = 20
JOB_LIST_MAX_LIMIT = 100

# Non-terminal Source.status values in pipeline order. DONE/PARTIAL/FAILED are
# terminal and handled separately in _steps below.
_PIPELINE_STAGES = (
    SourceStatus.QUEUED,
    SourceStatus.DOWNLOADING,
    SourceStatus.EXTRACTING_AUDIO,
    SourceStatus.SEGMENTING,
)
_STAGE_LABELS = {
    SourceStatus.QUEUED: "대기열 등록",
    SourceStatus.DOWNLOADING: "다운로드",
    SourceStatus.EXTRACTING_AUDIO: "오디오 추출",
    SourceStatus.SEGMENTING: "세그먼트 생성",
}
_STATUS_TEXT = {
    SourceStatus.RECORDING: "실시간 녹화 중",
    SourceStatus.QUEUED: "대기 중",
    SourceStatus.DOWNLOADING: "다운로드 중",
    SourceStatus.EXTRACTING_AUDIO: "오디오 추출 중",
    SourceStatus.SEGMENTING: "분석 중",
    SourceStatus.DONE: "완료",
    SourceStatus.PARTIAL: "부분 완료",
    SourceStatus.FAILED: "실패",
}


def _chunk_progress(chunks: list[ChunkRecord]) -> JobProgressOut | None:
    if not chunks:
        return None
    return JobProgressOut(
        done=sum(1 for chunk in chunks if chunk.status == ChunkStatus.DONE), total=len(chunks)
    )


def _progress_text(status: SourceStatus, progress: JobProgressOut | None) -> str:
    base = _STATUS_TEXT[status]
    if progress is None:
        return base
    return f"{base} ({progress.done}/{progress.total})"


def _steps(status: SourceStatus, platform: Platform | None) -> list[StepOut]:
    """
    A fixed checklist of the non-terminal stages. A step is done only once its
    stage has finished, so the stage a job is currently in is not done yet.
    `done`/`partial` mark every stage complete; `failed` marks none, since a
    Source's status is overwritten on failure and doesn't record which stage it
    got to. An upload never downloads, so its checklist leaves that stage out
    (a missing platform is a pre-005 job and keeps the full list).
    """
    if status in (SourceStatus.DONE, SourceStatus.PARTIAL):
        finished = len(_PIPELINE_STAGES)
    elif status in (SourceStatus.RECORDING, SourceStatus.FAILED):
        finished = 0
    else:
        finished = _PIPELINE_STAGES.index(status)
    return [
        StepOut(label=_STAGE_LABELS[stage], done=index < finished)
        for index, stage in enumerate(_PIPELINE_STAGES)
        if not (platform == Platform.UPLOAD and stage == SourceStatus.DOWNLOADING)
    ]


def _safe_upload_name(filename: str | None) -> str:
    """Last path component only, so a client-sent name can't escape the upload dir (specs/005)."""
    name = PurePath(filename or "").name
    return "upload" if name in ("", ".", "..") else name


@router.post("/youtube", response_model=JobCreatedOut, status_code=202)
def submit_youtube_job(
    body: YoutubeJobIn,
    background_tasks: BackgroundTasks,
    user: UserRecord = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> JobCreatedOut:
    try:
        source_url = canonical_playback_url(body.url)
        if source_url is None:
            raise ValueError("empty YouTube URL")
    except ValueError as error:
        raise HTTPException(status_code=422, detail="invalid YouTube video URL") from error

    processor = configured_processor()  # a bad SETLISTER_SEGMENT_CLASSIFIER fails before anything is stored
    try:
        probe = probe_youtube(source_url)
    except YoutubeProbeError as error:
        title = lookup_title(source_url)
        if title is not None:
            raise HTTPException(
                status_code=422, detail={"code": "audio_unavailable", "title": title}
            ) from error
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not probe.within_limit:
        raise HTTPException(status_code=413, detail="video exceeds the free tier size limit")

    source = SourceRecord(
        user_id=user.id,
        status=SourceStatus.QUEUED,
        title=probe.title,
        platform=Platform.YOUTUBE,
        source_url=source_url,
        duration_seconds=probe.duration_seconds,
        thumbnail_url=probe.thumbnail_url,
        channel_name=probe.channel_name,
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    background_tasks.add_task(enqueue, run_youtube_job, source.id, source_url, processor=processor)

    result = JobCreatedOut(jobId=source.id, status=source.status)
    db.close()
    return result


@router.post("/video", response_model=JobCreatedOut, status_code=202)
async def submit_video_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: UserRecord = Depends(require_verified_user),
    db: Session = Depends(get_db),
    youtube_url: str | None = Form(None, alias="youtubeUrl"),
) -> JobCreatedOut:
    try:
        source_url = canonical_playback_url(youtube_url) if youtube_url is not None else None
    except ValueError as error:
        raise HTTPException(status_code=422, detail="invalid YouTube playback URL") from error
    processor = configured_processor()
    filename = _safe_upload_name(file.filename)
    source = SourceRecord(
        user_id=user.id,
        status=SourceStatus.QUEUED,
        title=filename,
        platform=Platform.UPLOAD,
        source_url=source_url,
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    upload_path = pipeline.published_upload_path(source.id)
    upload_path.parent.mkdir(parents=True, exist_ok=True)
    incoming_path = upload_path.with_name("upload.incoming")

    total_bytes = 0
    oversized = False
    with incoming_path.open("wb") as out:
        while chunk := await file.read(UPLOAD_READ_CHUNK_SIZE):
            total_bytes += len(chunk)
            if total_bytes > FREE_TIER_MAX_BYTES:
                oversized = True
                break
            out.write(chunk)

    if oversized:
        pipeline.remove_source_dir(source.id)
        db.delete(source)
        db.commit()
        raise HTTPException(status_code=413, detail="upload exceeds the free tier size limit")

    incoming_path.replace(upload_path)
    background_tasks.add_task(enqueue, run_upload_job, source.id, upload_path, processor=processor)

    result = JobCreatedOut(jobId=source.id, status=source.status)
    db.close()
    return result


@router.get("", response_model=JobListOut)
def list_jobs(
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = Query(JOB_LIST_DEFAULT_LIMIT, ge=1, le=JOB_LIST_MAX_LIMIT),
    offset: int = Query(0, ge=0),
) -> JobListOut:
    mine = SourceRecord.user_id == user.id
    total = db.execute(select(func.count()).select_from(SourceRecord).where(mine)).scalar_one()
    sources = db.scalars(
        select(SourceRecord)
        .where(mine)
        .order_by(SourceRecord.created_at.desc(), SourceRecord.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()

    # One grouped query for every listed job's chunk counts, not one query per job.
    counts = db.execute(
        select(
            ChunkRecord.source_id,
            func.count(),
            func.sum(case((ChunkRecord.status == ChunkStatus.DONE, 1), else_=0)),
        )
        .where(ChunkRecord.source_id.in_([source.id for source in sources]))
        .group_by(ChunkRecord.source_id)
    ).all()
    progress = {
        source_id: JobProgressOut(done=int(done), total=chunk_total)
        for source_id, chunk_total, done in counts
    }

    # Same idea for the track counts: one grouped query. Jobs without tracks are absent, hence the default 0.
    track_counts = dict(
        db.execute(
            select(TrackRecord.source_id, func.count())
            .where(
                TrackRecord.source_id.in_([source.id for source in sources]),
                TrackRecord.kind == TrackKind.SONG,
            )
            .group_by(TrackRecord.source_id)
        )
        .tuples()
        .all()
    )

    return JobListOut(
        total=total,
        jobs=[
            JobSummaryOut(
                jobId=source.id,
                title=source.title,
                platform=source.platform,
                thumbnailUrl=source.thumbnail_url,
                status=source.status,
                progress=progress.get(source.id),
                trackCount=track_counts.get(source.id, 0),
                durationSeconds=source.duration_seconds,
                createdAt=source.created_at,
                updatedAt=source.updated_at,
            )
            for source in sources
        ],
    )


@router.get("/stats", response_model=JobStatsOut)
def get_job_stats(
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobStatsOut:
    mine = SourceRecord.user_id == user.id
    video_count = db.execute(
        select(func.count())
        .select_from(SourceRecord)
        .where(mine, SourceRecord.status.in_((SourceStatus.DONE, SourceStatus.PARTIAL)))
    ).scalar_one()
    song_count = db.execute(
        select(func.count())
        .select_from(TrackRecord)
        .join(SourceRecord, TrackRecord.source_id == SourceRecord.id)
        .where(mine, TrackRecord.kind == TrackKind.SONG)
    ).scalar_one()
    active_count = db.execute(
        select(func.count()).select_from(SourceRecord).where(mine, SourceRecord.status.in_(_PIPELINE_STAGES))
    ).scalar_one()
    return JobStatsOut(videoCount=video_count, songCount=song_count, activeCount=active_count)


@router.get("/usage", response_model=UsageOut)
def get_job_usage(
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UsageOut:
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_seconds = db.execute(
        select(func.sum(SourceRecord.duration_seconds)).where(
            SourceRecord.user_id == user.id,
            SourceRecord.status.in_((SourceStatus.DONE, SourceStatus.PARTIAL)),
            SourceRecord.created_at >= month_start,
        )
    ).scalar_one()
    return UsageOut(monthSeconds=month_seconds or 0.0)


@router.get("/{job_id}", response_model=JobStatusOut)
def get_job_status(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> JobStatusOut:
    chunks = db.query(ChunkRecord).filter_by(source_id=source.id).order_by(ChunkRecord.chunk_index).all()

    progress = _chunk_progress(chunks)
    return JobStatusOut(
        status=source.status,
        progressText=_progress_text(source.status, progress),
        steps=_steps(source.status, source.platform),
        progress=progress,
        updatedAt=source.updated_at,
    )
