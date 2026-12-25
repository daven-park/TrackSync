# 110 계약

1~6절은 **확정**이며 T1~T3의 기준이다(spec "결정 기록", 2026-12-23). 7절은 선행 계약과의 관계다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·092·096·099·101·102·104·105·106·108·109 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/pipeline/analysis_snapshot.py` (새 파일) | `AnalysisSnapshot`, `read_analysis_snapshot` | T1 |
| 같은 파일 | `UnmergedSegmentsError`, `epoch_ms`, `snapshot_analysis_facts` | T2 |
| 같은 파일 | `snapshot_artifact_facts` | T3 |
| `tests/analysis_snapshot_fixtures.py` (새 테스트 도우미) | 6절 합성 행·세션·SQL 캡처 | T1(만듦), T2·T3(덧붙임) |
| `tests/test_analysis_snapshot.py` (새 파일, `pytest.mark.unit`) | 3절, 6.2·6.3절 | T1 |
| `tests/test_analysis_snapshot_facts.py` (새 파일, `pytest.mark.unit`) | 4절, 6.4절 | T2 |
| `tests/test_analysis_snapshot_artifacts.py` (새 파일, `pytest.mark.unit`) | 5절, 6.5절 | T3 |

- `analysis_snapshot.py`가 import하는 것(T3 완료 시 정확히 이 집합):
  `datetime`(`UTC`·`datetime`·`timedelta`), `typing`(`Literal`), `pydantic`(`BaseModel`·`ConfigDict`·`StrictInt`), `sqlalchemy`(`func`·`select`), `sqlalchemy.orm`(`Session`),
  `setlister.db.models`(`ChunkRecord`·`SegmentRecord`·`SourceLoudnessRecord`·`SourceRecord`·`SourceStatus`·`TrackRecord`·`TrackSuggestionRecord`),
  `setlister.pipeline.segment_audit`(`ChunkRow`·`Stage`), `setlister.pipeline.segment_facts`(`segment_facts`),
  `setlister.segmentation.coverage`(`score_histogram`), `setlister.segmentation.spans`(`SegmentSpan`),
  `setlister.tracking.artifacts`(`ArtifactFacts`·`ScoreHistogramFacts`·`SegmentRow`·`TrackRow`), `setlister.tracking.outbox`(`Outcome`·`RunKind`),
  `setlister.tracking.payload`(`AnalysisFacts`·`ChunkFacts`·`ClassifierFacts`·`RunContext`·`StageTimes`·`TrackFacts`).
  **그 밖의 모듈은 import하지 않는다**: `setlister.ingest`·`api`·`recognition`·`tracklist`·`catalog`, `setlister.tracking`의 `recorder`·`lifecycle`·`sender`·`rest`·`keys`·`config`·`spool`·`uploader`·`batch`, `logging`·`os`·`pathlib`·`time`·`resource`·`sqlite3`.
- **의존 방향**(spec O1 b): `src/setlister/{ingest,api,db,tracking,segmentation,recognition}/**`은 `setlister.pipeline.analysis_snapshot`을 import하지 않는다. T1 테스트가 `ast`로 확인한다. `tests/test_architecture.py`는 고치지 않는다.
- 시계·난수·환경 변수·파일·네트워크·서브프로세스를 쓰지 않는다. DB는 받은 `Session`으로 **SELECT만** 한다(`add`·`merge`·`delete`·`flush`·`commit`·`rollback`·`execute(insert/update/delete)` 금지). 로그를 남기지 않는다. 새 의존성·락파일 변경 없음.
- `Any`·맨 컬렉션·`# type: ignore` 금지. Protocol·추상 클래스를 만들지 않는다. 새 pydantic 모델은 `AnalysisSnapshot` 하나다.

## 2. 읽기 열과 가림 (T1)

읽기는 ORM 열 단위 `select(...)`다. SQL에 올라가는 열은 아래가 전부다(조인 키·조건·정렬 열 포함).

| 테이블 | 선택 열 | 조건·정렬·조인 |
|---|---|---|
| `sources` | `status`, `platform`, `duration_seconds`, `created_at`, `updated_at` | `id = :source_id` |
| `chunks` | `chunk_index`, `status`, `attempt_count`, `start_time`, `end_time` | `source_id`, `ORDER BY chunk_index` |
| `segments` | `chunk_index`, `start_time`, `end_time`, `label`, `confidence`, `model` | `source_id`, `ORDER BY start_time, id` |
| `tracks` | `start_time`, `end_time`, `kind`, `method`, `confidence`, `title IS NOT NULL AS title_present`, `coalesce(n, 0) AS n` | `source_id`, `ORDER BY start_time, id`, `LEFT OUTER JOIN` 아래 서브쿼리 `ON track_id = tracks.id` |
| `track_song_suggestions` | `track_id`, `count(*) AS n` | `GROUP BY track_id`(서브쿼리) |
| `source_loudness` | `values` | `source_id` |

**금지 토큰**(T1 테스트가 캡처한 SQL 문자열 전체에서 0건): `sources.title`, `source_url`, `thumbnail_url`, `channel_name`, `user_id`, `audio_path`, `tracks.artist`, `tracks.note`,
`track_song_suggestions.title`, `track_song_suggestions.artist`, `song_id`, `email`, `google_sub`, `FROM users`.
`tracks.title`은 `tracks.title IS NOT NULL` 안에서만 나온다(그 부분을 지운 문자열에 `tracks.title` 0건).

## 3. 스냅샷 (T1)

```python
class AnalysisSnapshot(BaseModel):
    """What a finished analysis left in the app DB -- no titles, URLs, channels, notes or song names."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    outcome: Outcome
    platform: Literal["youtube", "upload"] | None
    duration_seconds: float | None  # sources.duration_seconds 원값(102가 결측 판정)
    created_at: datetime  # sources.created_at 원값(094 analysis_key 입력, naive = UTC)
    updated_at: datetime  # sources.updated_at 원값(소급 terminal)
    chunks: tuple[ChunkRow, ...]  # chunk_index 순
    segment_stage: Stage  # 096 판정
    segments: tuple[SegmentSpan, ...]  # (start_time, id) 순
    tracks: tuple[TrackRow, ...]  # (start_time, id) 순
    loudness: tuple[StrictInt, ...] | None  # source_loudness.values, 행 없음 None


TERMINAL_STATUSES: tuple[SourceStatus, ...] = (SourceStatus.DONE, SourceStatus.PARTIAL, SourceStatus.FAILED)


def read_analysis_snapshot(session: Session, source_id: int) -> AnalysisSnapshot | None: ...
```

규칙(순서대로, 문장 하나 = SELECT 하나):

1. `sources`를 2절 열로 읽는다(`one_or_none()`). 없거나 `status not in TERMINAL_STATUSES`면 **다른 SELECT 없이** `None`.
2. `chunks` → `ChunkRow(chunk_index=…, status=row.status.value, attempt_count=…, start_time=…, end_time=…)`.
3. `segments` → 행 목록. `stage`는 096과 같은 순서로 정한다: `chunked = {row.chunk_index is not None for row in rows}`;
   비었으면 `"empty"`, 두 값 모두면 `"mixed"`, `True`만이면 `"pre_merge"`, 아니면 `"post_merge"`. 각 행 → `SegmentSpan(start=…, end=…, label=row.label, confidence=…, model=…)`(행을 버리지 않는다).
4. `tracks` + 추천 개수(한 SELECT) → `TrackRow(start_seconds=start_time, end_seconds=end_time, kind=row.kind.value, method=row.method.value, singing_score=row.confidence, title_present=bool(row.title_present), suggestion_count=row.n)`.
5. `source_loudness.values`(`scalar_one_or_none()`).
6. `AnalysisSnapshot.model_validate({...})`로 묶는다. `outcome = status.value`, `platform = None`이면 `None` 아니면 `.value`, 시각 두 개는 **변환하지 않은** datetime.

- 예외를 잡지 않는다. `SegmentSpan`·`TrackRow`·`AnalysisSnapshot` 검증 실패(범위 밖 트랙 점수, 정수가 아닌 음량, 객체 음량 등)는 `pydantic.ValidationError`다.
- 세션 상태를 바꾸지 않는다. 호출 뒤 `session.new`·`session.dirty`·`session.deleted`가 비어 있다.

## 4. 사실 조립 (T2)

```python
class UnmergedSegmentsError(ValueError):
    """The stored segments are chunk rows, not finalize_source's merged result."""


def epoch_ms(value: datetime) -> int:
    """UTC epoch milliseconds; a naive value is UTC, as 094 analysis_key and the 099 recorder read it."""
    utc = value.replace(tzinfo=UTC) if value.utcoffset() is None else value.astimezone(UTC)
    return (utc - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)


def snapshot_analysis_facts(
    snapshot: AnalysisSnapshot,
    *,
    run_kind: RunKind,
    git_sha: str | None,
    registered_ms: int,
    terminal_ms: int,
    as_of_ms: int,
    classifier_is_stub: bool,
    resource_supported: bool,
) -> AnalysisFacts: ...
```

규칙:

1. `snapshot.segment_stage in ("pre_merge", "mixed")`면 `raise UnmergedSegmentsError("stored segments are not a merged result")`.
2. `candidates = [t for t in snapshot.tracks if t.kind == "song" and t.method == "segment"]`, `statuses = [c.status for c in snapshot.chunks]`,
   `loudness_length = None if snapshot.loudness is None else len(snapshot.loudness)`.
3. 반환 `AnalysisFacts(...)`:

| 필드 | 값 |
|---|---|
| `context` | `RunContext(run_kind=run_kind, platform=snapshot.platform, git_sha=git_sha, created_ms=epoch_ms(snapshot.created_at), registered_ms=registered_ms)` |
| `outcome` · `terminal_ms` · `as_of_ms` | `snapshot.outcome` · 인자 · 인자 |
| `duration_seconds` | `snapshot.duration_seconds` |
| `stages` | `StageTimes()` (모두 None) |
| `classifier` | `ClassifierFacts(models=tuple(sorted({s.model for s in snapshot.segments})), is_stub=classifier_is_stub)` (설정 필드 모두 None) |
| `chunks` | `ChunkFacts(total=len(statuses), done=statuses.count("done"), failed=statuses.count("failed"))` (`wall_seconds`·`recovery_restarts` None) |
| `tracks` | `TrackFacts(candidates=len(candidates), auto_titled=Σ(method == "embedding"), with_suggestions=Σ(suggestion_count > 0), suggestions_total=Σ suggestion_count, candidate_scores=tuple(t.singing_score for t in candidates))` (모든 트랙 대상, 후보만 점수) |
| `loudness_values` | `loudness_length` |
| `resource` · `resource_supported` | `None` · 인자 |
| `segments` | `segment_facts(post_merge=snapshot.segments, pre_merge=None, chunks=snapshot.chunks, duration_seconds=snapshot.duration_seconds, loudness_length=loudness_length)` (108) |
| `recognition` | `None` |

- 예외를 잡지 않는다. 102 구조 위반(`ModelId` 밖 모델, 5종 이상, 음수 시각 등)은 `ValidationError`.
- 호출자 몫(spec B1·B4·B5): 실시간은 `terminal_ms`=종료 커밋 직후 시각, `registered_ms`=`analysis_started` 시각. 소급은 `terminal_ms=epoch_ms(snapshot.updated_at)`, `registered_ms`=실행 시각. 110은 둘 다 정하지 않는다.

## 5. artifact 사실 (T3)

```python
def snapshot_artifact_facts(
    snapshot: AnalysisSnapshot, analysis: AnalysisFacts, *, analysis_key: str
) -> ArtifactFacts: ...
```

- `analysis`는 **같은 스냅샷**으로 만든 `snapshot_analysis_facts` 결과다(호출자가 보장. 함수는 다시 조립하지 않는다).
- 반환 `ArtifactFacts(analysis=analysis, analysis_key=analysis_key, segments=…, tracks=snapshot.tracks, loudness=snapshot.loudness, singing_score_histogram=…)`:
  - `segments`: 각 `SegmentSpan` → `SegmentRow(start_seconds=s.start, end_seconds=s.end, label=s.label.value, confidence=s.confidence, model=s.model)`, 스냅샷 순서.
  - `singing_score_histogram`: `ScoreHistogramFacts.model_validate(score_histogram(analysis.tracks.candidate_scores).model_dump(mode="json"))` (104 11절 Z4-D 방식, 후보 0개면 빈 히스토그램).
- 예외를 잡지 않는다. 범위 밖 음량·행 한도 초과·키 형식 위반은 `ValidationError`(104 `hide_input_in_errors`라 입력값이 오류 문자열에 없다).

## 6. 테스트 입력과 기대값

`tests/analysis_snapshot_fixtures.py`. 합성 값만. 실제 DB·`data/`·파일 DB·`.env`를 쓰지 않는다. 세션은 `make_engine("sqlite:///:memory:")` + `Base.metadata.create_all` + `sessionmaker(bind=engine)`(`tests/test_resume.py`와 같은 방식).
비교: 계산된 float는 `pytest.approx(…, abs=1e-9, rel=0)`, 옮긴 값·정수·문자열·`None`·결측 이유는 `==`.

### 6.1 공통 값과 도우미

```python
SECRET = "SYNTHETIC-PRIVATE-TEXT"  # 원문 자리마다 넣는 합성 문자열
CREATED = datetime(2026, 1, 1)  # naive -> 102 T0(tests/tracking_payload_fixtures.T0)
UPDATED = datetime(2026, 1, 1, 0, 4, 30)  # T0 + 270000
```

- `memory_db() -> Iterator[tuple[Engine, Session, int]]`(contextmanager): 엔진·세션·사용자 id. 사용자는 `google_sub=SECRET`, `email=f"{SECRET}@example.com"`.
- `capture_sql(engine) -> list[str]`: `event.listen(engine, "before_cursor_execute", …)`로 문장 문자열을 쌓는 목록(테스트가 읽기 직전에 `clear()`). 시드 함수는 `int` id를 돌려주므로 캡처 중에 만료된 ORM 객체 속성을 읽지 않는다(읽으면 새로고침 SELECT가 하나 더 잡힌다 — 설계 probe에서 확인).
- `add_source(session, user_id, status, platform, duration) -> int`: `title`·`channel_name`=`SECRET`, `source_url`·`thumbnail_url`=`f"https://example.com/{SECRET}"`, `created_at=CREATED`, `updated_at=UPDATED`. `flush` 뒤 id.
- `seed_s1(session, user_id) -> int`, `seed_s2(session, user_id) -> int`(아래), 커밋은 시드 함수가 한다.
- `live_facts(snapshot)`: `run_kind=LIVE, git_sha="0123abc", registered_ms=T0+60000, terminal_ms=T0+270000, as_of_ms=T0+270000, classifier_is_stub=False, resource_supported=True`.
- `backfill_facts(snapshot)`: `run_kind=BACKFILL, git_sha="0123abc", registered_ms=T0+2592000000, terminal_ms=epoch_ms(snapshot.updated_at), as_of_ms=T0+2592000000, classifier_is_stub=False, resource_supported=False`.
- `upload_live_facts(snapshot)`: `run_kind=LIVE, git_sha=None, registered_ms=T0+30000, terminal_ms=T0+90000, as_of_ms=T0+90000, classifier_is_stub=False, resource_supported=False`.

**S1 — 부분 실패 YouTube** (`PARTIAL`, `YOUTUBE`, D 25.4)

- 청크: `(0, DONE, 0.0, 15.0)`, `(1, FAILED, 13.0, 25.4)`, `audio_path=SECRET`.
- 구간(`chunk_index=None`, `model="panns@1"`): 092 F1 여덟 개 `(label, start, end, confidence)` — singing 0–5 `0.3`, singing 8–30 `0.8`, talk 10–15, bgm 12–14, talk 14–16, humming 26–27, bgm 6–7, talk 6.5–7.5(나머지 confidence None).
- 트랙(삽입 순서 A, B, C): A `(0.0, 5.0, SONG, SEGMENT, confidence 0.42)`, B `(0.0, None, CHAPTER, MANUAL, title=SECRET, note=SECRET)`, C `(8.0, 25.4, SONG, SEGMENT, 0.9)`.
- 추천: C에 3개(`id` "s1"~"s3", `rank` 1~3, `song_id`·`title`·`artist`=`SECRET`). 음량 `[50] * 26`.

**S2 — 업로드 실패** (`FAILED`, `UPLOAD`, D None): 청크·구간·트랙·추천·음량 없음.

**S0 — 빈 완료** (`DONE`, platform None, D None): 행 없음. **OTHER** — S1과 같은 DB의 다른 분석(`DONE`): 트랙 1개 `(0.0, 1.0, SONG, SEGMENT, 0.5)`에 추천 1개.

### 6.2 스냅샷 기대값 (T1)

- S1: `outcome=PARTIAL`, `platform="youtube"`, `duration_seconds=25.4`, `created_at == CREATED`(naive 그대로), `updated_at == UPDATED`, 청크 2개(`status` `"done"`·`"failed"`), `segment_stage="post_merge"`,
  구간 8개 `(start_time, id)` 순(첫 `singing 0–5 0.3`, 마지막 `humming 26–27`), 트랙 `[(0.0, 5.0, song, segment, 0.42, False, 0), (0.0, None, chapter, manual, None, True, 0), (8.0, 25.4, song, segment, 0.9, False, 3)]`, 음량 26개.
  OTHER의 트랙·추천을 넣어도(앞뒤 어느 쪽이든) S1 스냅샷이 같다. 같은 세션에서 두 번 읽으면 `==`.
- 읽기 SQL: S1은 SELECT **5개**, 모두 `SELECT`로 시작, 2절 금지 토큰 0건. `model_dump_json()`에 `SECRET` 없음.
- S2: 청크·구간·트랙 `()`, `segment_stage="empty"`, `loudness is None`, `platform="upload"`. S0: `platform is None`.
- 비종료 `RECORDING`·`QUEUED`·`DOWNLOADING`·`EXTRACTING_AUDIO`·`SEGMENTING`(parametrize)와 없는 id `9999`: `None`, SELECT **1개**.

### 6.3 단계·거절 (T1)

| 입력(완료 분석에 추가) | 결과 |
|---|---|
| 구간 `chunk_index=0` 한 개 | `segment_stage="pre_merge"` |
| `chunk_index=0` 한 개 + `None` 한 개 | `"mixed"` |
| 음량 `[True, 3]` · `[1.5]` · `["x"]` · `{"a": 1}` | `ValidationError` |
| 트랙 `confidence=1.5` | `ValidationError`, `"1.5" not in str(exc)` |
| 구간 `model="PANNs@1.0"` | 스냅샷은 만들어진다(`SegmentSpan` 패턴 `\S+@\S+`) — 거절은 T2 |
| 음량 `[50, 101]` | 스냅샷은 만들어진다 — 거절은 T3 |

### 6.4 Run 사실 기대값 (T2, `build_run_payload` 결과)

**S1 실시간**(`live_facts`): `missing` 32개, 모두 `not_measured`. 키:
파라미터 2~15번 14개(`classifier.checkpoint_sha256`, `threshold.singing`, `threshold.speech`, `smooth_seconds`, `merge_gap_seconds`, `min_candidate_seconds`, `chunk_seconds`, `chunk_overlap_seconds`, `chunk_workers`, `device`, `recognition.mode`, `recognition.model`, `recognition.top_k`, `catalog`),
`recognition.runtime`, 시간 7개(`time.queue_seconds`, `time.download_seconds`, `time.extract_seconds`, `time.segmenting_seconds`, `time.finalize_seconds`, `time.wall_seconds`, `time.speed_x`),
`chunks.wall`, `recovery.restarts`, `chunks.retries`, `resource`, `seg.pre_merge`, 인식 5개(`recognition.candidates`, `recognition.counts`, `recognition.window`, `recognition.load_seconds`, `recognition.memory_mib_after_load`).
파라미터는 `{"classifier.model": "panns@1"}` 하나, 지표 66개, 종료 태그 39개(고정 7 + 결측 32). 지표: `media.duration_seconds 25.4`, `chunks.total 2`, `.done 1`, `.failed 1`, `.other 0`,
`seg_failed_chunk_s ≈ 10.4`(실패 13–25.4 − 완료 0–15), `seg_processed_unclassified_s 1.5`, `seg_covered_s 23.9`, `tracks.candidates 2`, `tracks.auto_titled 0`, `tracks.with_suggestions 1`, `suggestions.total 3`,
`score.singing.count 2`, `.null_count 0`, `.p50 0.66`, `loudness.values 26`, `seg_loudness_delta 0`. `opening_tags["tracksync.analysis_created_at"] == "2026-01-01T00:00:00.000+00:00"`.
결과 JSON(`model_dump_json()`)에 `SECRET` 없음.

**S1 소급**(`backfill_facts`): 같은 32개 키, 모두 `not_recorded_at_analysis_time`. 지표 목록·값은 실시간과 같다. `tracksync.terminal_at_source=sources.updated_at`, `tracksync.analysis_terminal_at=2026-01-01T00:04:30.000+00:00`.

**S2**(`upload_live_facts`): `missing` 44개 —
`not_measured` 28(파라미터 2~15번 14, `recognition.runtime`, 인식 5, `time.queue_seconds`·`extract`·`segmenting`·`finalize`·`wall` 5, `chunks.wall`·`recovery.restarts`·`chunks.retries` 3),
`not_applicable` 1(`time.download_seconds`), `duration_missing` 7(`media.duration_seconds`, `time.speed_x`, `seg.range`, `seg.loudness_delta`, `seg.failed_chunk`, `seg.processed_unclassified`, `seg.pre_merge`),
`no_values` 7(`classifier.model`, `loudness.values`, `score.singing.stats`, `seg.len.singing`·`humming`·`bgm`·`talk`), `unavailable_on_platform` 1(`resource`). `tracksync.platform=upload`, `tracksync.git_sha=unknown`.

**거절**

| 입력 | 결과 |
|---|---|
| 6.3절 `pre_merge`·`mixed` 스냅샷 | `UnmergedSegmentsError`, `str(exc) == "stored segments are not a merged result"` |
| 구간 `model="PANNs@1.0"` | `ValidationError` |
| 서로 다른 모델 5개(`a@1`~`e@1`) | `ValidationError`, 문구 `classifier models must be at most 4 distinct ids` 포함 |
| `epoch_ms(datetime(2026,1,1))` · `epoch_ms(datetime(2026,1,1,9,tzinfo=timezone(timedelta(hours=9))))` · `epoch_ms(datetime(2026,1,1,0,0,0,999))` | 모두 `T0` |

### 6.5 artifact 기대값 (T3, 키 `LIVE_KEY` — `tests/tracking_artifact_fixtures`)

| 입력 | `decide_artifact_missing(facts, build_run_payload(analysis))` |
|---|---|
| S1 실시간 | `{"plots/distributions.svg#chunk_wall": not_measured}` |
| S1 소급 | `{"plots/distributions.svg#chunk_wall": not_recorded_at_analysis_time}` |
| S2 | `{"loudness.json": no_values, "plots/distributions.svg#chunk_wall": not_measured, "plots/label_timeline.svg": duration_missing, "plots/waveform.svg": no_values}` |

- S1 히스토그램 `counts`: 칸 8과 18이 1, 나머지 0, `missing 0`. S2: 20칸 모두 0, `missing 0`(빈 히스토그램은 결측이 아님).
- S1 `segments` 8행이 스냅샷 순서이고 `label`이 `str`이다. `tracks`는 `snapshot.tracks`와 `==`.
- `build_artifact_bundle(S1 실시간)`: 파일 11개, 어느 `data`에도 `SECRET.encode()` 없음.
- 음량 `[50, 101]`(D 2.0, 구간 없음, `DONE`): `snapshot_analysis_facts`는 성공(`loudness.values 2`), `snapshot_artifact_facts`는 `ValidationError`이고 `"101" not in str(exc)`.
- `analysis_key="not-a-key"`: `ValidationError`.

## 7. 선행 계약과의 관계

| 계약 | 110이 쓰는 것 | 변경 |
|---|---|---|
| 089 3·7·9절 | backfill 출처 표, 읽기 전용 CLI, `post_merge`만·추정 금지 | 없음 |
| 094 `keys.analysis_key` | naive = UTC 규칙(`epoch_ms`가 같은 규칙) | 없음 |
| 096 `ChunkRow`·`Stage` | 청크 행, 단계 판정 순서 | 없음 |
| 099 9절 | 커밋 뒤 기록·재조정(`DUPLICATE`) — 110은 재사용 가능한 읽기만 제공 | 없음 |
| 101 7절 G-Z5 / 106 C1~C3 | 닫힌 채 유지, 110은 부르는 곳 없음 | 없음 |
| 102 3~8절 | `AnalysisFacts` 필드·구조 검사·결측 규칙 그대로 | 없음 |
| 104 3·4절 | `TrackRow`·`SegmentRow`·`ArtifactFacts`·부분 결측 | 없음 |
| 105 7절 | 기록기가 `analysis_key`를 salt 키로 바꿈 | 없음 |
| 108 3.2절 | `segment_facts`(pre_merge=None) | 없음 |
| 109 3절 | 쓰지 않음(`recognition=None`, spec B6) | 없음 |
