from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from setlister.api.routers import auth, songs

app = FastAPI(title="setlister API")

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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
