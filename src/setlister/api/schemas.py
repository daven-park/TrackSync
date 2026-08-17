from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class SongOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    song_id: str
    title: str
    artist: str
