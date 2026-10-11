from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from setlister.api.auth import jwt_secret
from setlister.api.routers import auth, jobs, songs, timeline, tracks
from setlister.api.schemas import StatusOut
from setlister.db.database import Base, engine
from setlister.ingest.resume import recover_on_startup


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """
    `Base.metadata.create_all` is idempotent and cheap, so it's safe to run
    on every boot rather than requiring the separate seed script to have
    been run first -- a fresh deployment/checkout otherwise has no tables
    yet, and `recover_on_startup` below would crash querying them.

    The JWT secret is checked first so a misconfigured server refuses to boot
    before touching the database (specs/023).
    """
    jwt_secret()
    Base.metadata.create_all(engine)
    recover_on_startup()
    yield


app = FastAPI(title="setlister API", lifespan=lifespan)

# Transient OAuth state/nonce storage during the Google login handshake --
# separate from the long-lived session cookie issued in routers/auth.py.
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("SETLISTER_SESSION_SECRET", "dev-insecure-secret-change-me"),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(songs.router)
app.include_router(auth.router)
app.include_router(jobs.router)
app.include_router(timeline.router)
app.include_router(tracks.router)


@app.get("/health", response_model=StatusOut)
def health() -> StatusOut:
    return StatusOut(status="ok")
