from __future__ import annotations

import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from setlister.api.auth import MIN_JWT_SECRET_BYTES, jwt_secret
from setlister.api.log_setup import configure_logging
from setlister.api.routers import (
    auth,
    email_auth,
    inquiries,
    jobs,
    monitors,
    notifications,
    settings,
    shares,
    songs,
    timeline,
    tracks,
)
from setlister.api.schemas import StatusOut
from setlister.db.database import Base, engine
from setlister.db.upgrade import add_missing_columns
from setlister.ingest import pipeline
from setlister.ingest.monitor import recover_monitors_on_startup
from setlister.ingest.resume import recover_on_startup
from setlister.recognition.service import open_song_recognition
from setlister.tracking.lifecycle import open_tracking_runtime

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    `Base.metadata.create_all` is idempotent and cheap, so it's safe to run
    on every boot rather than requiring the separate seed script to have
    been run first -- a fresh deployment/checkout otherwise has no tables
    yet, and `recover_on_startup` below would crash querying them.

    The JWT secret is checked first so a misconfigured server refuses to boot
    before touching the database (specs/023).
    추적 수명주기는 복구 앞에서 열고, 전송은 복구 뒤 시작한다(specs/101).
    """
    jwt_secret()
    configure_logging(os.environ)
    Base.metadata.create_all(engine)
    added = add_missing_columns(engine)
    if added:
        logger.info("Added columns: %s", ", ".join(added))
    tracking = open_tracking_runtime(
        os.environ, data_root=pipeline.DATA_ROOT, artifact_uploads=pipeline.ANALYSIS_HOOKS is not None
    )
    app.state.tracking = tracking
    runtime = None
    try:
        runtime = pipeline.SONG_RECOGNITION = open_song_recognition(os.environ)
        recover_on_startup()
        recover_monitors_on_startup()
        if tracking is not None:
            tracking.start()
        yield
    finally:
        try:
            if tracking is not None:
                tracking.close()
        finally:
            pipeline.SONG_RECOGNITION = None
            if runtime is not None:
                runtime.close()


def install_oauth_session(app: FastAPI) -> None:
    # Transient OAuth state/nonce storage, separate from the login JWT.
    https_only = auth.secure_cookies()
    secret = os.environ.get("SETLISTER_SESSION_SECRET", "dev-insecure-secret-change-me")
    if https_only and len(secret.encode()) < MIN_JWT_SECRET_BYTES:
        raise RuntimeError(
            f"SETLISTER_SESSION_SECRET must be at least {MIN_JWT_SECRET_BYTES} bytes for HTTPS"
        )
    app.add_middleware(SessionMiddleware, secret_key=secret, https_only=https_only)


app = FastAPI(title="setlister API", lifespan=lifespan)
install_oauth_session(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[auth.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(songs.router)
app.include_router(auth.router)
app.include_router(email_auth.router)
app.include_router(jobs.router)
app.include_router(timeline.router)
app.include_router(tracks.router)
app.include_router(shares.router)
app.include_router(notifications.router)
app.include_router(inquiries.router)
app.include_router(settings.router)
app.include_router(monitors.router)


@app.get("/health", response_model=StatusOut)
def health() -> StatusOut:
    return StatusOut(status="ok")
