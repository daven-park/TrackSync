from __future__ import annotations

from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class SongRecord(Base):
    __tablename__ = "songs"

    song_id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    artist: Mapped[str]
