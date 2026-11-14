"""
Request bodies for the tracklist (specs/012) and the track snapshot of a correction (specs/016).
Request shape only; cross-field rules live in service.py.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from setlister.db.models import TrackKind, TrackMethod

StartTime = Annotated[float, Field(ge=0, allow_inf_nan=False)]
EndTime = Annotated[float, Field(allow_inf_nan=False)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
# Unlike `Text`, a blank note is not an error -- it normalizes to None (specs/026).
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


def _blank_note_is_null(value: str | None) -> str | None:
    return value or None


class TrackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_time: StartTime = Field(alias="startTime")
    end_time: EndTime | None = Field(default=None, alias="endTime")
    title: Text
    kind: TrackKind = TrackKind.SONG
    artist: Text | None = None
    note: NoteText | None = None

    @field_validator("note")
    @classmethod
    def _normalize_note(cls, value: str | None) -> str | None:
        return _blank_note_is_null(value)


class TrackUpdate(BaseModel):
    """Only the keys that were sent are applied (`model_fields_set`)."""

    model_config = ConfigDict(extra="forbid")

    kind: TrackKind | None = None
    start_time: StartTime | None = Field(default=None, alias="startTime")
    end_time: EndTime | None = Field(default=None, alias="endTime")
    title: Text | None = None
    artist: Text | None = None
    note: NoteText | None = None

    @field_validator("note")
    @classmethod
    def _normalize_note(cls, value: str | None) -> str | None:
        return _blank_note_is_null(value)

    @model_validator(mode="after")
    def _required_fields_cannot_be_nulled(self) -> TrackUpdate:
        """`endTime` and `artist` may be sent as null to clear them; `startTime` and `title` may not."""
        for name in ("start_time", "title", "kind"):
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class TrackSnapshot(BaseModel):
    """
    A track's values at one moment, as stored in `track_corrections.before_json` / `after_json`. The JSON
    columns come back untyped, so reading one means `TrackSnapshot.model_validate(record.before_json)`.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", from_attributes=True)

    start_time: float
    end_time: float | None
    title: str | None
    artist: str | None
    note: str | None
    confidence: float | None
    kind: TrackKind
    method: TrackMethod
