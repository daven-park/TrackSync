import ast
import inspect
import json
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError
from tracking_artifact_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    T0,
    UPLOAD_KEY,
    backfill_artifacts,
    live_full_artifacts,
    upload_failed_artifacts,
)

from setlister.db.models import SegmentLabel, TrackKind, TrackMethod
from setlister.tracking import artifacts
from setlister.tracking.payload import SEGMENT_LABELS, MissingReason, build_run_payload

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


def test_canonical_json_is_stable_ascii() -> None:
    number = 0.1 + 0.2
    data = artifacts.canonical_json({"z": "한", "a": number})
    assert data == artifacts.canonical_json({"a": number, "z": "한"})
    assert data == b'{\n  "a": 0.30000000000000004,\n  "z": "\\ud55c"\n}\n'
    assert json.loads(data)["a"] == number
    with pytest.raises(ValueError):
        artifacts.canonical_json(float("nan"))


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_summary_json_preserves_the_run_payload(facts: artifacts.ArtifactFacts) -> None:
    payload = build_run_payload(facts.analysis)
    record = payload.record
    missing = {"tracks.csv": MissingReason.INCONSISTENT}
    data = artifacts.render_summary_json(facts.analysis_key, payload, missing)
    summary = json.loads(data)
    assert data == artifacts.canonical_json(summary)
    assert summary == {
        "analysis_key": facts.analysis_key,
        "artifact_missing": {"tracks.csv": "inconsistent"},
        "artifact_schema_version": "1",
        "as_of": record.tags["tracks.as_of"],
        "end_time_ms": payload.end_time_ms,
        "evaluation": {"reason": record.tags["eval.reason"], "status": record.tags["eval.status"]},
        "metrics": {m.key: m.value for m in record.metrics},
        "missing": {k: v.value for k, v in payload.missing.items()},
        "opening_tags": payload.opening_tags,
        "outcome": payload.outcome.value,
        "params": record.params,
        "run_kind": payload.opening_tags["tracksync.run_kind"],
        "schema_version": "1",
        "tags": record.tags,
    }
    if facts.analysis_key == LIVE_KEY:
        assert summary["metrics"]["time.speed_x"] == 25.4 / 210


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_config_json_records_value_source_and_missing(facts: artifacts.ArtifactFacts) -> None:
    payload = build_run_payload(facts.analysis)
    data = artifacts.render_config_json(payload)
    config = json.loads(data)
    assert data == artifacts.canonical_json(config)
    recognition = {"recognition.mode", "recognition.model", "recognition.top_k", "catalog"}
    runtime = recognition | {"classifier.checkpoint_sha256", "device"}
    constants = {
        "threshold.singing",
        "threshold.speech",
        "smooth_seconds",
        "merge_gap_seconds",
        "min_candidate_seconds",
        "chunk_seconds",
        "chunk_overlap_seconds",
        "chunk_workers",
    }
    keys = runtime | constants | {"classifier.model"}
    missing: dict[str, MissingReason] = {}
    if facts.analysis_key == UPLOAD_KEY:
        missing = dict.fromkeys(recognition, MissingReason.NOT_MEASURED)
        missing["classifier.model"] = MissingReason.NO_VALUES
    elif facts.analysis_key == BACKFILL_KEY:
        missing = dict.fromkeys(runtime | constants, MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME)
    assert config.keys() == {"artifact_schema_version", "params"}
    assert config["artifact_schema_version"] == "1"
    assert config["params"].keys() == keys
    for key in keys:
        entry = config["params"][key]
        if key in missing:
            assert payload.missing[key] == missing[key]
            assert entry == {"value": None, "source": "missing", "missing": missing[key].value}
        else:
            source = "runtime" if key in runtime else "code_constant" if key in constants else "db"
            assert entry == {"value": payload.record.params[key], "source": source, "missing": None}
