"""Privacy-safe inputs for tracking run artifacts."""

import csv
import hashlib
import html
import io
import json
import re
from collections.abc import Mapping, Sequence
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictBool, StrictInt, model_validator

from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import (
    SCHEMA_VERSION,
    SEGMENT_LABELS,
    AnalysisFacts,
    Count,
    MissingReason,
    ModelId,
    NonNegativeFloat,
    RunPayload,
    UnitFloat,
    build_run_payload,
)

ARTIFACT_SCHEMA_VERSION = "1"
MAX_SEGMENT_ROWS = 20000
MAX_TRACK_ROWS = 5000
MAX_LOUDNESS_VALUES = 86400
MAX_WAVEFORM_COLUMNS = 2000
LOUDNESS_UNIT = "0-100 per second"
SVG_NAMESPACE_ATTR = 'xmlns="http://www.w3.org/2000/svg"'

# 092 contract 3절 리터럴 그대로(19개, 20칸). 계산하지 않는다. D 대조는 Z4-D.
SCORE_BIN_EDGES: tuple[float, ...] = (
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
)

# (경로, content_type) — 묶음 파일 순서 그대로
ARTIFACT_FILES: tuple[tuple[str, str], ...] = (
    ("summary.json", "application/json"),
    ("config.json", "application/json"),
    ("segments.csv", "text/csv"),
    ("tracks.csv", "text/csv"),
    ("loudness.json", "application/json"),
    ("seg_singing_score_hist.json", "application/json"),
    ("plots/waveform.svg", "image/svg+xml"),
    ("plots/label_timeline.svg", "image/svg+xml"),
    ("plots/distributions.svg", "image/svg+xml"),
    ("report.html", "text/html"),
    ("manifest.json", "application/json"),
)

# artifact 부분 — 각각 "데이터" 또는 "결측 이유 하나"
ARTIFACT_PARTS: tuple[str, ...] = (
    "segments.csv",
    "tracks.csv",
    "loudness.json",
    "seg_singing_score_hist.json",
    "plots/waveform.svg",
    "plots/label_timeline.svg",
    "plots/distributions.svg#singing_score",
    "plots/distributions.svg#chunk_wall",
)

LABEL_COLORS: dict[str, str] = {
    "singing": "#2f855a",
    "humming": "#805ad5",
    "bgm": "#d69e2e",
    "talk": "#3182ce",
}


class _ArtifactInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


AnalysisKey = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]  # 094 keys.analysis_key 출력 형식
Loudness = Annotated[StrictInt, Field(ge=0, le=100)]


class SegmentRow(_ArtifactInput):  # segments 행(병합 뒤). 원문 필드 없음
    start_seconds: NonNegativeFloat
    end_seconds: NonNegativeFloat  # >= start_seconds
    label: Literal["singing", "humming", "bgm", "talk"]
    confidence: UnitFloat | None
    model: ModelId

    @model_validator(mode="after")
    def check_end(self) -> Self:
        if self.end_seconds < self.start_seconds:
            raise ValueError("segment end must not precede its start")
        return self


class TrackRow(_ArtifactInput):  # tracks 행. 제목·아티스트·메모는 있음 여부만
    start_seconds: NonNegativeFloat
    end_seconds: NonNegativeFloat | None  # 있으면 >= start_seconds
    kind: Literal["song", "chapter"]
    method: Literal["manual", "segment", "embedding"]
    singing_score: UnitFloat | None  # tracks.confidence
    title_present: StrictBool
    suggestion_count: Count

    @model_validator(mode="after")
    def check_end(self) -> Self:
        if self.end_seconds is not None and self.end_seconds < self.start_seconds:
            raise ValueError("track end must not precede its start")
        return self


class ScoreHistogramFacts(_ArtifactInput):  # 092 ScoreHistogram, 필드 이름·의미 동일
    counts: tuple[Count, ...]  # 정확히 20개
    missing: Count  # confidence가 None인 후보 수

    @model_validator(mode="after")
    def check_bins(self) -> Self:
        if len(self.counts) != 20:
            raise ValueError("score histogram must have 20 bins")
        return self


class ArtifactFacts(_ArtifactInput):
    analysis: AnalysisFacts  # 102 사실 그대로(구조 검사 포함)
    analysis_key: AnalysisKey
    segments: tuple[SegmentRow, ...]  # <= MAX_SEGMENT_ROWS
    tracks: tuple[TrackRow, ...]  # <= MAX_TRACK_ROWS
    loudness: tuple[Loudness, ...] | None  # source_loudness.values, 행 없음 None. <= MAX_LOUDNESS_VALUES
    singing_score_histogram: ScoreHistogramFacts | None  # 092 score_histogram(후보 confidence)

    @model_validator(mode="after")
    def check_limits(self) -> Self:
        if len(self.segments) > MAX_SEGMENT_ROWS:
            raise ValueError("too many segment rows")
        if len(self.tracks) > MAX_TRACK_ROWS:
            raise ValueError("too many track rows")
        if self.loudness is not None and len(self.loudness) > MAX_LOUDNESS_VALUES:
            raise ValueError("too many loudness values")
        return self


def canonical_json(value: JsonValue) -> bytes:
    text = json.dumps(
        value, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2, separators=(",", ": ")
    )
    return (text + "\n").encode("ascii")


def render_summary_json(
    analysis_key: str, payload: RunPayload, artifact_missing: Mapping[str, MissingReason]
) -> bytes:
    record = payload.record
    return canonical_json(
        {
            "analysis_key": analysis_key,
            "artifact_missing": {key: reason.value for key, reason in artifact_missing.items()},
            "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
            "as_of": record.tags["tracks.as_of"],
            "end_time_ms": payload.end_time_ms,
            "evaluation": {"reason": record.tags["eval.reason"], "status": record.tags["eval.status"]},
            "metrics": {metric.key: metric.value for metric in record.metrics},
            "missing": {key: reason.value for key, reason in payload.missing.items()},
            "opening_tags": {**payload.opening_tags},
            "outcome": payload.outcome.value,
            "params": {**record.params},
            "run_kind": payload.opening_tags["tracksync.run_kind"],
            "schema_version": SCHEMA_VERSION,
            "tags": {**record.tags},
        }
    )


_PARAM_SOURCES = {
    "classifier.model": "db",
    "classifier.checkpoint_sha256": "runtime",
    "device": "runtime",
    "recognition.mode": "runtime",
    "recognition.model": "runtime",
    "recognition.top_k": "runtime",
    "catalog": "runtime",
    "threshold.singing": "code_constant",
    "threshold.speech": "code_constant",
    "smooth_seconds": "code_constant",
    "merge_gap_seconds": "code_constant",
    "min_candidate_seconds": "code_constant",
    "chunk_seconds": "code_constant",
    "chunk_overlap_seconds": "code_constant",
    "chunk_workers": "code_constant",
}


def render_config_json(payload: RunPayload) -> bytes:
    params: dict[str, JsonValue] = {}
    for key, source in _PARAM_SOURCES.items():
        if key in payload.missing:
            params[key] = {"value": None, "source": "missing", "missing": payload.missing[key].value}
        else:
            params[key] = {"value": payload.record.params[key], "source": source, "missing": None}
    return canonical_json({"artifact_schema_version": ARTIFACT_SCHEMA_VERSION, "params": params})


def render_loudness_json(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    reason = artifact_missing.get("loudness.json")
    values = facts.loudness if reason is None else None
    return canonical_json(
        {
            "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
            "missing_reason": reason,
            "unit": LOUDNESS_UNIT,
            "values": list(values) if values is not None else None,
        }
    )


def render_score_histogram_json(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    reason = artifact_missing.get("seg_singing_score_hist.json")
    histogram = facts.singing_score_histogram if reason is None else None
    return canonical_json(
        {
            "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
            "counts": list(histogram.counts) if histogram is not None else None,
            "edges": list(SCORE_BIN_EDGES),
            "input": "tracks.candidate_scores",
            "missing": histogram.missing if histogram is not None else None,
            "missing_reason": reason,
            "unit": "singing classification score (not probability)",
        }
    )


def _score_key(score: float | None) -> tuple[bool, float]:
    return score is None, score or 0.0


def decide_artifact_missing(facts: ArtifactFacts, payload: RunPayload) -> dict[str, MissingReason]:
    missing: dict[str, MissingReason] = {}
    stats = facts.analysis.segments.post_merge.span_statistics
    counts = dict.fromkeys(SEGMENT_LABELS, 0)
    for segment in facts.segments:
        counts[segment.label] += 1
    if any(counts[label] != stats[label].count for label in SEGMENT_LABELS) or {
        row.model for row in facts.segments
    } != set(facts.analysis.classifier.models):
        missing["segments.csv"] = MissingReason.INCONSISTENT

    tracks = facts.analysis.tracks
    scores = [row.singing_score for row in facts.tracks if row.kind == "song" and row.method == "segment"]
    if (
        len(scores) != tracks.candidates
        or sum(row.method == "embedding" for row in facts.tracks) != tracks.auto_titled
        or sum(row.suggestion_count > 0 for row in facts.tracks) != tracks.with_suggestions
        or sum(row.suggestion_count for row in facts.tracks) != tracks.suggestions_total
        or sorted(scores, key=_score_key) != sorted(tracks.candidate_scores, key=_score_key)
    ):
        missing["tracks.csv"] = MissingReason.INCONSISTENT

    length = facts.analysis.loudness_values
    if facts.loudness is None and length is None:
        missing["loudness.json"] = payload.missing["loudness.values"]
    elif facts.loudness is None or len(facts.loudness) != length:
        missing["loudness.json"] = MissingReason.INCONSISTENT

    histogram = facts.singing_score_histogram
    if histogram is None:
        missing["seg_singing_score_hist.json"] = (
            MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME
            if facts.analysis.context.run_kind == RunKind.BACKFILL
            else MissingReason.NOT_MEASURED
        )
    elif sum(histogram.counts) + histogram.missing != len(
        tracks.candidate_scores
    ) or histogram.missing != tracks.candidate_scores.count(None):
        missing["seg_singing_score_hist.json"] = MissingReason.INCONSISTENT

    if "loudness.json" in missing:
        missing["plots/waveform.svg"] = missing["loudness.json"]
    elif facts.loudness == ():
        missing["plots/waveform.svg"] = MissingReason.NO_VALUES
    if payload.missing.get("media.duration_seconds") == MissingReason.DURATION_MISSING:
        missing["plots/label_timeline.svg"] = MissingReason.DURATION_MISSING
    elif "segments.csv" in missing:
        missing["plots/label_timeline.svg"] = missing["segments.csv"]
    if "seg_singing_score_hist.json" in missing:
        missing["plots/distributions.svg#singing_score"] = missing["seg_singing_score_hist.json"]
    if "chunks.wall" in payload.missing:
        missing["plots/distributions.svg#chunk_wall"] = payload.missing["chunks.wall"]
    return dict(sorted(missing.items()))


def prediction_key(analysis_key: str, start_seconds: float, end_seconds: float | None) -> str:
    end = "none" if end_seconds is None else f"{end_seconds:.3f}"
    value = f"{analysis_key}:{start_seconds:.3f}:{end}"
    return hashlib.sha256(value.encode("ascii")).hexdigest()[:16]


def _sorted_segments(facts: ArtifactFacts) -> list[SegmentRow]:
    return sorted(
        facts.segments,
        key=lambda r: (
            r.start_seconds,
            r.end_seconds,
            SEGMENT_LABELS.index(r.label),
            *_score_key(r.confidence),
            r.model,
        ),
    )


def render_segments_csv(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(("start_seconds", "end_seconds", "label", "confidence", "model"))
    if "segments.csv" not in artifact_missing:
        for row in _sorted_segments(facts):
            writer.writerow((row.start_seconds, row.end_seconds, row.label, row.confidence, row.model))
    return buf.getvalue().encode("ascii")


def render_tracks_csv(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        (
            "prediction_key",
            "start_seconds",
            "end_seconds",
            "kind",
            "method",
            "singing_score",
            "title_present",
            "suggestion_count",
        )
    )
    if "tracks.csv" not in artifact_missing:
        for row in sorted(
            facts.tracks,
            key=lambda r: (
                r.start_seconds,
                r.end_seconds is None,
                r.end_seconds or 0.0,
                r.kind,
                r.method,
                *_score_key(r.singing_score),
                r.title_present,
                r.suggestion_count,
            ),
        ):
            writer.writerow(
                (
                    prediction_key(facts.analysis_key, row.start_seconds, row.end_seconds),
                    row.start_seconds,
                    row.end_seconds,
                    row.kind,
                    row.method,
                    row.singing_score,
                    str(row.title_present).lower(),
                    row.suggestion_count,
                )
            )
    return buf.getvalue().encode("ascii")


def _svg(name: str, width: int, height: int, body: list[str]) -> bytes:
    opening = (
        f'<svg {SVG_NAMESPACE_ATTR} viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{name}">'
    )
    return "\n".join([opening, *body, "</svg>", ""]).encode("ascii")


def _missing_text(y: int, reason: MissingReason) -> str:
    return f'<text x="8" y="{y}">missing: {reason.value}</text>'


def render_waveform_svg(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    if reason := artifact_missing.get("plots/waveform.svg"):
        return _svg("waveform", 1000, 40, [_missing_text(24, reason)])
    values = facts.loudness
    assert values
    n = len(values)
    columns = min(n, MAX_WAVEFORM_COLUMNS)
    lines = [
        f'<svg {SVG_NAMESPACE_ATTR} viewBox="0 0 {columns} 100" width="1000" height="120" '
        'role="img" aria-label="waveform" preserveAspectRatio="none">'
    ]
    for i in range(columns):
        band = sorted(values[i * n // columns : (i + 1) * n // columns])
        low, median, high = band[0], band[(len(band) - 1) // 2], band[-1]
        lines.append(f'<rect x="{i}" y="{100 - high}" width="1" height="{high - low}" fill="#9aa5b1"/>')
        lines.append(f'<rect x="{i}" y="{100 - median}" width="1" height="1" fill="#1f2933"/>')
    return "\n".join([*lines, "</svg>", ""]).encode("ascii")


def render_label_timeline_svg(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    if reason := artifact_missing.get("plots/label_timeline.svg"):
        return _svg("label timeline", 1000, 40, [_missing_text(24, reason)])
    duration = facts.analysis.duration_seconds
    assert duration is not None
    rows = _sorted_segments(facts)
    body = []
    for r, label in enumerate(SEGMENT_LABELS):
        body.append(f'<text x="0" y="{r * 20 + 13}">{label}</text>')
        for row in rows:
            if row.label != label or row.start_seconds >= duration:
                continue
            x0 = row.start_seconds / duration * 1000
            x1 = min(row.end_seconds, duration) / duration * 1000
            body.append(
                f'<rect x="{100 + x0:.3f}" y="{r * 20 + 2}" width="{x1 - x0:.3f}" '
                f'height="16" fill="{LABEL_COLORS[label]}"/>'
            )
    return _svg("label timeline", 1100, 80, body)


def _bars(values: tuple[float, ...], baseline: int, width: float, color: str) -> list[str]:
    step = 1000 / len(values)
    peak = max(values)
    lines = []
    for i, value in enumerate(values):
        h = value / peak * 80 if peak else 0.0
        lines.append(
            f'<rect x="{i * step:.3f}" y="{baseline - h:.3f}" width="{width:.3f}" '
            f'height="{h:.3f}" fill="{color}"/>'
        )
    return lines


def render_distributions_svg(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes:
    body = ['<text x="0" y="12">singing classification score (not probability)</text>']
    if reason := artifact_missing.get("plots/distributions.svg#singing_score"):
        body.append(_missing_text(50, reason))
    else:
        histogram = facts.singing_score_histogram
        assert histogram is not None
        body.extend(_bars(histogram.counts, 100, 48, "#2f855a"))
    body.append('<text x="0" y="122">chunk wall seconds (submit to result)</text>')
    if reason := artifact_missing.get("plots/distributions.svg#chunk_wall"):
        body.append(_missing_text(160, reason))
    else:
        wall = facts.analysis.chunks.wall_seconds
        assert wall
        body.extend(_bars(tuple(sorted(wall)), 210, 1000 / len(wall) * 0.9, "#3182ce"))
    return _svg("distributions", 1000, 220, body)


def _html_table(rows: Mapping[str, str]) -> str:
    if not rows:
        return "<p>none</p>"
    lines = [
        f"<tr><th>{html.escape(key, quote=True)}</th><td>{html.escape(value, quote=True)}</td></tr>"
        for key, value in rows.items()
    ]
    return "\n".join(["<table>", *lines, "</table>"])


def render_report_html(
    analysis_key: str,
    payload: RunPayload,
    artifact_missing: Mapping[str, MissingReason],
    svgs: Mapping[str, bytes],
) -> bytes:
    record = payload.record
    key8 = html.escape(analysis_key[:8], quote=True)
    run = {
        "run_kind": payload.opening_tags["tracksync.run_kind"],
        "outcome": payload.outcome.value,
        "schema_version": SCHEMA_VERSION,
        "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
        "terminal_at": record.tags["tracksync.analysis_terminal_at"],
        "as_of": record.tags["tracks.as_of"],
    }
    metrics = {m.key: repr(m.value) for m in sorted(record.metrics, key=lambda m: m.key)}
    missing = {k: v.value for k, v in sorted(payload.missing.items())}
    parts = {k: v.value for k, v in sorted(artifact_missing.items())}

    def inline(path: str) -> str:
        return svgs[path].decode("ascii").removesuffix("\n")

    return f"""<!doctype html>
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
<h2>Run</h2>
{_html_table(run)}
<h2>Parameters</h2>
{_html_table(dict(sorted(record.params.items())))}
<h2>Metrics</h2>
{_html_table(metrics)}
<h2>Missing in run</h2>
{_html_table(missing)}
<h2>Missing in artifacts</h2>
{_html_table(parts)}
<h2>Waveform</h2>
{inline("plots/waveform.svg")}
<h2>Label timeline</h2>
{inline("plots/label_timeline.svg")}
<h2>Distributions</h2>
{inline("plots/distributions.svg")}
<p>Singing score is a classification score. It is not a probability,\
 a singing-time ratio or song-name accuracy.\
 Accuracy metrics are not evaluable without verified labels.</p>
</body>
</html>
""".encode("ascii")


class ArtifactFile(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    path: str
    content_type: str
    data: bytes
    sha256: str


class ArtifactBundle(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    analysis_key: str
    files: tuple[ArtifactFile, ...]
    missing: dict[str, MissingReason]


class ArtifactPrivacyError(ValueError): ...


_ACTIVE_CONTENT = (
    "<script",
    "<iframe",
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


def check_artifact_privacy(files: Sequence[ArtifactFile]) -> None:
    for file in files:
        if re.search(rb"[^\n\x20-\x7e]", file.data):
            raise ArtifactPrivacyError("artifact is not printable ascii")
        text = file.data.decode("ascii").replace(SVG_NAMESPACE_ATTR, "")
        lower = text.lower()
        if "://" in lower or "www." in lower:
            raise ArtifactPrivacyError("artifact contains a url")
        if re.search(r"[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+", lower):
            raise ArtifactPrivacyError("artifact contains an email address")
        if any(token in lower for token in _ACTIVE_CONTENT):
            raise ArtifactPrivacyError("artifact contains active or external content")
        if file.path.endswith(".csv"):
            for row in csv.reader(io.StringIO(text)):
                if any(cell.startswith(("=", "+", "-", "@")) for cell in row):
                    raise ArtifactPrivacyError("csv cell starts with a formula character")


def _artifact_file(path: str, content_type: str, data: bytes) -> ArtifactFile:
    return ArtifactFile(
        path=path, content_type=content_type, data=data, sha256=hashlib.sha256(data).hexdigest()
    )


def build_artifact_bundle(facts: ArtifactFacts) -> ArtifactBundle:
    payload = build_run_payload(facts.analysis)
    missing = decide_artifact_missing(facts, payload)
    svgs = {
        "plots/waveform.svg": render_waveform_svg(facts, missing),
        "plots/label_timeline.svg": render_label_timeline_svg(facts, missing),
        "plots/distributions.svg": render_distributions_svg(facts, missing),
    }
    contents = {
        "summary.json": render_summary_json(facts.analysis_key, payload, missing),
        "config.json": render_config_json(payload),
        "segments.csv": render_segments_csv(facts, missing),
        "tracks.csv": render_tracks_csv(facts, missing),
        "loudness.json": render_loudness_json(facts, missing),
        "seg_singing_score_hist.json": render_score_histogram_json(facts, missing),
        **svgs,
        "report.html": render_report_html(facts.analysis_key, payload, missing, svgs),
    }
    files = tuple(_artifact_file(path, mime, contents[path]) for path, mime in ARTIFACT_FILES[:-1])
    manifest = canonical_json(
        {
            "analysis_key": facts.analysis_key,
            "artifact_schema_version": ARTIFACT_SCHEMA_VERSION,
            "files": [
                {
                    "bytes": len(file.data),
                    "content_type": file.content_type,
                    "path": file.path,
                    "sha256": file.sha256,
                }
                for file in files
            ],
            "missing": {part: reason.value for part, reason in missing.items()},
        }
    )
    files += (_artifact_file(*ARTIFACT_FILES[-1], manifest),)
    check_artifact_privacy(files)
    return ArtifactBundle(analysis_key=facts.analysis_key, files=files, missing=missing)
