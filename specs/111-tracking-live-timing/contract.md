# 111 계약

1~7절은 **확정**이며 T1~T5의 기준이다(spec "결정 기록", 2026-12-23). 8절은 선행 계약과의 관계·충돌이다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·092·096·099·101·102·104·105·106·108·109·110 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/ingest/pipeline.py` (배정) | `AnalysisTiming`·`AnalysisTimer`·`utc_now_ms`, 단계·종료 시각, 분류기 식별, `timer` 키워드 | T1 |
| 같은 파일 | `CHUNK_SECONDS`·`CHUNK_OVERLAP_SECONDS`, `_TimedExecutor`, 청크 시간·청크 설정·작업자 수 | T2 |
| 같은 파일 | `_read_pre_merge`, 병합 전 구간 | T3 |
| 같은 파일 | `ChildUsage`·`ChildUsageReader`, `_ActivityLedger`·`_ACTIVITY`, 자원 차이 | T4 |
| `src/setlister/pipeline/live_facts.py` (새 파일) | `PANNS_CLASSIFIER`, `IncompleteTimingError`, `live_analysis_facts` | T5 |
| `tests/analysis_timing_fixtures.py` (새 테스트 도우미) | 7.1절 | T1(만듦), T2~T5(덧붙임) |
| `tests/test_analysis_timing.py` (새, `pytest.mark.unit`) | 3·6절, 7.2절 단계·종료 | T1 |
| `tests/test_analysis_timing_chunks.py` (새, unit) | 4.1절, 7.2절 청크 | T2 |
| `tests/test_analysis_timing_pre_merge.py` (새, unit) | 4.2절 | T3 |
| `tests/test_analysis_timing_resource.py` (새, unit) | 4.3절, 7.4절 | T4 |
| `tests/test_live_facts.py` (새, unit) | 5절, 7.3절 | T5 |

- `ingest/pipeline.py`에 더하는 import는 표준 라이브러리(`threading`·`time`·`concurrent.futures`의 `Future`·`typing`의 `Annotated`·`Literal`), `pydantic`(`BaseModel`·`ConfigDict`·`Field`·`StrictFloat`·`StrictInt`), `sqlalchemy`(`select`), `setlister.db.models`(`SegmentRecord`)뿐이다.
  **`setlister.pipeline`·`setlister.tracking`·`resource`·`os.environ` 새 읽기·`inspect`를 import하거나 쓰지 않는다.** 기존 import는 그대로다.
- `live_facts.py`가 import하는 것(T5 완료 시 정확히 이 집합, 함수 안 import 포함):
  `setlister.ingest.pipeline`(`AnalysisTiming`), `setlister.pipeline.analysis_snapshot`(`AnalysisSnapshot`·`snapshot_analysis_facts`), `setlister.pipeline.segment_facts`(`segment_facts`),
  `setlister.segmentation.spans`(`MERGE_GAP_SECONDS`·`MIN_CANDIDATE_SECONDS`), `setlister.segmentation.panns`(`PANNS_SMOOTH_SECONDS`·`PANNS_THRESHOLDS`, **함수 안에서만**),
  `setlister.tracking.outbox`(`RunKind`), `setlister.tracking.payload`(`AnalysisFacts`·`ChunkFacts`·`ClassifierFacts`·`ResourceFacts`·`StageTimes`).
  그 밖(`api`·`db`·`recognition`·`tracklist`·`catalog`, tracking의 `recorder`·`lifecycle`·`sender`·`rest`·`keys`·`config`·`spool`·`uploader`·`batch`·`artifacts`, `logging`·`os`·`time`·`resource`·`sqlalchemy`)은 import하지 않는다.
- **의존 방향**(O1 b): `src/setlister/{ingest,api,db,tracking,segmentation,recognition}/**`은 `setlister.pipeline.live_facts`를 import하지 않는다. `ingest/pipeline.py`는 `setlister.pipeline`·`setlister.tracking`을 import하지 않는다. T5 테스트가 `ast`로 확인한다.
  `tests/test_architecture.py`·`tests/test_analysis_snapshot.py`(110 AC-5)는 고치지 않고 통과한다. `analysis_snapshot.py`는 바꾸지 않는다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct` 금지. Protocol·추상 클래스를 만들지 않는다(`Executor` 하위 클래스 하나는 표준 인터페이스 구현). 새 pydantic 모델은 `AnalysisTiming`·`ChildUsage` 둘이다.
- 새 의존성·락파일·DB 스키마·환경 변수 없음. 네트워크·서브프로세스·파일 쓰기 없음(측정기). 로그는 6절 문구만.

## 2. 측정 값 (T1, `ChildUsage`는 T4)

```python
EpochMs = Annotated[StrictInt, Field(ge=0)]
Seconds = Annotated[StrictFloat, Field(ge=0, allow_inf_nan=False)]


class AnalysisTiming(BaseModel):
    """What one fresh analysis measured while it ran (specs/111) -- times, counts, settings and spans only."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    download_started_ms: EpochMs | None = None  # DOWNLOADING 커밋 직후(YouTube만)
    extract_started_ms: EpochMs | None = None  # EXTRACTING_AUDIO 커밋 직후
    segmenting_started_ms: EpochMs | None = None  # SEGMENTING 커밋 직후
    finalize_started_ms: EpochMs | None = None  # finalize_source 진입
    terminal_ms: EpochMs | None = None  # 마지막 종료 상태 커밋 직후, 오디오 삭제 전
    chunk_wall_seconds: tuple[Seconds, ...] | None = None  # 제출 순서, 모든 청크 결과가 왔을 때만
    chunk_seconds: Seconds | None = None  # extract_and_chunk에 넘긴 값(청크를 만든 뒤)
    chunk_overlap_seconds: Seconds | None = None
    chunk_workers: Annotated[StrictInt, Field(ge=1)] | None = None  # 운영 풀 팩토리일 때만
    classifier: str | None = None  # 처리 함수의 f"{__module__}.{__qualname__}"
    classifier_is_stub: bool | None = None  # processor is stub_processor
    pre_merge: tuple[SegmentSpan, ...] | None = None  # finalize_source 병합 직전 구간 행
    resource_supported: bool = False  # 측정기 생성 인자 그대로
    children_cpu_seconds: Seconds | None = None  # 둘은 함께 값이거나 함께 None
    children_max_rss_mib: Seconds | None = None


class ChildUsage(BaseModel):  # T4
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    cpu_seconds: Seconds  # 회수된 자식의 user + system CPU 누적 초
    max_rss_kib: Annotated[StrictInt, Field(ge=0)]  # 회수된 자식 중 최대 RSS, KiB(Linux ru_maxrss 단위)


type ChildUsageReader = Callable[[], ChildUsage]
```

단위: 시각은 UTC epoch **밀리초 int**(`time.time_ns() // 1_000_000`, 부동소수 `time.time()` 금지), 길이는 **초 float**(단조 시계 `time.monotonic_ns()` 차이 `/ 1e9`), 메모리는 MiB(`KiB / 1024`).
UTC 시각과 단조 시계를 섞어 빼지 않는다(시각끼리, 단조 값끼리만).

## 3. 측정기와 단계·종료 계측 (T1)

```python
def utc_now_ms() -> int:
    """UTC epoch milliseconds from an integer clock (102 *_ms)."""
    return time.time_ns() // 1_000_000


class AnalysisTimer:
    """Measures one fresh analysis (specs/111). It only records: no failure of its own reaches the job."""

    def __init__(
        self,
        *,
        wall_ms: Callable[[], int] = utc_now_ms,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
        children_usage: ChildUsageReader | None = None,  # T4. 111 제품 코드는 넘기지 않는다
        resource_supported: bool = False,
    ) -> None: ...

    def timing(self) -> AnalysisTiming: ...  # 지금까지의 측정. 몇 번 불러도 같고 상태를 바꾸지 않는다
```

비공개 메서드 이름(테스트는 공개 함수로만 부르고, 이 이름은 구현 일관성용): `_begin(source_id, processor)`, `_stage(name)`, `_terminal()`(T1), `_chunk_settings(seconds, overlap)`·`_executor_factory(factory)`(T2), `_pre_merge(session, source_id)`(T3).
`name`은 `Literal["download", "extract", "segmenting", "finalize"]`. 같은 단계를 두 번 부르면 마지막 값, `_terminal()`도 마지막 값(spec O6).

**시그니처 변경**(키워드 기본값 `None` → 지금과 같은 동작·SQL):

```python
def process_youtube_job(session, source_id, url, *, processor=stub_processor, timer: AnalysisTimer | None = None) -> None
def process_upload_job(session, source_id, uploaded_path, *, processor=stub_processor, timer: AnalysisTimer | None = None) -> None
def finalize_source(session, source, *, timer: AnalysisTimer | None = None) -> None
def _extract_chunks_and_finish(session, source, audio_path, processor, timer: AnalysisTimer | None) -> None
```

`run_youtube_job`·`run_upload_job`과 `resume.py`·`monitor.py`·`api/*`의 호출은 바꾸지 않는다(측정기를 만들지 않음).

**계측 지점**(측정기가 있을 때만, 순서 고정)

| 위치 | 호출 |
|---|---|
| `process_*_job`: `_get_source_or_raise` 뒤, `try` 앞 | `timer._begin(source_id, processor)` — source id, 분류기 이름·stub 여부(실패할 수 없는 값만), T4 시작 자원 |
| `process_youtube_job`: `DOWNLOADING` `commit()` 직후 | `_stage("download")` |
| `_extract_chunks_and_finish`: `EXTRACTING_AUDIO` `commit()` 직후 | `_stage("extract")` |
| 같은 함수: `extract_and_chunk(..., chunk_seconds=CHUNK_SECONDS, overlap_seconds=CHUNK_OVERLAP_SECONDS)` 정상 반환 직후(측정기 있을 때의 호출 형태, 4.1절) | `_chunk_settings(CHUNK_SECONDS, CHUNK_OVERLAP_SECONDS)`(T2) |
| 같은 함수: `SEGMENTING` `commit()` 직후 | `_stage("segmenting")` |
| 같은 함수: `process_chunks(...)` | `executor_factory=CHUNK_EXECUTOR_FACTORY if timer is None else timer._executor_factory(CHUNK_EXECUTOR_FACTORY)`(T2), 이어서 `finalize_source(session, source, timer=timer)` |
| `finalize_source`: 첫 줄 | `_stage("finalize")`, 이어서 `_pre_merge(session, source.id)`(T3) — 둘 다 `merge_stored_segments` **앞** |
| `finalize_source`: 마지막 `commit()` 직후, `remove_source_dir` 앞 | `_terminal()` — 종료 시각, T4 끝 자원 |
| `process_*_job`의 `except`: `commit()` 직후, `remove_source_dir` 앞 | `_terminal()` |

분류기: `classifier_is_stub = processor is stub_processor`. 이름은 `getattr(processor, "__module__", None)`·`getattr(processor, "__qualname__", None)`이 둘 다 `str`일 때 `f"{module}.{qualname}"`, 아니면 `None`(`Mock` 등).

## 4. 청크·병합 전·자원

### 4.1 청크 제출 → 결과 (T2)

```python
CHUNK_SECONDS = 600  # ffmpeg.extract_and_chunk 기본값과 같음(T2 테스트가 inspect 없이 값으로 대조)
CHUNK_OVERLAP_SECONDS = 15
```

- `_extract_chunks_and_finish`의 호출 형태는 측정기 유무로 나뉜다(기존 `tests/test_resume.py:135` 단언 보존).
  - `timer is None`: 지금과 **똑같이** `extract_and_chunk(audio_path, source_dir / "chunks")` — 위치 인자 두 개, 키워드 없음. 상수를 넘기지 않는다.
  - `timer is not None`: `extract_and_chunk(audio_path, source_dir / "chunks", chunk_seconds=CHUNK_SECONDS, overlap_seconds=CHUNK_OVERLAP_SECONDS)` — 위치 두 개 + 키워드 두 개. 값이 `ffmpeg.extract_and_chunk` 기본값 `(600, 15)`과 같아 청크·DB·SQL이 측정기 없는 실행과 같다.
  - 호출이 정상 반환한 **뒤에만** `timer._chunk_settings(CHUNK_SECONDS, CHUNK_OVERLAP_SECONDS)`를 부른다. 예외면 부르지 않아 청크 설정은 `None`이다. `_chunk_settings`는 `float(seconds)`·`float(overlap)`을 남긴다.
- `_executor_factory(factory)`: `factory is _PRODUCTION_CHUNK_EXECUTOR_FACTORY`(모듈 로드 때 `CHUNK_EXECUTOR_FACTORY`를 담아 둔 상수)이면 `chunk_workers = MAX_CHUNK_WORKERS`, 아니면 `None`. 반환값은 `lambda: _TimedExecutor(factory(), self)`. 실패하면 `factory`를 그대로 돌려준다.
- `_TimedExecutor(Executor)`: `submit`은 단조 시각을 읽고 → 안쪽 `submit` → 성공하면 제출 번호(0부터)를 매기고 `add_done_callback`으로 완료 때 단조 시각을 읽어 `(끝 − 시작) / 1e9`를 그 번호에 둔다. 예외로 끝난 청크도 시간이 있다.
  `shutdown(wait, *, cancel_futures)`은 안쪽에 넘긴다. 측정 실패(시계 예외)는 그 청크 값만 비우고 제출·결과는 그대로다.
- `timing().chunk_wall_seconds`: 팩토리를 만든 적이 없으면 `None`. 제출 수 `n`과 값 수가 같으면 번호 순 `tuple`(n=0이면 `()`), 다르면 `None`.

### 4.2 병합 전 구간 (T3)

```python
def _read_pre_merge(session: Session, source_id: int) -> tuple[SegmentSpan, ...]:
    with session.no_autoflush:
        rows = session.execute(
            select(
                SegmentRecord.start_time,
                SegmentRecord.end_time,
                SegmentRecord.label,
                SegmentRecord.confidence,
                SegmentRecord.model,
            )
            .where(SegmentRecord.source_id == source_id)
            .order_by(SegmentRecord.start_time, SegmentRecord.id)
        ).all()
    return tuple(
        SegmentSpan(start=r.start_time, end=r.end_time, label=r.label, confidence=r.confidence, model=r.model)
        for r in rows
    )
```

- `_pre_merge`는 `_read_pre_merge`를 불러 결과를 남긴다. 예외(SQL·검증)면 `pre_merge = None`이고 6절 로그. 측정기가 없으면 부르지 않는다.
- 읽는 집합은 `merge_stored_segments`가 병합하는 행과 같다(그 분석의 모든 구간 행). `segments` 밖 테이블·`chunks.audio_path`를 읽지 않는다.

### 4.3 자원 차이와 겹침 장부 (T4)

- `_begin`이 `children_usage`가 있고 `resource_supported`이면 시작 값을 읽는다. `_terminal`이 같은 조건에서 끝 값을 읽는다(마지막 호출 값). 읽기 예외는 그 값을 비운다.
- `timing()`의 자원(둘 다 값이거나 둘 다 `None`):

| 조건(위에서부터) | `children_cpu_seconds` / `children_max_rss_mib` |
|---|---|
| `resource_supported`가 거짓, 또는 읽기 함수 없음 | `None` / `None` |
| 겹침(`shared`) | `None` / `None` |
| 시작 또는 끝 값 없음 | `None` / `None` |
| `끝.cpu − 시작.cpu < 0` | `None` / `None` |
| `끝.max_rss_kib <= 시작.max_rss_kib` (창 안에서 최고값이 오르지 않음 — 이 창의 자식 최댓값을 알 수 없다) | `None` / `None` |
| 그 밖 | `끝.cpu − 시작.cpu` / `끝.max_rss_kib / 1024` |

```python
class _ActivityLedger:
    """Analyses running in this process, so a children-rusage delta shared with another one is dropped."""

    def enter(
        self, timer: AnalysisTimer | None
    ) -> int: ...  # 다른 항목이 있으면 그 측정기들과 새 측정기 모두 shared
    def leave(self, token: int) -> None: ...


_ACTIVITY = _ActivityLedger()
```

- 잠금 하나(`threading.Lock`)로 지킨다. 들어가는 곳: `process_youtube_job`·`process_upload_job` 본문 전체(측정기 유무 무관, `_get_source_or_raise` 뒤부터 `finally: leave`), 측정기 없는 `finalize_source` 본문 전체.
  측정기 있는 `finalize_source`는 따로 들어가지 않는다(같은 분석). 예외가 나도 `leave`한다. 실행이 끝나면 장부가 빈다.
- 한계(spec F2): `resume.py`의 청크 풀, `monitor.py` 녹화 ffmpeg, API의 yt-dlp·ffprobe 자식은 장부에 없다. **실제 읽기 함수는 F2 관문 전에는 설치하지 않는다.**

## 5. 실시간 사실 조립 (T5)

```python
"""Fill a finished analysis's 110 facts with what its live run measured (specs/111)."""

PANNS_CLASSIFIER = "setlister.segmentation.panns.panns_classifier"


class IncompleteTimingError(ValueError):
    """The live timing cannot back a run: no terminal commit or no classifier."""


def live_analysis_facts(
    snapshot: AnalysisSnapshot,
    timing: AnalysisTiming,
    *,
    git_sha: str | None,
    registered_ms: int,
    as_of_ms: int,
) -> AnalysisFacts: ...
```

1. `timing.terminal_ms is None` → `IncompleteTimingError("timing has no terminal commit")`. `timing.classifier_is_stub is None` → `IncompleteTimingError("timing has no classifier")`.
2. `base = snapshot_analysis_facts(snapshot, run_kind=RunKind.LIVE, git_sha=git_sha, registered_ms=registered_ms, terminal_ms=timing.terminal_ms, as_of_ms=as_of_ms, classifier_is_stub=timing.classifier_is_stub, resource_supported=timing.resource_supported)`
   (`pre_merge`·`mixed`면 110 `UnmergedSegmentsError` 그대로).
3. `AnalysisFacts.model_validate(base.model_dump() | {...})`로 아래 다섯 칸만 바꾼다. 나머지는 `base` 그대로.

| 칸 | 값 |
|---|---|
| `stages` | `StageTimes(download_started_ms=…, extract_started_ms=…, segmenting_started_ms=…, finalize_started_ms=…)` 측정 그대로 |
| `classifier` | `models`·`is_stub`는 `base`. `threshold_singing`·`threshold_speech`·`smooth_seconds`는 `segmenting_started_ms is not None and not classifier_is_stub and classifier == PANNS_CLASSIFIER`일 때 `PANNS_THRESHOLDS.singing`·`.speech`·`float(PANNS_SMOOTH_SECONDS)`(함수 안 import), 아니면 `None`.
  `merge_gap_seconds`·`min_candidate_seconds`는 `finalize_started_ms is not None`일 때 `MERGE_GAP_SECONDS`·`MIN_CANDIDATE_SECONDS`. `chunk_seconds`·`chunk_overlap_seconds`·`chunk_workers`는 측정 그대로. `checkpoint_sha256`·`device`는 `None` |
| `chunks` | `total`·`done`·`failed`는 `base`. `wall_seconds`는 측정이 있고 `len == base.chunks.total`일 때만 그대로, 아니면 `None`. `recovery_restarts = 0` |
| `resource` | 두 값이 있으면 `ResourceFacts(children_cpu_seconds=…, children_max_rss_mib=…)`, 아니면 `None` |
| `segments` | `segment_facts(post_merge=snapshot.segments, pre_merge=timing.pre_merge, chunks=snapshot.chunks, duration_seconds=snapshot.duration_seconds, loudness_length=base.loudness_values)` |

- 시계·환경 변수·DB·파일·로그를 쓰지 않는다. 102 구조 위반은 잡지 않고 `ValidationError`로 낸다(110 R8과 같음, Z2가 넓게 잡는다).

## 6. 실패 허용·동시성·가림

- 측정기 비공개 메서드와 `_TimedExecutor`의 측정 부분은 `except Exception`으로 감싸고 `logger.warning("Analysis timing skipped %s for source %s", step, source_id)`만 남긴다(`exc_info` 없음, 값·경로·예외 문구 없음).
  `step`은 `"begin"`·`"download"`·`"extract"`·`"segmenting"`·`"finalize"`·`"terminal"`·`"chunk_settings"`·`"executor"`·`"chunk_wall"`·`"pre_merge"`·`"resource"` 중 하나다. `BaseException`(`KeyboardInterrupt` 등)은 잡지 않는다.
- 측정 실패는 분석 상태·커밋·SQL(측정 SELECT 제외)·오디오 삭제·예외 전파를 바꾸지 않는다. 비운 단계를 메우거나 뒤 단계를 지우지 않는다(102가 `inconsistent`로 판정).
- 측정기 안 상태는 `threading.Lock` 하나로 지킨다(청크 완료 콜백은 다른 스레드). `timing()`은 잠금 안에서 복사해 만든다.
- 측정 묶음·로그에 제목·URL·채널·사용자·경로·메모·곡명·환경 변수 값이 없다. `classifier`는 코드 이름이다.

## 7. 테스트 입력과 기대값

합성 값만. 실제 DB·`data/`·파일 DB·`.env`·네트워크·서브프로세스·실제 ffmpeg·PANNs 없음. 세션은 `make_engine("sqlite:///:memory:")` + `Base.metadata.create_all` + `sessionmaker(bind=engine)`.
각 테스트 파일은 `pipeline_module.DATA_ROOT`를 `tmp_path`로, `CHUNK_EXECUTOR_FACTORY`를 `InlineExecutor`로 바꾸는 autouse fixture를 둔다(`tests/test_upload_pipeline.py`와 같은 방식). 실행 뒤 `_ACTIVITY`가 비었는지 본다(T4부터).
비교: 계산된 float는 `pytest.approx(…, abs=1e-9, rel=0)`, 옮긴 값·정수·문자열·`None`·결측 이유는 `==`.

### 7.1 도우미 (`tests/analysis_timing_fixtures.py`)

- `T0`(`tracking_payload_fixtures`)·`SECRET`·`CREATED`(`analysis_snapshot_fixtures`)를 다시 내보낸다.
- `pipeline_db() -> Iterator[tuple[Engine, Session, int]]`(contextmanager): `analysis_snapshot_fixtures.memory_db`를 그대로 감싼다.
- `add_queued_source(session, user_id, platform) -> int`: `status=QUEUED`, `title`·`channel_name`=`SECRET`, `source_url`·`thumbnail_url`=`f"https://example.com/{SECRET}"`, `created_at=CREATED`, `duration_seconds=None`. 커밋 뒤 id.
- `ticking(*values: int | Exception) -> Callable[[], int]`: 부를 때마다 다음 값을 돌려주고, 값이 예외면 그것을 낸다. 다 쓰면 `AssertionError`. 잠금으로 지켜 여러 스레드에서 불러도 된다(동시 실행 테스트는 값이 아닌 개수만 본다).
- `InlineExecutor(Executor)`: `submit`이 그 자리에서 함수를 돌려 완료된 `Future`(결과 또는 예외)를 돌려준다. `shutdown`은 아무것도 하지 않는다.
- `chunk_plan(tmp_path) -> list[Chunk]`: `[Chunk(tmp_path / "c0.wav", 0.0, 15.0), Chunk(tmp_path / "c1.wav", 13.0, 25.4)]`(파일 없음 → 음량 건너뜀).
- `two_chunk_processor(path)`: `c0.wav` → `[singing 0–5 0.3, singing 8–15 0.8]`, `c1.wav` → `[singing 0–7 0.8]`(원본 13–20), 모델 `panns@1`. `failing_second_processor`: `c1.wav`에서 `RuntimeError()`(문구 없음).
- 시각 표(ms, 도우미에는 `T0 +`를 더한 **절대값**으로 둔다): YouTube `YT_WALL = (60000, 120000, 150000, 240000, 270000)`, 업로드 `UP_WALL = (30000, 60000, 80000, 90000)`. 7.2절의 다른 시계 값도 `T0 +`다. 단조(ns): `MONO = (0, 12_500_000_000, 20_000_000_000, 50_000_000_000)`.

### 7.2 측정 기대값 (T1·T2)

`download_youtube_audio`·`extract_and_chunk`는 `patch.object(pipeline_module, …)`로 바꾼다.

| 경우 | 측정 |
|---|---|
| YouTube 정상(`two_chunk_processor`, `YT_WALL`) | 다운로드·추출·구간·마무리 = `T0+60000`·`+120000`·`+150000`·`+240000`, 종료 `+270000`, 상태 `done` |
| 업로드 정상(`UP_WALL`) | 다운로드 `None`, 추출·구간·마무리 `+30000`·`+60000`·`+80000`, 종료 `+90000` |
| 다운로드 실패(`download_youtube_audio`가 `RuntimeError`, 시계 `(60000, 65000)`) | 다운로드 `+60000`, 나머지 단계 `None`, 종료 `+65000`, 상태 `failed`, 예외 그대로 전파 |
| 추출 실패(업로드, `extract_and_chunk`가 `RuntimeError`, 시계 `(30000, 31000)`) | 추출 `+30000`, 구간·마무리 `None`, 종료 `+31000`, 청크 설정 `None` |
| 마무리 실패(`merge_stored_segments`가 `RuntimeError`, 시계 `(30000, 60000, 80000, 85000)`) | 마무리 `+80000`, 종료 `+85000`(except 커밋), 상태 `failed` |
| 종료 뒤 삭제 실패(`remove_source_dir` `side_effect=[OSError(), None]`, 시계 `(30000, 60000, 80000, 90000, 95000)`) | 종료 `+95000`(두 번째 커밋), 상태 `failed`, `OSError` 전파 |
| 시계 예외(업로드, 시계 `(30000, RuntimeError(), 80000, 90000)`) | 구간 `None`, 나머지 값, 상태·DB 행·전파가 측정기 없는 실행과 같음, 경고 1건(문구에 값 없음) |
| 측정기 없음 | 캡처 SQL·상태·행이 측정기 있는 실행과 같다(T1·T2. T3부터는 측정기 쪽에 SELECT 1개 추가) |
| 분류기 | `two_chunk_processor` → `classifier == "analysis_timing_fixtures.two_chunk_processor"`(테스트는 110과 같이 `from analysis_timing_fixtures import …`로 가져온다), `is_stub False`. `stub_processor` → `"setlister.ingest.orchestrator.stub_processor"`, `True`. `Mock()` → `None`, `False` |
| 청크(T2, `MONO`) | `chunk_wall_seconds == (12.5, 30.0)`, `failing_second_processor`도 `(12.5, 30.0)`(상태 `partial`). 단조 시계 4번째가 예외 → `None`, 상태 `done` |
| 청크 설정(T2) | 측정기 있음: 청크 생성 뒤 `600.0`·`15.0`, `extract_and_chunk` 목의 `call_args == call(audio_path, chunks_dir, chunk_seconds=600, overlap_seconds=15)`, `(CHUNK_SECONDS, CHUNK_OVERLAP_SECONDS) == ffmpeg.extract_and_chunk.__defaults__ == (600, 15)`. 추출 실패(`RuntimeError`) → 청크 설정 `None`. 측정기 없음: `call_args == call(audio_path, chunks_dir)`, `call_args.kwargs == {}`. 작업자: 팩토리 교체 → `None`, `_PRODUCTION_CHUNK_EXECUTOR_FACTORY`도 같은 `InlineExecutor`로 바꾸면 `2` |
| 격리(T2) | 엔진 두 개·스레드 두 개로 두 분석을 동시에(`threading.Barrier`로 구간 단계에서 맞춤) 돌리면 각 측정의 청크 시간 개수 = 자기 청크 수, 단계 시각이 자기 시계 값 |

### 7.3 Run 사실 기대값 (T5, `build_run_payload` 결과)

**TS1**(110 S1 스냅샷 + 측정): 단계 `YT_WALL` 앞 네 값, `terminal_ms=T0+270000`, `chunk_wall_seconds=(12.5, 30.0)`, `chunk_seconds=600.0`, `chunk_overlap_seconds=15.0`, `chunk_workers=2`, `classifier=PANNS_CLASSIFIER`, `classifier_is_stub=False`,
`pre_merge` = `(singing 0–5 0.3, singing 8–20 0.8, singing 21–30 0.8)`(모델 `panns@1`), `resource_supported=True`, 자원 `None`. 인자 `git_sha="0123abc", registered_ms=T0+60000, as_of_ms=T0+270000`.

- `missing` **14개, 모두 `not_measured`**: `classifier.checkpoint_sha256`, `device`, `chunks.retries`, `resource`, `recognition.mode`·`.model`·`.top_k`, `catalog`, `recognition.runtime`, `recognition.candidates`·`.counts`·`.window`·`.load_seconds`·`.memory_mib_after_load`.
- 파라미터 9개: `classifier.model "panns@1"`, `threshold.singing "0.05"`, `threshold.speech "0.1"`, `smooth_seconds "1.0"`, `merge_gap_seconds "10.0"`, `min_candidate_seconds "30.0"`, `chunk_seconds "600.0"`, `chunk_overlap_seconds "15.0"`, `chunk_workers "2"`.
- 지표: `time.queue_seconds 60`, `time.download_seconds 60`, `time.extract_seconds 30`, `time.segmenting_seconds 90`, `time.finalize_seconds 30`, `time.wall_seconds 210`, `time.speed_x 25.4/210`,
  `chunks.wall_seconds_p50 21.25`, `_p95 29.125`, `_max 30`, `recovery.restarts 0`, `pre_seg_covered_s 21.4`, `pre_seg_singing_count 3`. 110 S1 실시간 지표 66개는 값이 그대로다.
- 같은 측정에 자원 `42.0`·`512.0` → `missing` 13개(`resource` 빠짐), 지표 `resource.children_cpu_seconds 42`, `resource.children_max_rss_mib 512`.

**TS2**(110 S2 업로드 실패 + 측정 `extract_started_ms=T0+30000`, `terminal_ms=T0+90000`, `classifier_is_stub=False`, `chunk_wall_seconds=None`): `upload_live_facts` 인자(`registered_ms=T0+30000, as_of_ms=T0+90000, git_sha=None`).
`missing` 40개. 그중 시간·청크·자원: `time.download_seconds not_applicable`, `time.segmenting_seconds`·`time.finalize_seconds not_reached`, `time.speed_x duration_missing`, `chunks.wall`·`chunks.retries not_measured`, `resource unavailable_on_platform`.
지표 `time.queue_seconds 30`, `time.extract_seconds 60`, `time.wall_seconds 60`, `recovery.restarts 0`.

**빈 측정**: `AnalysisTiming(terminal_ms=T0+270000, classifier_is_stub=False, resource_supported=True)`과 S1 → 110 `live_facts(snapshot)`와 `chunks.recovery_restarts`(0 vs `None`)만 다르다.

| 입력 | 결과 |
|---|---|
| `terminal_ms=None` | `IncompleteTimingError`, `str == "timing has no terminal commit"` |
| `classifier_is_stub=None` | `IncompleteTimingError`, `str == "timing has no classifier"` |
| TS1에서 `classifier="x.y"` | 임계값·평활 세 칸(`threshold.singing`·`threshold.speech`·`smooth_seconds`)만 더 `not_measured`, 나머지는 TS1과 같다 |
| TS1에서 `classifier_is_stub=True` | 같은 세 칸 `not_measured`(구간 라벨 단위는 102·108 stub 규칙대로 따로 결측) |
| TS1에서 `segmenting_started_ms=None`·`finalize_started_ms=None` | 세 칸과 `merge_gap_seconds`·`min_candidate_seconds` 결측, `time.segmenting_seconds`·`time.finalize_seconds` `not_reached`(앞쪽 연속 구간이라 `inconsistent` 아님) |
| TS1에서 `segmenting_started_ms=None`만 | 세 칸 결측, 시간 단위 7개 모두 `inconsistent`(빈 단계 뒤 값) |
| TS1에서 `finalize_started_ms=None` | `merge_gap_seconds`·`min_candidate_seconds` 결측 |
| TS1에서 `chunk_wall_seconds=(1.0,)` | `chunks.wall`만 `not_measured` |
| 110 6.3절 `pre_merge` 스냅샷 | `UnmergedSegmentsError` |

**끝까지**(T5): 업로드 + `two_chunk_processor` + `UP_WALL`·`MONO` 측정기로 `process_upload_job` → `read_analysis_snapshot` → `live_analysis_facts` → `build_run_payload`.
상태 `done`, `pre_merge` 3개, 병합 뒤 구간 1개(0–20), 지표 `time.extract_seconds 30`, `time.segmenting_seconds 20`, `time.finalize_seconds 10`, `chunks.wall_seconds_max 30`, `pre_seg_singing_count 3`, `seg_singing_count 1`, `recovery.restarts 0`. 결과 JSON에 `SECRET` 없음.

### 7.4 자원 (T4, `ChildUsage(cpu, kib)`)

| 시작 | 끝 | 그 밖 | 결과 (CPU 초 / MiB) |
|---|---|---|---|
| `(10.0, 400000)` | `(52.0, 524288)` | 단독, 지원 | `42.0` / `512.0` |
| `(10.0, 524288)` | `(52.0, 524288)` | 단독, 지원 | `None` / `None`(최고값 그대로) |
| `(10.0, 400000)` | `(9.0, 524288)` | 단독, 지원 | `None` / `None`(CPU 감소) |
| `(10.0, 400000)` | `(52.0, 524288)` | 측정 중 `_ACTIVITY.enter(None)` 항목이 있었음 | `None` / `None` |
| 읽기 예외 | `(52.0, 524288)` | 단독, 지원 | `None` / `None`, 경고 1건 |
| `(10.0, 400000)` | `(52.0, 524288)` | `resource_supported=False` | `None` / `None`, 읽기 함수 0번 호출 |
| — | — | 읽기 함수 없음, 지원 | `None` / `None` |

- 측정기 없는 `process_upload_job`을 앞서 끝낸 뒤 측정 실행 → 단독(겹침 아님). 측정기 둘을 7.2절 격리처럼 동시에 → 둘 다 `None`. 예외로 끝난 실행 뒤에도 장부가 빈다.

## 8. 선행 계약과의 관계·충돌

| 선행 | 관계 |
|---|---|
| 102 3·5절 | 사실 모델·측정 경계·결측 규칙을 **그대로** 쓴다. `finalize_started_ms`는 102 정의대로 커밋이 아닌 "진입"이다. `chunks.retries`는 v1대로 항상 결측 |
| 110 4절·B1 | 110 함수·모듈 무변경. B1 메모(선택 인자)는 AC-5 import 테스트 보존을 위해 바깥 조립(`live_facts`)으로 바꿨다 |
| 108 | `segment_facts(pre_merge=…)` 그대로 |
| 099 9절 | 종료 시각은 커밋 직후, 오디오 삭제 전. 기록기 호출(커밋 → 삭제 → 기록)은 F1 |
| 101 G-Z5 | 닫힌 채. 측정기를 만드는 제품 코드 없음 |

**충돌·미정의(총괄 결정 필요, T1~T5를 막지 않음)**

- C1. 102 5절 `resource`의 "최대 RSS MiB **차이**": `ru_maxrss`는 회수된 자식 중 최댓값이라 두 시점의 차가 의미가 없다. 111은 "창 안에서 최고값이 올랐을 때의 끝 값"만 쓰고 아니면 자원 전체를 비운다(102 모델이 두 값을 함께 요구). 102 v2에서 CPU 차이와 최고값을 나누는 것을 제안한다(F3).
- C2. 089 3절·102 5절의 `RUSAGE_CHILDREN` 차이는 프로세스 전체 값인데 앱 프로세스에 `pipeline.py` 밖의 자식(재시작 풀, 라이브 녹화 ffmpeg, API yt-dlp·ffprobe)이 있다. 111 장부는 `pipeline.py` 안만 안다. 실제 읽기 함수 설치는 F2 관문(장부 확장 또는 작업자 `RUSAGE_SELF`) 뒤다.
- C3. 089 3절 `device: cpu`·`classifier.checkpoint_sha256 프로세스당 1회 계산`: 장치는 `panns.py` 안 문자열이고 체크포인트는 작업자가 읽는다. 메인 프로세스에서 복사·해시하면 실제 값과 어긋날 수 있어 111은 결측으로 둔다(F4).
- C4. 102 `recovery.restarts`: 복구 횟수를 저장하는 곳이 없어 복구된 분석은 `not_measured`, 측정기 있는 새 분석만 0이다. 복구 분석의 값은 DB 스키마 변경이 필요하다(F3).
