import pytest
from pydantic import ValidationError

from setlister.pipeline.recognition_observability import (
    ExpectedQuery,
    RankedCandidate,
    RetrievalPrediction,
    assess_retrieval,
)

pytestmark = pytest.mark.unit


def test_expected_query_requires_explicit_label() -> None:
    with pytest.raises(ValidationError):
        ExpectedQuery.model_validate({})
    with pytest.raises(ValidationError):
        ExpectedQuery(expected_song_id="")
    assert ExpectedQuery(expected_song_id=None).expected_song_id is None
    assert ExpectedQuery(expected_song_id="song-a").expected_song_id == "song-a"
    with pytest.raises(ValidationError):
        RankedCandidate(song_id="song-a", score=float("nan"))
    with pytest.raises(ValidationError):
        RetrievalPrediction(candidates=[], accepted=False)


@pytest.mark.parametrize(
    ("expected_id", "accepted", "expected_result"),
    [
        ("song-a", True, (True, True, True, True, False, None)),
        ("song-a", False, (True, True, False, False, False, None)),
        ("song-b", True, (False, True, False, False, True, None)),
        ("song-c", False, (False, False, False, False, False, None)),
        (None, False, (None, None, True, False, False, True)),
        (None, True, (None, None, False, False, True, False)),
    ],
)
def test_assess_retrieval_distinguishes_rank_and_acceptance(
    expected_id: str | None,
    accepted: bool,
    expected_result: tuple[bool | None, ...],
) -> None:
    prediction = RetrievalPrediction(
        candidates=[
            RankedCandidate(song_id="song-a", score=0.8),
            RankedCandidate(song_id="song-b", score=0.7),
        ],
        accepted=accepted,
    )
    assessment = assess_retrieval(ExpectedQuery(expected_song_id=expected_id), prediction)
    assert tuple(assessment.model_dump().values()) == expected_result
