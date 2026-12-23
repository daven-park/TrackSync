import ast
import hashlib
import inspect
import json
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError
from tracking_artifact_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    LOUDNESS_26,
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


_SEGMENT_HEADER = b"start_seconds,end_seconds,label,confidence,model\n"
_TRACK_HEADER = (
    b"prediction_key,start_seconds,end_seconds,kind,method,singing_score,title_present,suggestion_count\n"
)


def test_prediction_key_matches_the_089_rule() -> None:
    key = LIVE_KEY
    expected = hashlib.sha256(f"{key}:{0.0:.3f}:{5.0:.3f}".encode()).hexdigest()[:16]
    assert artifacts.prediction_key(key, 0.0, 5.0) == expected
    assert (
        artifacts.prediction_key(key, 0.0, None)
        == hashlib.sha256(f"{key}:0.000:none".encode()).hexdigest()[:16]
    )
    assert artifacts.prediction_key(BACKFILL_KEY, 0.0, 5.0) != expected


def test_segments_csv_columns_order_and_format() -> None:
    facts = live_full_artifacts()
    data = artifacts.render_segments_csv(facts, {})
    lines = data.splitlines(keepends=True)
    assert len(lines) == 9
    assert lines[0] == _SEGMENT_HEADER
    assert lines[1] == b"0.0,5.0,singing,0.3,panns@1\n"
    assert lines[2] == b"6.0,7.0,bgm,,panns@1\n"
    assert lines[-1] == b"26.0,27.0,humming,,panns@1\n"
    shuffled = facts.model_copy(update={"segments": facts.segments[::-1]})
    assert artifacts.render_segments_csv(shuffled, {}) == data
    assert artifacts.render_segments_csv(backfill_artifacts(), {}) == data
    assert artifacts.render_segments_csv(upload_failed_artifacts(), {}) == _SEGMENT_HEADER


def test_tracks_csv_columns_order_and_format() -> None:
    for facts, score in ((live_full_artifacts(), "0.9"), (backfill_artifacts(), "")):
        key = facts.analysis_key
        data = artifacts.render_tracks_csv(facts, {})
        assert data == _TRACK_HEADER + (
            f"{artifacts.prediction_key(key, 0.0, 5.0)},0.0,5.0,song,segment,0.42,false,0\n"
            f"{artifacts.prediction_key(key, 0.0, None)},0.0,,chapter,manual,,true,0\n"
            f"{artifacts.prediction_key(key, 8.0, 25.4)},8.0,25.4,song,segment,{score},false,3\n"
        ).encode("ascii")
        shuffled = facts.model_copy(update={"tracks": facts.tracks[::-1]})
        assert artifacts.render_tracks_csv(shuffled, {}) == data
        assert key.encode() not in data
    assert artifacts.render_tracks_csv(upload_failed_artifacts(), {}) == _TRACK_HEADER


@pytest.mark.parametrize(
    ("change", "part"),
    [
        ("drop_track", "tracks.csv"),
        ("score", "tracks.csv"),
        ("total", "tracks.csv"),
        ("redistribute", "tracks.csv"),
        ("embedding", "tracks.csv"),
        ("drop_segment", "segments.csv"),
        ("model", "segments.csv"),
        ("label", "segments.csv"),
        ("unchanged", None),
    ],
)
def test_table_parts_become_inconsistent_on_mismatch(change: str, part: str | None) -> None:
    if part is None:
        for sample in (live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()):
            missing = artifacts.decide_artifact_missing(sample, build_run_payload(sample.analysis))
            assert not {"segments.csv", "tracks.csv"}.intersection(missing)
        return

    facts = live_full_artifacts()
    first, second, chapter = facts.tracks
    segments = facts.segments
    changes = {
        "drop_track": {"tracks": (second, chapter)},
        "score": {"tracks": (first.model_copy(update={"singing_score": 0.9}), second, chapter)},
        "total": {"tracks": (first, second.model_copy(update={"suggestion_count": 2}), chapter)},
        "redistribute": {
            "tracks": (
                first.model_copy(update={"suggestion_count": 1}),
                second.model_copy(update={"suggestion_count": 2}),
                chapter,
            )
        },
        "embedding": {"tracks": (*facts.tracks, first.model_copy(update={"method": "embedding"}))},
        "drop_segment": {"segments": segments[1:]},
        "model": {"segments": (segments[0].model_copy(update={"model": "heuristic@0"}), *segments[1:])},
        "label": {"segments": (segments[0].model_copy(update={"label": "talk"}), *segments[1:])},
    }
    changed = facts.model_copy(update=changes[change])
    missing = artifacts.decide_artifact_missing(changed, build_run_payload(changed.analysis))
    assert missing[part] == MissingReason.INCONSISTENT
    if part == "tracks.csv":
        assert artifacts.render_tracks_csv(changed, missing) == _TRACK_HEADER
        assert "segments.csv" not in missing
    else:
        assert artifacts.render_segments_csv(changed, missing) == _SEGMENT_HEADER
        assert "tracks.csv" not in missing


def test_loudness_json_values_and_missing() -> None:
    live = live_full_artifacts()
    empty = live.model_copy(
        update={"loudness": (), "analysis": live.analysis.model_copy(update={"loudness_values": 0})}
    )
    for facts, values in ((live, list(LOUDNESS_26)), (empty, []), (upload_failed_artifacts(), None)):
        payload = build_run_payload(facts.analysis)
        missing = artifacts.decide_artifact_missing(facts, payload)
        if values is None:
            assert missing["loudness.json"] == payload.missing["loudness.values"] == MissingReason.NO_VALUES
        else:
            assert "loudness.json" not in missing
        assert json.loads(artifacts.render_loudness_json(facts, missing)) == {
            "artifact_schema_version": "1",
            "unit": "0-100 per second",
            "values": values,
            "missing_reason": "no_values" if values is None else None,
        }


def test_score_histogram_json_uses_092_bins() -> None:
    edges = [
        0.05,
        0.10,
        0.15,
        0.20,
        0.25,
        0.30,
        0.35,
        0.40,
        0.45,
        0.50,
        0.55,
        0.60,
        0.65,
        0.70,
        0.75,
        0.80,
        0.85,
        0.90,
        0.95,
    ]
    backfill = backfill_artifacts()
    absent = backfill.model_copy(update={"singing_score_histogram": None})
    for facts, counts, unscored, reason in (
        (live_full_artifacts(), [int(i in (8, 18)) for i in range(20)], 0, None),
        (backfill, [int(i == 8) for i in range(20)], 1, None),
        (upload_failed_artifacts(), None, None, MissingReason.NOT_MEASURED),
        (absent, None, None, MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME),
    ):
        missing = artifacts.decide_artifact_missing(facts, build_run_payload(facts.analysis))
        assert missing.get("seg_singing_score_hist.json") == reason
        assert json.loads(artifacts.render_score_histogram_json(facts, missing)) == {
            "artifact_schema_version": "1",
            "counts": counts,
            "edges": pytest.approx(edges, abs=1e-9),
            "input": "tracks.candidate_scores",
            "missing": unscored,
            "missing_reason": reason,
            "unit": "singing classification score (not probability)",
        }


@pytest.mark.parametrize(
    "change", ["short", "no_length", "no_values", "missing_zero", "sum_three", "balanced"]
)
def test_loudness_and_histogram_parts_become_inconsistent(change: str) -> None:
    facts = backfill_artifacts()
    histogram = facts.singing_score_histogram
    assert histogram is not None
    changes = {
        "short": {"loudness": LOUDNESS_26[:-1]},
        "no_length": {"analysis": facts.analysis.model_copy(update={"loudness_values": None})},
        "no_values": {"loudness": None},
        "missing_zero": {"singing_score_histogram": histogram.model_copy(update={"missing": 0})},
        "balanced": {
            "singing_score_histogram": histogram.model_copy(update={"counts": (2,) + (0,) * 19, "missing": 0})
        },
        "sum_three": {"singing_score_histogram": histogram.model_copy(update={"counts": (3,) + (0,) * 19})},
    }
    changed = facts.model_copy(update=changes[change])
    missing = artifacts.decide_artifact_missing(changed, build_run_payload(changed.analysis))
    if change in ("short", "no_length", "no_values"):
        assert missing["loudness.json"] == MissingReason.INCONSISTENT
        data = json.loads(artifacts.render_loudness_json(changed, missing))
        assert data["values"] is None
    else:
        assert missing["seg_singing_score_hist.json"] == MissingReason.INCONSISTENT
        data = json.loads(artifacts.render_score_histogram_json(changed, missing))
        assert data["counts"] is None
        assert data["missing"] is None
    assert data["missing_reason"] == "inconsistent"
