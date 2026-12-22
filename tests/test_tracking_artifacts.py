import ast
import inspect
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError
from tracking_artifact_fixtures import T0, backfill_artifacts, live_full_artifacts, upload_failed_artifacts

from setlister.db.models import SegmentLabel, TrackKind, TrackMethod
from setlister.tracking import artifacts
from setlister.tracking.payload import SEGMENT_LABELS

pytestmark = pytest.mark.unit


def _sample(target: str) -> BaseModel:
    facts = live_full_artifacts()
    assert facts.singing_score_histogram is not None
    return {
        "segment": facts.segments[0],
        "track": facts.tracks[0],
        "histogram": facts.singing_score_histogram,
        "facts": facts,
    }[target]


@pytest.mark.parametrize("target", ["segment", "track", "histogram", "facts"])
@pytest.mark.parametrize(
    "field",
    [
        "title",
        "artist",
        "note",
        "source_url",
        "channel_name",
        "thumbnail_url",
        "email",
        "user_id",
        "source_id",
    ],
)
def test_artifact_inputs_reject_private_fields(target: str, field: str) -> None:
    sample = _sample(target)
    with pytest.raises(ValidationError) as exc:
        type(sample).model_validate({**sample.model_dump(), field: "private-text"})
    assert exc.value.errors()[0]["type"] == "extra_forbidden"
    assert "private-text" not in str(exc.value)


@pytest.mark.parametrize(
    ("target", "field", "value"),
    [
        *(("facts", "analysis_key", key) for key in ("A" * 32, "1" * 31, "1" * 33)),
        *(("segment", "model", model) for model in ("a@b.co", "https://x@y", "Panns@1")),
        ("segment", "label", "Singing"),
        ("segment", "label", "noise"),
        ("track", "kind", "album"),
        ("track", "method", "auto"),
        *(("facts", "loudness", (v,)) for v in (101, -1, True, 1.5)),
        *(
            (target, field, v)
            for target, field in (("track", "singing_score"), ("segment", "confidence"))
            for v in (1.01, float("nan"), True)
        ),
        ("segment", "start_seconds", -1.0),
        ("track", "start_seconds", float("inf")),
        ("track", "suggestion_count", -1),
        ("track", "suggestion_count", True),
        ("track", "title_present", "yes"),
        ("track", "title_present", 1),
    ],
)
def test_artifact_inputs_reject_values_outside_formats(
    target: str, field: str, value: str | float | tuple[float, ...]
) -> None:
    sample = _sample(target)
    with pytest.raises(ValidationError) as exc:
        type(sample).model_validate({**sample.model_dump(), field: value})
    assert exc.value.errors()[0]["loc"][0] == field
    assert "input_value" not in str(exc.value)


@pytest.mark.parametrize(
    ("target", "message"),
    [
        ("segment", "segment end must not precede its start"),
        ("track", "track end must not precede its start"),
        ("19", "score histogram must have 20 bins"),
        ("21", "score histogram must have 20 bins"),
        ("segments", "too many segment rows"),
        ("tracks", "too many track rows"),
        ("loudness", "too many loudness values"),
    ],
)
def test_artifact_inputs_reject_structural_violations(target: str, message: str) -> None:
    facts = live_full_artifacts()
    if target in ("segment", "track"):
        sample = _sample(target)
        data = sample.model_dump()
        data.update(start_seconds=4.0, end_seconds=4.0)
        type(sample).model_validate(data)
        data["end_seconds"] = 3.25
    elif target in ("19", "21"):
        sample = _sample("histogram")
        data = sample.model_dump()
        data["counts"] = (0,) * int(target)
    else:
        sample = facts
        data = facts.model_dump()
        row, limit = {
            "segments": (facts.segments[0], artifacts.MAX_SEGMENT_ROWS),
            "tracks": (facts.tracks[0], artifacts.MAX_TRACK_ROWS),
            "loudness": (100, artifacts.MAX_LOUDNESS_VALUES),
        }[target]
        data[target] = (row,) * limit
        artifacts.ArtifactFacts.model_validate(data)
        data[target] = (row,) * (limit + 1)
    with pytest.raises(ValidationError, match=message) as exc:
        type(sample).model_validate(data)
    assert "3.25" not in str(exc.value)
    assert "input_value" not in str(exc.value)


def test_artifact_fixtures_are_valid() -> None:
    for build in (live_full_artifacts, upload_failed_artifacts, backfill_artifacts):
        first, second = build(), build()
        assert first == second and first is not second
        assert first.analysis.context.created_ms == T0
    assert live_full_artifacts().tracks[2].end_seconds is None
    assert set(get_args(artifacts.SegmentRow.model_fields["label"].annotation)) == {
        v.value for v in SegmentLabel
    }
    assert set(get_args(artifacts.TrackRow.model_fields["kind"].annotation)) == {v.value for v in TrackKind}
    assert set(get_args(artifacts.TrackRow.model_fields["method"].annotation)) == {
        v.value for v in TrackMethod
    }
    assert tuple(artifacts.LABEL_COLORS) == SEGMENT_LABELS


def test_artifacts_module_imports_only_allowed_modules() -> None:
    for node in ast.walk(ast.parse(inspect.getsource(artifacts))):
        if isinstance(node, ast.Import):
            assert all(alias.name.split(".")[0] != "setlister" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            if node.module == "setlister.tracking.outbox":
                assert [alias.name for alias in node.names] == ["RunKind"]
            elif node.module == "setlister.tracking.payload":
                assert {alias.name for alias in node.names} <= {
                    "AnalysisFacts",
                    "RunPayload",
                    "MissingReason",
                    "SEGMENT_LABELS",
                    "SCHEMA_VERSION",
                    "build_run_payload",
                    "ModelId",
                    "UnitFloat",
                    "NonNegativeFloat",
                    "Count",
                }
            else:
                assert node.module and node.module.split(".")[0] != "setlister"
