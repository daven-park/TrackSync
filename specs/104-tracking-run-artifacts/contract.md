# 104 계약

1~10절은 **확정**이며 T1~T7의 기준이다. 11절은 후속 연동 기록으로 이 스펙의 완료 조건이 아니다.
값·이름·문구·서명·템플릿은 구현에서 그대로 복사한다.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/artifacts.py` (새 파일, 089 1절 이름) | 입력 모델, 부분 결측 결정, 렌더러, 묶음·매니페스트, 출력 검사 | T1~T7 |
| `tests/tracking_artifact_fixtures.py` (새 테스트 도우미) | 합성 입력 `live_full_artifacts()`·`upload_failed_artifacts()`·`backfill_artifacts()` (10절) | T1 |
| `tests/test_tracking_artifacts.py` | unit | T1~T7 |

- `artifacts.py`가 import하는 것: 표준 라이브러리(`csv`, `hashlib`, `html`, `io`, `json`, `math`, `re`, `collections.abc`, `typing`), pydantic,
  `setlister.tracking.payload`의 공개 이름(`AnalysisFacts`, `RunPayload`, `MissingReason`, `SEGMENT_LABELS`, `SCHEMA_VERSION`, `build_run_payload`, `ModelId`, `UnitFloat`, `NonNegativeFloat`, `Count`),
  `setlister.tracking.outbox`의 `RunKind`. **그 밖의 `setlister.*`는 import하지 않는다**(`db`·`ingest`·`segmentation`·`recognition`·`api`·`tracklist`, 같은 패키지의 `rest`·`sender`·`lifecycle`·`recorder`·`batch`·`keys`·`config`).
  T1 테스트가 `ast`로 확인한다.
- `payload.py`·`outbox.py`와 089·094·099·101·102의 모든 모듈·테스트·도우미(`tests/tracking_payload_fixtures.py` 포함), `tests/test_architecture.py`, `tests/conftest.py`는 **수정하지 않는다**(102 도우미는 import만).
- 시계·난수·환경 변수·파일·네트워크를 읽거나 쓰지 않는다. 바이트는 메모리에서만 만든다. 새 의존성·락파일 변경 없음.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 구현이 하나뿐인 Protocol·추상 클래스를 만들지 않는다. 모든 모델은 `ConfigDict(frozen=True, extra="forbid")`.

## 2. 상수

```python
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
```

`LABEL_COLORS`의 키 순서는 `SEGMENT_LABELS`와 같다(T5 테스트가 확인).

## 3. 입력 모델 (T1)

```python
AnalysisKey = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]  # 094 keys.analysis_key 출력 형식
Loudness = Annotated[StrictInt, Field(ge=0, le=100)]


class SegmentRow(BaseModel):  # segments 행(병합 뒤). 원문 필드 없음
    start_seconds: NonNegativeFloat
    end_seconds: NonNegativeFloat  # >= start_seconds
    label: Literal["singing", "humming", "bgm", "talk"]
    confidence: UnitFloat | None
    model: ModelId


class TrackRow(BaseModel):  # tracks 행. 제목·아티스트·메모는 있음 여부만
    start_seconds: NonNegativeFloat
    end_seconds: NonNegativeFloat | None  # 있으면 >= start_seconds
    kind: Literal["song", "chapter"]
    method: Literal["manual", "segment", "embedding"]
    singing_score: UnitFloat | None  # tracks.confidence
    title_present: bool
    suggestion_count: Count


class ScoreHistogramFacts(BaseModel):  # 092 ScoreHistogram, 필드 이름·의미 동일
    counts: tuple[Count, ...]  # 정확히 20개
    missing: Count  # confidence가 None인 후보 수


class ArtifactFacts(BaseModel):
    analysis: AnalysisFacts  # 102 사실 그대로(구조 검사 포함)
    analysis_key: AnalysisKey
    segments: tuple[SegmentRow, ...]  # <= MAX_SEGMENT_ROWS
    tracks: tuple[TrackRow, ...]  # <= MAX_TRACK_ROWS
    loudness: tuple[Loudness, ...] | None  # source_loudness.values, 행 없음 None. <= MAX_LOUDNESS_VALUES
    singing_score_histogram: ScoreHistogramFacts | None  # 092 score_histogram(후보 confidence)
```

`bool`은 int·float 자리에 받지 않는다(102 `StrictInt`·`StrictFloat`). `title_present`만 `StrictBool`이다.

**구조 검사**(`ValidationError`, 모델 생성 시점). 문구는 고정이며 값 원문을 넣지 않는다.

| 조건 | 문구 |
|---|---|
| `SegmentRow.end_seconds < start_seconds` | `segment end must not precede its start` |
| `TrackRow.end_seconds`가 있고 `< start_seconds` | `track end must not precede its start` |
| `counts` 길이 ≠ 20 | `score histogram must have 20 bins` |
| 구간 행 > `MAX_SEGMENT_ROWS` | `too many segment rows` |
| 트랙 행 > `MAX_TRACK_ROWS` | `too many track rows` |
| 음량 값 > `MAX_LOUDNESS_VALUES` | `too many loudness values` |

입력 모델 필드 집합에 제목·URL·채널·썸네일·이메일·메모·곡명·아티스트·사용자 id·분석(source) id가 없다. `extra="forbid"`라 넣으면 거절된다(AC-1).
사실끼리의 교차 일치(행 수 등)는 여기서 검사하지 않는다 — 4절 부분 결측으로 낮춘다.

## 4. 부분 결측 결정 (T3~T5가 채우고 T7이 고정)

```python
def decide_artifact_missing(facts: ArtifactFacts, payload: RunPayload) -> dict[str, MissingReason]: ...
```

`payload`는 `build_run_payload(facts.analysis)`의 결과다. 반환은 결측인 부분만, 키 오름차순 dict. 부분마다 아래 순서로 **처음 맞는 이유 하나**.

| 부분 | 결측 규칙(위에서부터) |
|---|---|
| `segments.csv` | 라벨마다 행 수 ≠ `analysis.segments.post_merge.span_statistics[label].count`, 또는 행 `model` 집합 ≠ `set(analysis.classifier.models)` → `inconsistent` |
| `tracks.csv` | 아래 **트랙 검사** 하나라도 어김 → `inconsistent` |
| `loudness.json` | `loudness`·`analysis.loudness_values` 둘 다 None → `payload.missing["loudness.values"]`(102 규칙상 `no_values`). 하나만 None 또는 `len(loudness) ≠ loudness_values` → `inconsistent` |
| `seg_singing_score_hist.json` | 히스토그램 None → 실시간 `not_measured`, 소급 `not_recorded_at_analysis_time`. `sum(counts) + missing ≠ len(candidate_scores)` 또는 `missing ≠ candidate_scores의 None 수` → `inconsistent` |
| `plots/waveform.svg` | `loudness.json`이 결측이면 같은 이유. 음량이 `()`이면 `no_values` |
| `plots/label_timeline.svg` | `payload.missing.get("media.duration_seconds") == duration_missing` → `duration_missing`. `segments.csv`가 결측이면 같은 이유 |
| `plots/distributions.svg#singing_score` | `seg_singing_score_hist.json`과 같은 이유 |
| `plots/distributions.svg#chunk_wall` | `payload.missing.get("chunks.wall")`(102 규칙: 실시간 None `not_measured`, `()` `no_values`, 소급 `not_recorded_at_analysis_time`) |

**트랙 검사**(`t = analysis.tracks`): `kind=song`·`method=segment` 행 수 = `t.candidates`, `method=embedding` 행 수 = `t.auto_titled`,
`suggestion_count > 0` 행 수 = `t.with_suggestions`, `Σ suggestion_count = t.suggestions_total`,
후보 행(`song`·`segment`)의 `singing_score` 다중집합 = `t.candidate_scores` 다중집합(정렬 키 `(x is None, x or 0.0)`로 정렬한 목록 비교).

**완전성 규칙(R5)**: 부분이 결측이면 그 부분에 데이터를 내지 않는다(표는 머리글만, JSON은 `null`, SVG 칸은 결측 글자). 결측이 아니면 데이터를 낸다(빈 목록도 데이터).

## 5. JSON 파일 (T2, T4)

```python
def canonical_json(value: JsonValue) -> bytes: ...
```

`json.dumps(value, ensure_ascii=True, allow_nan=False, sort_keys=True, indent=2, separators=(",", ": ")) + "\n"`을 ASCII로 인코딩. `JsonValue`는 pydantic의 `JsonValue`.
float는 `json`의 `float.__repr__`로 나가 왕복 값이 같다(반올림 없음).

**`summary.json`** — `render_summary_json(analysis_key: str, payload: RunPayload, artifact_missing: Mapping[str, MissingReason]) -> bytes`

```text
{
  "analysis_key": <키>,
  "artifact_missing": {<부분>: <이유>},
  "artifact_schema_version": "1",
  "as_of": record.tags["tracks.as_of"],
  "end_time_ms": payload.end_time_ms,
  "evaluation": {"reason": record.tags["eval.reason"], "status": record.tags["eval.status"]},
  "metrics": {<m.key>: <m.value>},
  "missing": {<단위>: <이유>},          # payload.missing 그대로
  "opening_tags": payload.opening_tags,
  "outcome": payload.outcome.value,
  "params": record.params,
  "run_kind": payload.opening_tags["tracksync.run_kind"],
  "schema_version": SCHEMA_VERSION,
  "tags": record.tags
}
```

최상위 키는 이 14개뿐이다. **값 보존(R3)**: `json.loads` 결과의 `params`·`tags`·`opening_tags`는 `payload`의 dict와 `==`, `metrics`는 `{m.key: m.value}`와 `==`(float 동일), `missing`은 `{k: v.value}`와 `==`.
`analysis_key`는 094 익명 키(이미 Run 태그)이며 source id가 아니다.

**`config.json`** — `render_config_json(payload: RunPayload) -> bytes`

```text
{"artifact_schema_version": "1", "params": {<키>: {"missing": <이유|null>, "source": <출처>, "value": <문자열|null>}}}
```

102 파라미터 단위 15개(`classifier.model` … `catalog`) **모두** 나온다. 값이 있으면 `value = record.params[키]`, `missing = null`, 출처는 아래 표. 결측이면 `value = null`, `source = "missing"`, `missing = payload.missing[키]`.

| 출처 | 키 |
|---|---|
| `db` | `classifier.model`(병합 뒤 `segments.model` 고유값) |
| `runtime` | `classifier.checkpoint_sha256`, `device`, `recognition.mode`, `recognition.model`, `recognition.top_k`, `catalog` |
| `code_constant` | `threshold.singing`, `threshold.speech`, `smooth_seconds`, `merge_gap_seconds`, `min_candidate_seconds`, `chunk_seconds`, `chunk_overlap_seconds`, `chunk_workers` |
| `missing` | 결측인 키(위 표보다 먼저) |

**`loudness.json`** — `render_loudness_json(facts, artifact_missing) -> bytes`

`{"artifact_schema_version": "1", "missing_reason": <이유|null>, "unit": "0-100 per second", "values": [<int>…] | null}`. 결측이면 `values=null`·`missing_reason=이유`.

**`seg_singing_score_hist.json`** — `render_score_histogram_json(facts, artifact_missing) -> bytes`

`{"artifact_schema_version": "1", "counts": [<20개>] | null, "edges": [<SCORE_BIN_EDGES 19개>], "input": "tracks.candidate_scores", "missing": <int|null>, "missing_reason": <이유|null>, "unit": "singing classification score (not probability)"}`.
`edges`는 결측이어도 항상 있다. 결측이면 `counts`·`missing`이 `null`. `missing`(정수)은 092 이름(점수 None 후보 수)이고 `missing_reason`은 artifact 결측 이유다.

## 6. 표 (T3)

```python
def prediction_key(analysis_key: str, start_seconds: float, end_seconds: float | None) -> str: ...
def render_segments_csv(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes: ...
def render_tracks_csv(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes: ...
```

- `prediction_key` = `sha256(f"{analysis_key}:{start:.3f}:{end}".encode("ascii")).hexdigest()[:16]`, `end`는 `f"{end_seconds:.3f}"` 또는 `none`(089 10절, end None 표기 확정). 같은 시각의 행은 같은 키를 가질 수 있다(X6-Eval이 다룸).
- `csv.writer(buf, lineterminator="\n")`, 따옴표 규칙 기본(`QUOTE_MINIMAL` — 실제 값에 쉼표·따옴표가 없어 따옴표가 나오지 않는다). ASCII 인코딩.
- 숫자: float는 `repr(float(x))`(예 `0.0`, `25.4`, `0.42`), int는 `str`. None은 빈 칸. bool은 `true`/`false`.
- 부분이 결측이면 머리글 한 줄만 쓴다.

| 파일 | 머리글(순서 그대로) | 정렬 키(전순서 — 입력 순서 무관) |
|---|---|---|
| `segments.csv` | `start_seconds,end_seconds,label,confidence,model` | `(start, end, SEGMENT_LABELS.index(label), confidence is None, confidence or 0.0, model)` |
| `tracks.csv` | `prediction_key,start_seconds,end_seconds,kind,method,singing_score,title_present,suggestion_count` | `(start, end is None, end or 0.0, kind, method, score is None, score or 0.0, title_present, suggestion_count)` |

`tracks.csv`에는 모든 트랙(후보·수동·챕터)이 나온다. 제목·아티스트·메모 원문은 `title_present`로만 드러난다(R1).

## 7. SVG (T5)

```python
def render_waveform_svg(facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]) -> bytes: ...
def render_label_timeline_svg(
    facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]
) -> bytes: ...
def render_distributions_svg(
    facts: ArtifactFacts, artifact_missing: Mapping[str, MissingReason]
) -> bytes: ...
```

공통: 줄마다 `\n`으로 끝나고, 요소 사이 다른 공백 없음. `f(v) = f"{v:.3f}"`. 속성 순서는 아래 그대로. ASCII. `<style>`·`<script>`·`href`·외부 참조 없음.
여는 줄 `<svg {SVG_NAMESPACE_ATTR} viewBox="{vb}" width="{w}" height="{h}" role="img" aria-label="{name}">`, 닫는 줄 `</svg>`.
**결측 SVG**(파일 전체가 결측): viewBox `0 0 1000 40`, width `1000`, height `40`, 본문 `<text x="8" y="24">missing: {이유}</text>` 한 줄.

**파형** (`aria-label="waveform"`) — 음량 N개(1 이상), 열 수 `C = min(N, 2000)`. 여는 줄만 공통형과 달리 끝에 속성 하나를 더한다:
`<svg {SVG_NAMESPACE_ATTR} viewBox="0 0 {C} 100" width="1000" height="120" role="img" aria-label="waveform" preserveAspectRatio="none">`.
열 i(0부터): `lo = i*N//C`, `hi = (i+1)*N//C`, `band = sorted(values[lo:hi])`, `mn = band[0]`, `md = band[(len(band)-1)//2]`(하위 중앙값), `mx = band[-1]`. 열마다 두 줄:
`<rect x="{i}" y="{100-mx}" width="1" height="{mx-mn}" fill="#9aa5b1"/>` 다음 `<rect x="{i}" y="{100-md}" width="1" height="1" fill="#1f2933"/>`. 정수만 쓴다.

**분류 타임라인** (`aria-label="label timeline"`) — viewBox `0 0 1100 80`, width `1100`, height `80`. D = `analysis.duration_seconds`(결측이 아니므로 유효).
라벨 r(`SEGMENT_LABELS` 순서, 0부터)마다 먼저 `<text x="0" y="{r*20+13}">{label}</text>`, 이어서 그 라벨 구간을 `segments.csv` 정렬 순서로:
`start >= D`이면 건너뛰고, 아니면 `x0 = start/D*1000`, `x1 = min(end, D)/D*1000` →
`<rect x="{f(100+x0)}" y="{r*20+2}" width="{f(x1-x0)}" height="16" fill="{LABEL_COLORS[label]}"/>`.
예(LIVE_FULL singing 0–5): `<rect x="100.000" y="2" width="196.850" height="16" fill="#2f855a"/>`. 허밍 26–27은 `start >= 25.4`라 그리지 않는다.

**분포** (`aria-label="distributions"`) — viewBox `0 0 1000 220`, width `1000`, height `220`. 두 칸을 이 순서로:

1. 가창 점수 칸: `<text x="0" y="12">singing classification score (not probability)</text>`. 결측이면 `<text x="8" y="50">missing: {이유}</text>`.
   아니면 칸 i(0~19): `m = max(counts)`, `h = counts[i]/m*80`(m=0이면 0.0) → `<rect x="{f(i*50)}" y="{f(100-h)}" width="48.000" height="{f(h)}" fill="#2f855a"/>`.
2. 청크 시간 칸: `<text x="0" y="122">chunk wall seconds (submit to result)</text>`. 결측이면 `<text x="8" y="160">missing: {이유}</text>`.
   아니면 `v = sorted(chunks.wall_seconds)`, n개, `bw = 1000/n`, `m = max(v)`, 막대 j: `h = v[j]/m*80`(m=0이면 0.0) →
   `<rect x="{f(j*bw)}" y="{f(210-h)}" width="{f(bw*0.9)}" height="{f(h)}" fill="#3182ce"/>`.

분포 파일은 두 칸이 모두 결측이어도 결측 SVG가 아니라 이 뼈대에 결측 글자 두 개다.

## 8. HTML 리포트 (T6)

```python
def render_report_html(
    analysis_key: str,
    payload: RunPayload,
    artifact_missing: Mapping[str, MissingReason],
    # 키: "plots/waveform.svg", "plots/label_timeline.svg", "plots/distributions.svg"
    svgs: Mapping[str, bytes],
) -> bytes: ...
```

아래 뼈대를 줄 그대로 쓴다(`{…}`만 채움, 모든 채움 값은 `html.escape(…, quote=True)`). SVG는 파일 바이트를 ASCII로 디코딩해 끝 `\n`만 뗀 채 그대로 넣는다(이스케이프 안 함).

```text
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>TrackSync analysis {key8}</title>
<style>body{font-family:sans-serif;margin:16px}table{border-collapse:collapse;margin-bottom:12px}th,td{border:1px solid #999;padding:2px 6px;text-align:left}</style>
</head>
<body>
<h1>TrackSync analysis {key8}</h1>
<h2>Run</h2>
{표: run_kind, outcome, schema_version, artifact_schema_version, terminal_at, as_of}
<h2>Parameters</h2>
{표: record.params 키 오름차순}
<h2>Metrics</h2>
{표: 지표 키 오름차순, 값 repr(value)}
<h2>Missing in run</h2>
{표: payload.missing 키 오름차순}
<h2>Missing in artifacts</h2>
{표: artifact_missing 키 오름차순}
<h2>Waveform</h2>
{plots/waveform.svg}
<h2>Label timeline</h2>
{plots/label_timeline.svg}
<h2>Distributions</h2>
{plots/distributions.svg}
<p>Singing score is a classification score. It is not a probability, a singing-time ratio or song-name accuracy. Accuracy metrics are not evaluable without verified labels.</p>
</body>
</html>
```

- `key8 = analysis_key[:8]`. `terminal_at = record.tags["tracksync.analysis_terminal_at"]`, `as_of = record.tags["tracks.as_of"]`, `schema_version = SCHEMA_VERSION`.
- 표: `<table>` 줄, 행마다 `<tr><th>{키}</th><td>{값}</td></tr>` 한 줄, `</table>` 줄. 행이 0개면 표 대신 `<p>none</p>` 한 줄.
- 지표 값은 `repr(m.value)` — `summary.json`의 JSON 숫자 표기와 같다.

## 9. 묶음·매니페스트·출력 검사 (T7)

```python
class ArtifactFile(BaseModel):  # frozen, extra forbid
    path: str
    content_type: str
    data: bytes
    sha256: str  # data의 SHA-256 hex


class ArtifactBundle(BaseModel):  # frozen, extra forbid
    analysis_key: str
    files: tuple[ArtifactFile, ...]  # ARTIFACT_FILES 순서, 정확히 11개
    missing: dict[str, MissingReason]  # decide_artifact_missing 결과


class ArtifactPrivacyError(ValueError): ...


def build_artifact_bundle(facts: ArtifactFacts) -> ArtifactBundle: ...
def check_artifact_privacy(files: Sequence[ArtifactFile]) -> None: ...
```

**`build_artifact_bundle`**: `payload = build_run_payload(facts.analysis)` → `missing = decide_artifact_missing(facts, payload)` → 5~8절 렌더러로 앞 10개 파일 →
`manifest.json` → `check_artifact_privacy(files)`(잡지 않는다 — 예외는 빌더 버그, 호출자 Z2·Z5가 넓게 잡아 artifact만 건너뛴다) → 묶음. `payload`의 예외(102 `PayloadAllowlistError`)도 잡지 않는다.

**`manifest.json`**: `canonical_json({"analysis_key": 키, "artifact_schema_version": "1", "files": [{"bytes": len, "content_type": …, "path": …, "sha256": …} — 앞 10개 순서], "missing": {부분: 이유}})`. 자기 자신은 목록에 없다.

**출력 검사** — 파일 순서대로, 파일마다 규칙 순서대로 보고 처음 어긴 문구로 `ArtifactPrivacyError`. 문구에 경로·내용을 넣지 않는다.
검사 텍스트 = `data`를 ASCII로 디코딩해 `SVG_NAMESPACE_ATTR`를 모두 지운 문자열(규칙 2~4는 소문자로 바꿔 본다).

| # | 조건 | 문구 |
|---|---|---|
| 1 | 바이트가 `\n` 또는 0x20~0x7E 밖(디코딩 실패 포함) | `artifact is not printable ascii` |
| 2 | `://` 또는 `www.` 포함 | `artifact contains a url` |
| 3 | 정규식 `[a-z0-9._%+-]+@[a-z0-9-]+(\.[a-z0-9-]+)+` 일치 | `artifact contains an email address` |
| 4 | `<script`, `<iframe`, `<img`, `<link`, `<object`, `<embed`, `href=`, `src=`, `url(`, `@import`, `javascript:` 중 하나 포함 | `artifact contains active or external content` |
| 5 | 경로가 `.csv`로 끝나고, 어떤 칸이 `=`, `+`, `-`, `@` 중 하나로 시작 | `csv cell starts with a formula character` |

`ModelId`(`panns@1`)는 `@` 뒤에 점이 올 수 없어 3번에 걸리지 않는다. CSP 메타의 `default-src 'none'`은 `src=`가 아니다.

**결정성(R6)**: 같은 사실 → 같은 묶음(`==`). 행 순서를 바꾼 사실 → 같은 묶음. `ArtifactFacts.model_validate_json(facts.model_dump_json())` → 같은 묶음.
이 성질이 재시도 복구의 바탕이다(11절 Z5-Spool): 종료 시점 사실 JSON만 남아 있으면 오디오·현재 앱 DB 없이 같은 바이트를 다시 만든다.

## 10. 합성 입력 (T1이 만들고 T2~T7이 쓴다)

`tests/tracking_artifact_fixtures.py`. 102 도우미 `tests/tracking_payload_fixtures.py`의 `live_full_facts()`·`upload_failed_facts()`·`backfill_facts()`·`T0`를 import해 쓴다(수정하지 않음).
실제 DB·실제 분석 값·연구 기록을 쓰지 않는다. 매번 새 객체를 돌려준다.

```python
LIVE_KEY = "0123456789abcdef" * 2  # 102 T7과 같은 키
UPLOAD_KEY = "1" * 32
BACKFILL_KEY = "2" * 32
LOUDNESS_26 = tuple((i * 7) % 101 for i in range(26))
```

**F1 구간 행**(092 4절 F1 구간, model `panns@1`): singing 0–5 (0.3), singing 8–30 (0.5), talk 10–15, bgm 12–14, talk 14–16, humming 26–27, bgm 6–7, talk 6.5–7.5 (괄호 없으면 confidence None).
라벨별 행 수 singing 2·humming 1·bgm 2·talk 3 = 102 F1 `span_statistics.count`.

| 입력 | analysis | key | segments | tracks | loudness | histogram |
|---|---|---|---|---|---|---|
| `live_full_artifacts()` | `live_full_facts()` | LIVE_KEY | F1 행 8개(위 순서 그대로) | (0.0, 5.0, song, segment, 0.42, False, 0), (8.0, 25.4, song, segment, 0.9, False, 3), (0.0, None, chapter, manual, None, True, 0) | LOUDNESS_26 | counts 칸 8·18이 1, 나머지 0, missing 0 |
| `upload_failed_artifacts()` | `upload_failed_facts()` | UPLOAD_KEY | () | () | None | None |
| `backfill_artifacts()` | `backfill_facts()` | BACKFILL_KEY | F1 행 8개 | (0.0, 5.0, song, segment, 0.42, False, 0), (8.0, 25.4, song, segment, None, False, 3), (0.0, None, chapter, manual, None, True, 0) | LOUDNESS_26 | counts 칸 8이 1, 나머지 0, missing 1 |

(트랙 튜플 순서: start, end, kind, method, singing_score, title_present, suggestion_count.) 칸 번호는 `bisect_right(SCORE_BIN_EDGES, score)`: 0.42 → 8, 0.9 → 18(설계 검산, 구현은 계산하지 않음).

**기대값 요점**

- LIVE_FULL: `decide_artifact_missing` = `{}`. `segments.csv` 첫 행 `0.0,5.0,singing,0.3,panns@1`, 둘째 `6.0,7.0,bgm,,panns@1`, 마지막 `26.0,27.0,humming,,panns@1`(9줄 = 머리글 + 8).
  `tracks.csv` 행 순서 (0.0, 5.0 후보) → (0.0, 빈 끝, chapter, manual, 빈 점수, `true`, 0) → (8.0, 25.4, …, `0.9`, `false`, 3). 파형 26열. 타임라인 singing 첫 막대 위 예시와 같다.
- UPLOAD_FAILED: `{"loudness.json": no_values, "plots/distributions.svg#chunk_wall": no_values, "plots/distributions.svg#singing_score": not_measured, "plots/label_timeline.svg": duration_missing, "plots/waveform.svg": no_values, "seg_singing_score_hist.json": not_measured}`(6개). 두 CSV는 머리글만이지만 결측이 아니다(행 0개 = 사실 0개).
  `config.json`: `classifier.model` `missing/no_values`, 인식 4개 `missing/not_measured`, 나머지 10개 값(`code_constant` 8·`runtime` 2: 체크포인트·장치).
- BACKFILL: `{"plots/distributions.svg#chunk_wall": not_recorded_at_analysis_time}`. `config.json`: `classifier.model`만 `db`, 나머지 14개 `missing/not_recorded_at_analysis_time`.
- 부분 결측 변형(`model_copy(update=...)` 또는 `model_dump` → `model_validate`): 트랙 행 하나 삭제 → `tracks.csv` `inconsistent`; 구간 행 하나 삭제 → `segments.csv`·`plots/label_timeline.svg` `inconsistent`;
  음량 25개 → `loudness.json`·`plots/waveform.svg` `inconsistent`; 히스토그램 missing 0 → BACKFILL `seg_singing_score_hist.json`·`#singing_score` `inconsistent`; 구간 행 model을 `heuristic@0`으로 → `segments.csv` `inconsistent`.

## 11. 후속 인터페이스 (이 스펙 밖)

| 후속 | 104 인터페이스 | 규칙 |
|---|---|---|
| Z5-Spool | `ArtifactFacts.model_dump_json()` / `model_validate_json` | 종료 시점(102 사실과 같은 순간)에 저장, 재시도마다 `build_artifact_bundle`로 재생성. 위치·원자성은 spec.md D1 |
| Z5-Upload | `ArtifactBundle.files`의 `path`·`content_type`·`data`·`sha256` | 094 Y1 확인 뒤. `ARTIFACT_FILES` 순서대로 PUT, `manifest.json` 마지막. 실패는 `TrackingTransportError`. 같은 경로 덮어쓰기라 재전송 멱등 |
| Z2-Pipeline | `SegmentRow`·`TrackRow`·`ScoreHistogramFacts`·`ArtifactFacts` | ORM → 행 변환(원문 필드는 `title_present`로만), 키는 094 `analysis_key`. 예외는 넓게 잡아 artifact만 건너뜀. G-Z5 전 Dev 비활성 |
| Z4-D | `SCORE_BIN_EDGES`, `ScoreHistogramFacts` | `ScoreHistogramFacts.model_validate(score_histogram(scores).model_dump(mode="json"))`, 리터럴 대조 |
| Backfill | 같은 묶음 | 읽기 전용 DB에서 사실을 만들어 즉시 업로드 |
