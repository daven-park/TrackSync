from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str | None = None) -> Engine:
    """
    SQLite by design for now (see CONTRIBUTING.md: lean local infra until
    real async ML work justifies Postgres/Redis/Celery). `:memory:` URLs
    get StaticPool so the single in-memory database survives across the
    multiple connections a request/test suite opens.
    """
    url = database_url or os.environ.get("SETLISTER_DATABASE_URL", "sqlite:///data/setlister.db")
    if not url.startswith("sqlite"):
        return create_engine(url)
    if ":memory:" in url:
        return create_engine(url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
    return create_engine(url, connect_args={"check_same_thread": False})


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
