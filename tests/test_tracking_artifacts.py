import ast
import hashlib
import html
import inspect
import json
import re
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
from setlister.tracking.payload import SEGMENT_LABELS, AnalysisFacts, MissingReason, build_run_payload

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
    changes: dict[str, dict[str, tuple[artifacts.TrackRow, ...] | tuple[artifacts.SegmentRow, ...]]] = {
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
    changes: dict[str, dict[str, tuple[int, ...] | AnalysisFacts | artifacts.ScoreHistogramFacts | None]] = {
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


def _svg_body(data: bytes, name: str, width: int, height: int) -> list[str]:
    lines = data.decode("ascii").splitlines()
    assert data.endswith(b"\n") and b"\r" not in data
    assert lines[0] == (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{name}">'
    )
    assert lines[-1] == "</svg>"
    return lines[1:-1]


@pytest.mark.parametrize("n", [1, 26, 2000, 2001, 5000])
def test_waveform_svg_bands(n: int) -> None:
    values = (37,) if n == 1 else tuple(i * 7 % 101 for i in range(n))
    facts = live_full_artifacts().model_copy(update={"loudness": values})
    data = artifacts.render_waveform_svg(facts, {})
    lines = data.decode("ascii").splitlines()
    cols = min(n, 2000)
    assert data.endswith(b"\n") and b"\r" not in data
    assert lines[0] == (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols} 100" '
        'width="1000" height="120" role="img" aria-label="waveform" preserveAspectRatio="none">'
    )
    assert lines[-1] == "</svg>"
    assert len(lines) == 2 * cols + 2
    for i in range(cols):
        lo, hi = i * n // cols, (i + 1) * n // cols
        band = values[lo:hi]
        height = max(band) - min(band)
        median = sorted(band)[(hi - lo - 1) // 2]
        assert lines[2 * i + 1 : 2 * i + 3] == [
            f'<rect x="{i}" y="{100 - max(band)}" width="1" height="{height}" fill="#9aa5b1"/>',
            f'<rect x="{i}" y="{100 - median}" width="1" height="1" fill="#1f2933"/>',
        ]


def test_label_timeline_svg_clips_to_duration() -> None:
    live = live_full_artifacts()
    labels = [f'<text x="0" y="{20 * r + 13}">{label}</text>' for r, label in enumerate(SEGMENT_LABELS)]
    data = artifacts.render_label_timeline_svg(live, {})
    assert _svg_body(data, "label timeline", 1100, 80) == [
        labels[0],
        '<rect x="100.000" y="2" width="196.850" height="16" fill="#2f855a"/>',
        '<rect x="414.961" y="2" width="685.039" height="16" fill="#2f855a"/>',
        labels[1],
        labels[2],
        '<rect x="336.220" y="42" width="39.370" height="16" fill="#d69e2e"/>',
        '<rect x="572.441" y="42" width="78.740" height="16" fill="#d69e2e"/>',
        labels[3],
        '<rect x="355.906" y="62" width="39.370" height="16" fill="#3182ce"/>',
        '<rect x="493.701" y="62" width="196.850" height="16" fill="#3182ce"/>',
        '<rect x="651.181" y="62" width="78.740" height="16" fill="#3182ce"/>',
    ]
    empty = live.model_copy(update={"segments": ()})
    assert _svg_body(artifacts.render_label_timeline_svg(empty, {}), "label timeline", 1100, 80) == labels


_SCORE_TITLE = '<text x="0" y="12">singing classification score (not probability)</text>'
_WALL_TITLE = '<text x="0" y="122">chunk wall seconds (submit to result)</text>'


def test_distributions_svg_panels() -> None:
    live = live_full_artifacts()
    histogram = live.singing_score_histogram
    assert histogram is not None
    chunks = live.analysis.chunks.model_copy(update={"wall_seconds": (0.0,)})
    zero = live.model_copy(
        update={
            "analysis": live.analysis.model_copy(update={"chunks": chunks}),
            "singing_score_histogram": histogram.model_copy(update={"counts": (0,) * 20}),
        }
    )
    for facts in (live, zero):
        body = _svg_body(artifacts.render_distributions_svg(facts, {}), "distributions", 1000, 220)
        assert body[0] == _SCORE_TITLE
        for i in range(20):
            h = 80 if facts is live and i in (8, 18) else 0
            assert body[i + 1] == (
                f'<rect x="{i * 50}.000" y="{100 - h}.000" width="48.000" height="{h}.000" fill="#2f855a"/>'
            )
        assert body[21] == _WALL_TITLE
        if facts is live:
            assert body[22:] == [
                '<rect x="0.000" y="162.000" width="450.000" height="48.000" fill="#3182ce"/>',
                '<rect x="500.000" y="130.000" width="450.000" height="80.000" fill="#3182ce"/>',
            ]
        else:
            assert body[22:] == [
                '<rect x="0.000" y="210.000" width="900.000" height="0.000" fill="#3182ce"/>'
            ]


def _missing(facts: artifacts.ArtifactFacts) -> dict[str, MissingReason]:
    return artifacts.decide_artifact_missing(facts, build_run_payload(facts.analysis))


def test_svg_parts_follow_missing_reasons() -> None:
    live = live_full_artifacts()
    failed = upload_failed_artifacts()
    backfill = backfill_artifacts()
    assert _missing(live) == {}
    missing = _missing(failed)
    assert missing == {
        "loudness.json": MissingReason.NO_VALUES,
        "plots/distributions.svg#chunk_wall": MissingReason.NO_VALUES,
        "plots/distributions.svg#singing_score": MissingReason.NOT_MEASURED,
        "plots/label_timeline.svg": MissingReason.DURATION_MISSING,
        "plots/waveform.svg": MissingReason.NO_VALUES,
        "seg_singing_score_hist.json": MissingReason.NOT_MEASURED,
    }
    assert list(missing) == sorted(missing)
    assert _missing(backfill) == {
        "plots/distributions.svg#chunk_wall": MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME,
    }
    empty = live.model_copy(
        update={"loudness": (), "analysis": live.analysis.model_copy(update={"loudness_values": 0})}
    )
    for facts in (empty, failed):
        assert _svg_body(artifacts.render_waveform_svg(facts, _missing(facts)), "waveform", 1000, 40) == [
            '<text x="8" y="24">missing: no_values</text>'
        ]
    dropped = live.model_copy(update={"segments": live.segments[1:]})
    for facts, reason in ((failed, "duration_missing"), (dropped, "inconsistent")):
        data = artifacts.render_label_timeline_svg(facts, _missing(facts))
        assert _svg_body(data, "label timeline", 1000, 40) == [f'<text x="8" y="24">missing: {reason}</text>']
    data = artifacts.render_distributions_svg(failed, missing)
    assert _svg_body(data, "distributions", 1000, 220) == [
        _SCORE_TITLE,
        '<text x="8" y="50">missing: not_measured</text>',
        _WALL_TITLE,
        '<text x="8" y="160">missing: no_values</text>',
    ]
    data = artifacts.render_distributions_svg(backfill, _missing(backfill))
    assert _svg_body(data, "distributions", 1000, 220)[21:] == [
        _WALL_TITLE,
        '<text x="8" y="160">missing: not_recorded_at_analysis_time</text>',
    ]


def _report(facts: artifacts.ArtifactFacts) -> tuple[bytes, dict[str, bytes]]:
    payload = build_run_payload(facts.analysis)
    missing = _missing(facts)
    svgs = {
        "plots/waveform.svg": artifacts.render_waveform_svg(facts, missing),
        "plots/label_timeline.svg": artifacts.render_label_timeline_svg(facts, missing),
        "plots/distributions.svg": artifacts.render_distributions_svg(facts, missing),
    }
    return artifacts.render_report_html(facts.analysis_key, payload, missing, svgs), svgs


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_report_html_skeleton(facts: artifacts.ArtifactFacts) -> None:
    data, _ = _report(facts)
    report = data.decode("ascii")
    key8 = facts.analysis_key[:8]
    assert report.startswith(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>TrackSync analysis {key8}</title>
<style>body{{font-family:sans-serif;margin:16px}}\
table{{border-collapse:collapse;margin-bottom:12px}}\
th,td{{border:1px solid #999;padding:2px 6px;text-align:left}}</style>
</head>
<body>
<h1>TrackSync analysis {key8}</h1>
""")
    assert report.endswith("""\
<p>Singing score is a classification score. It is not a probability,\
 a singing-time ratio or song-name accuracy.\
 Accuracy metrics are not evaluable without verified labels.</p>
</body>
</html>
""")
    stripped = report.replace(' xmlns="http://www.w3.org/2000/svg"', "").lower()
    for forbidden in ("<script", "href=", "src=", "://", "<img"):
        assert forbidden not in stripped


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_report_html_tables_match_the_summary(facts: artifacts.ArtifactFacts) -> None:
    data, _ = _report(facts)
    payload = build_run_payload(facts.analysis)
    summary = json.loads(artifacts.render_summary_json(facts.analysis_key, payload, _missing(facts)))
    run = {k: summary[k] for k in ("run_kind", "outcome", "schema_version", "artifact_schema_version")}
    run["terminal_at"] = summary["tags"]["tracksync.analysis_terminal_at"]
    run["as_of"] = summary["as_of"]
    tables = {
        "Run": run,
        "Parameters": summary["params"],
        "Metrics": {k: repr(v) for k, v in summary["metrics"].items()},
        "Missing in run": summary["missing"],
        "Missing in artifacts": summary["artifact_missing"],
    }
    sections = data.decode("ascii").split("<h2>")
    for section, (title, expected) in zip(sections[1:6], tables.items(), strict=True):
        heading, *lines = section.splitlines()
        assert heading == f"{title}</h2>"
        if not expected:
            assert lines == ["<p>none</p>"]
            continue
        assert lines[0] == "<table>" and lines[-1] == "</table>"
        rows = []
        for line in lines[1:-1]:
            match = re.fullmatch(r"<tr><th>(.*)</th><td>(.*)</td></tr>", line)
            assert match
            rows.append((html.unescape(match[1]), html.unescape(match[2])))
        assert rows == list(expected.items())


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_report_html_inlines_the_svg_files(facts: artifacts.ArtifactFacts) -> None:
    data, svgs = _report(facts)
    for title, svg in zip(("Waveform", "Label timeline", "Distributions"), svgs.values(), strict=True):
        assert f"<h2>{title}</h2>\n".encode("ascii") + svg.removesuffix(b"\n") in data


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_bundle_has_every_file_in_order(facts: artifacts.ArtifactFacts) -> None:
    bundle = artifacts.build_artifact_bundle(facts)
    assert bundle.analysis_key == facts.analysis_key
    assert len(bundle.files) == 11
    assert tuple((f.path, f.content_type) for f in bundle.files) == artifacts.ARTIFACT_FILES
    for f in bundle.files:
        assert f.sha256 == hashlib.sha256(f.data).hexdigest()
    assert bundle.files[-1].data == artifacts.canonical_json(
        {
            "analysis_key": facts.analysis_key,
            "artifact_schema_version": "1",
            "files": [
                {"bytes": len(f.data), "content_type": f.content_type, "path": f.path, "sha256": f.sha256}
                for f in bundle.files[:-1]
            ],
            "missing": {k: v.value for k, v in bundle.missing.items()},
        }
    )
    assert json.loads(bundle.files[0].data)["artifact_missing"] == bundle.missing
    artifacts.check_artifact_privacy(bundle.files)


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_bundle_is_deterministic_and_regenerates_from_json(facts: artifacts.ArtifactFacts) -> None:
    bundle = artifacts.build_artifact_bundle(facts)
    reversed_rows = facts.model_copy(update={"segments": facts.segments[::-1], "tracks": facts.tracks[::-1]})
    assert artifacts.build_artifact_bundle(facts) == bundle
    assert artifacts.build_artifact_bundle(reversed_rows) == bundle
    assert (
        artifacts.build_artifact_bundle(artifacts.ArtifactFacts.model_validate_json(facts.model_dump_json()))
        == bundle
    )


@pytest.mark.parametrize(
    "facts",
    [
        live_full_artifacts(),
        upload_failed_artifacts(),
        backfill_artifacts(),
        live_full_artifacts().model_copy(update={"segments": (), "tracks": ()}),
        live_full_artifacts().model_copy(
            update={"loudness": LOUDNESS_26[:-1], "singing_score_histogram": None}
        ),
    ],
)
def test_every_artifact_part_is_data_or_one_reason(facts: artifacts.ArtifactFacts) -> None:
    bundle = artifacts.build_artifact_bundle(facts)
    assert bundle.missing == _missing(facts)
    assert set(bundle.missing) <= set(artifacts.ARTIFACT_PARTS)
    files = {f.path: f.data.decode("ascii") for f in bundle.files}
    for part in artifacts.ARTIFACT_PARTS:
        path, _, panel = part.partition("#")
        data = files[path]
        reason = bundle.missing.get(part)
        if path.endswith(".csv"):
            rows = facts.segments if path == "segments.csv" else facts.tracks
            assert len(data.splitlines()) == 1 + (0 if reason else len(rows))
        elif path.endswith(".json"):
            field = "values" if path == "loudness.json" else "counts"
            assert (json.loads(data)[field] is None) == (reason is not None)
            assert json.loads(data)["missing_reason"] == reason
        else:
            if panel:
                data = data.split('y="122"')[int(panel == "chunk_wall")]
            assert ("<rect " in data) == (reason is None)
            assert re.findall(r"missing: ([^<]+)", data) == ([reason.value] if reason else [])


@pytest.mark.parametrize(
    ("unsafe", "message"),
    [
        ("é", "artifact is not printable ascii"),
        ("\t", "artifact is not printable ascii"),
        ("https://x", "artifact contains a url"),
        ("www.example", "artifact contains a url"),
        ("a@b.co", "artifact contains an email address"),
        *(
            (token, "artifact contains active or external content")
            for token in (
                "<script>",
                "<IFRAME",
                "<img",
                "<link",
                "<object",
                "<embed",
                "href=",
                "src=",
                "url(",
                "@import",
                "javascript:",
            )
        ),
        *((cell, "csv cell starts with a formula character") for cell in ("=1+1", "@x", "-1", "+1")),
    ],
)
def test_privacy_check_rejects_unsafe_output(unsafe: str, message: str) -> None:
    files = list(artifacts.build_artifact_bundle(live_full_artifacts()).files)
    assert b"panns@1" in files[2].data
    assert artifacts.SVG_NAMESPACE_ATTR.encode() in files[6].data
    artifacts.check_artifact_privacy(files)
    files[2] = files[2].model_copy(update={"data": f'first,"{unsafe}"'.encode()})
    with pytest.raises(artifacts.ArtifactPrivacyError) as exc:
        artifacts.check_artifact_privacy(files)
    assert str(exc.value) == message


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_bundle_never_echoes_private_sentinels(facts: artifacts.ArtifactFacts) -> None:
    for f in artifacts.build_artifact_bundle(facts).files:
        for token in (
            b"PRIVATE-104",
            b"example.invalid",
            b"source_url",
            b"channel_name",
            b"thumbnail",
            b"email",
        ):
            assert token.lower() not in f.data.lower()
