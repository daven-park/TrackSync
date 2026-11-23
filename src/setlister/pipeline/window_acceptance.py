"""Bound development suggestions to evidence from the same audio windows."""

from pydantic import BaseModel, ConfigDict, Field, model_validator


class WindowVote(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    song_id: str = Field(min_length=1)
    score: float = Field(allow_inf_nan=False)
    second_score: float = Field(allow_inf_nan=False)
    secondary_id: str | None

    @model_validator(mode="after")
    def _ordered(self) -> "WindowVote":
        if self.end <= self.start or self.second_score > self.score:
            raise ValueError("window times and retrieval scores must be ordered")
        return self


class WindowPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float = Field(default=0.6362808346748352, allow_inf_nan=False)
    margin: float = Field(default=0.05, ge=0, allow_inf_nan=False)
    hop: float = Field(default=10, gt=0, allow_inf_nan=False)
    min_windows: int = Field(default=2, ge=2)


class WindowDecision(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    accepted: bool
    reasons: list[str]


def decide_window(vote: WindowVote, policy: WindowPolicy) -> WindowDecision:
    reasons: list[str] = []
    if vote.score < policy.threshold:
        reasons.append("below_threshold")
    if vote.score - vote.second_score < policy.margin - 1e-12:
        reasons.append("small_margin")
    if vote.secondary_id is None:
        reasons.append("secondary_unavailable")
    elif vote.secondary_id != vote.song_id:
        reasons.append("model_disagreement")
    return WindowDecision(accepted=not reasons, reasons=reasons)
