"""Request bodies for the tracklist (specs/012). Request shape only; cross-field rules live in service.py."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class TrackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_time: float = Field(alias="startTime")
    end_time: float | None = Field(default=None, alias="endTime")
    title: str
    artist: str | None = None
