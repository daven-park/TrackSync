"""Fresh performer proposals cannot reuse consumed sources or silently collapse groups."""

import pytest

from setlister.pipeline.validation_sampling import SourceProposal, select_fresh_sources

pytestmark = pytest.mark.unit


def proposal(video: str, performer: str, channel: str, hints: int = 3) -> SourceProposal:
    return SourceProposal(
        video_id=video, performer_id=performer, channel_id=channel, hint_count=hints, duration_seconds=100
    )


def test_fresh_sources_exclude_consumed_performers_and_channels() -> None:
    cases = [
        proposal("aaaaaaaaaaa", "old", "old-channel"),
        proposal("bbbbbbbbbbb", "fresh1", "one"),
        proposal("ccccccccccc", "fresh2", "two"),
        proposal("ddddddddddd", "excluded", "three"),
        proposal("eeeeeeeeeee", "weak", "four", 2),
    ]
    selected = select_fresh_sources(cases, {"ddddddddddd"}, {"old"})
    assert {row.video_id for row in selected} == {"bbbbbbbbbbb", "ccccccccccc"}
    assert select_fresh_sources(list(reversed(cases)), {"ddddddddddd"}, {"old"}) == selected


@pytest.mark.parametrize("fault", ["zero", "bool", "duplicate_id", "few", "performer", "channel"])
def test_fresh_sources_reject_insufficient_or_duplicate_candidates(fault: str) -> None:
    cases = [proposal("bbbbbbbbbbb", "fresh1", "one"), proposal("ccccccccccc", "fresh2", "two")]
    count = 2
    if fault == "zero":
        count = 0
    elif fault == "bool":
        count = True
    elif fault == "duplicate_id":
        cases.append(cases[0])
    elif fault == "few":
        cases = cases[:1]
    elif fault == "performer":
        cases[1] = cases[1].model_copy(update={"performer_id": "fresh1"})
    else:
        cases[1] = cases[1].model_copy(update={"channel_id": "one"})
    with pytest.raises(ValueError):
        select_fresh_sources(cases, set(), set(), count)
