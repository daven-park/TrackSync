"""Request bodies for the tracklist (specs/012). Request shape only; cross-field rules live in service.py."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

StartTime = Annotated[float, Field(ge=0, allow_inf_nan=False)]
EndTime = Annotated[float, Field(allow_inf_nan=False)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class TrackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_time: StartTime = Field(alias="startTime")
    end_time: EndTime | None = Field(default=None, alias="endTime")
    title: Text
    artist: Text | None = None


class TrackUpdate(BaseModel):
    """Only the keys that were sent are applied (`model_fields_set`)."""

    model_config = ConfigDict(extra="forbid")

    start_time: StartTime | None = Field(default=None, alias="startTime")
    end_time: EndTime | None = Field(default=None, alias="endTime")
    title: Text | None = None
    artist: Text | None = None

    @model_validator(mode="after")
    def _required_fields_cannot_be_nulled(self) -> TrackUpdate:
        """`endTime` and `artist` may be sent as null to clear them; `startTime` and `title` may not."""
        for name in ("start_time", "title"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self
