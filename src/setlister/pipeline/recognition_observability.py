"""Assess ranked retrieval without confusing missing labels with explicit NONE."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

type SongId = Annotated[str, Field(min_length=1)]


class ExpectedQuery(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_song_id: SongId | None


class RankedCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: SongId
    score: float = Field(allow_inf_nan=False)


class RetrievalPrediction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidates: list[RankedCandidate] = Field(min_length=1, max_length=5)
    accepted: bool


class RetrievalAssessment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    top1_correct: bool | None
    top5_correct: bool | None
    decision_correct: bool
    correct_accepted: bool
    false_accepted: bool
    none_rejected: bool | None


def assess_retrieval(expected: ExpectedQuery, prediction: RetrievalPrediction) -> RetrievalAssessment:
    song = expected.expected_song_id
    top1 = song == prediction.candidates[0].song_id if song is not None else None
    top5 = song in [candidate.song_id for candidate in prediction.candidates] if song is not None else None
    correct_accepted = bool(top1 and prediction.accepted)
    return RetrievalAssessment(
        top1_correct=top1,
        top5_correct=top5,
        decision_correct=correct_accepted if song is not None else not prediction.accepted,
        correct_accepted=correct_accepted,
        false_accepted=prediction.accepted and not correct_accepted,
        none_rejected=not prediction.accepted if song is None else None,
    )
