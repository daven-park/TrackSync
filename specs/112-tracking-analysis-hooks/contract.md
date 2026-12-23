# 112 계약

1~8절은 **확정**이며 T1~T5의 기준이다(spec "결정 기록"·"총괄 확정 결정" Q1~Q3, 2026-12-23). 9절은 선행 계약과의 관계·충돌이다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·099·101·102·104·105·106·110·111 계약은 **바뀌지 않는다**(111 계약에 더하는 것은 3·4·7절에 적은 것뿐).

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/ingest/pipeline.py` (배정) | `AnalysisHooks`·콜백 타입·`ANALYSIS_HOOKS`·`fresh_analysis_timer`, `AnalysisTimer(hooks=…)`, `run_youtube_job`·`run_upload_job` 배선 | T1 |
| 같은 파일 | `_cleaned`·`_finish`, `process_*_job` 바깥 `finally`, `finalize_source` 삭제 뒤 표시 | T2 |
| 같은 파일 | 첫 단계 `started`, `_TimedExecutor` 완료 수, `_chunks_committed` → `progress` | T3 |
| `src/setlister/ingest/monitor.py` (배정) | `run_monitor`가 훅이 있을 때 측정기 팩토리를 `finish_monitor(..., timer_factory=…)`로 넘기고, `finish_monitor`가 녹화 검사 통과 뒤에만 측정기를 만들어 `process_upload_job(..., timer=…)`로 넘김 | T4 |
| `src/setlister/ingest/pipeline.py` | `_pre_merge` SELECT를 측정기 잠금 밖으로 | T5 |
| `tests/analysis_hooks_fixtures.py` (새 도우미) | 8.1절 | T1(만듦), T2~T5(덧붙임) |
| `tests/test_analysis_hooks.py` (새, `pytest.mark.unit`) | 2·3절 | T1 |
| `tests/test_analysis_hooks_finished.py` (새, unit) | 4.3절, 8.2절 | T2 |
| `tests/test_analysis_hooks_progress.py` (새, unit) | 4.1·4.2절, 8.3절 | T3 |
| `tests/test_analysis_hooks_monitor.py` (새, unit) | 3.2절, 8.4절 | T4 |
| `tests/test_analysis_hooks_isolation.py` (새, unit) | 6·7절, 8.5절 | T5 |

- `ingest/pipeline.py`에 더하는 import는 `from dataclasses import dataclass` 하나다. `monitor.py`는 새 import가 없다(기존 `from setlister.ingest import pipeline`으로 `pipeline.ANALYSIS_HOOKS`·`pipeline.AnalysisTimer`·`pipeline.fresh_analysis_timer`를, 기존 `from collections.abc import Callable`을 쓴다).
  **두 파일 모두 `setlister.pipeline`·`setlister.tracking`·`setlister.api`·`resource`·`inspect`를 import하지 않고 `os.environ`을 새로 읽지 않는다.** 기존 import는 그대로다.
- **등록 없음**: `src/`·`scripts/`에서 `ANALYSIS_HOOKS`에 대입하는 곳은 `pipeline.py`의 정의 한 줄(`ANALYSIS_HOOKS: AnalysisHooks | None = None`)뿐이다. T5 테스트가 `ast`로 확인한다.
- **측정기 있는 `finalize_source`**: `src/`에서 `finalize_source(...)`에 `timer=` 키워드를 넘기는 곳은 `pipeline.py`의 `_extract_chunks_and_finish` 한 곳뿐이다(spec FU-3). T5 테스트가 `ast`로 확인한다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·`# pragma: no cover` 금지. Protocol·추상 클래스·새 pydantic 모델을 만들지 않는다. 새 dataclass는 `AnalysisHooks` 하나다.
- 새 의존성·락파일·DB 스키마·환경 변수·스레드·타이머 없음. 네트워크·서브프로세스·파일 쓰기 없음. 로그는 6절 문구만.

## 2. 훅 타입 (T1)

```python
type AnalysisStarted = Callable[[int, int], None]  # (source_id, started_ms) 첫 단계 커밋 직후
type AnalysisProgress = Callable[[int, int, int], None]  # (source_id, chunks_done, at_ms) 청크 결과 커밋 직후
type AnalysisFinished = Callable[[int, AnalysisTiming], None]  # (source_id, timing) 종료 커밋·오디오 삭제 뒤


@dataclass(frozen=True, slots=True, kw_only=True)
class AnalysisHooks:
    """Where a fresh analysis tells the outside it started, progressed and finished (specs/112). Off unless installed."""

    started: AnalysisStarted
    progress: AnalysisProgress
    finished: AnalysisFinished


# A separate launcher installs the hooks before the application starts (specs/112 F2); nothing in the tree does.
ANALYSIS_HOOKS: AnalysisHooks | None = None


def fresh_analysis_timer() -> AnalysisTimer | None:
    """A timer for a new analysis when hooks are installed, read once here (specs/112 R2)."""
    hooks = ANALYSIS_HOOKS
    return None if hooks is None else AnalysisTimer(hooks=hooks)
```

- 위치: `AnalysisTimer` 정의 **뒤**, `_ActivityLedger` 앞. 콜백 타입은 `AnalysisTiming` 뒤에 둔다(`AnalysisTimer`가 `AnalysisHooks`를 주석에서 쓰므로 `from __future__ import annotations`에 기댄다, 이미 있음).
- `AnalysisTimer.__init__`에 키워드 `hooks: AnalysisHooks | None = None`을 **마지막에** 더해 `self._hooks`에 둔다. 다른 인자·기본값·111 동작은 그대로다. `fresh_analysis_timer()`는 `wall_ms`·`monotonic_ns`·`children_usage`·`resource_supported`를 넘기지 않는다(기본값, 자원 없음 — spec F5).
- `hooks is None`인 측정기(111 테스트, `fresh_analysis_timer` 밖에서 만든 것)는 콜백을 하나도 부르지 않는다.

## 3. 진입점 (T1·T4)

### 3.1 `run_youtube_job`·`run_upload_job` (T1)

```python
def run_youtube_job(source_id: int, url: str, *, processor: ChunkProcessor = stub_processor) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    timer = fresh_analysis_timer()
    with SessionLocal() as session:
        if timer is None:
            process_youtube_job(session, source_id, url, processor=processor)
        else:
            process_youtube_job(session, source_id, url, processor=processor, timer=timer)
```

- `run_upload_job`도 같은 모양이다(`process_upload_job(session, source_id, uploaded_path, processor=processor)` / `…, timer=timer)`).
- 시그니처는 바뀌지 않는다. 훅이 없으면 호출 인자가 지금과 **같다**(키워드는 `processor` 하나, spec 관찰 2).

### 3.2 `run_monitor`·`finish_monitor` (T4)

> 정정(T4 전, spec AC-4 우선): 첫 판의 "`run_monitor`가 측정기를 먼저 만듦(eager)"은 녹화가 없을 때도 측정기를 만들어 AC-4와 어긋났다. 측정기는 **`finish_monitor`의 정상 녹화 분기에서만, 팩토리로 늦게** 만든다.

```python
def finish_monitor(
    session: Session,
    source: SourceRecord,
    monitor: StreamMonitorRecord,
    reason: MonitorStopReason,
    processor: ChunkProcessor,
    *,
    timer_factory: Callable[[], pipeline.AnalysisTimer | None] | None = None,
) -> None
```

- `finish_monitor` 본문은 지금 그대로 두고 정상 분기의 `process_upload_job` 호출만 바꾼다. 녹화 검사는 **지금의 한 줄**(`if not recording.exists() or recording.stat().st_size == 0:`)을 그대로 한 번만 쓴다 — 팩토리를 위해 `exists()`·`stat()`를 다시 부르거나 검사를 앞으로 옮기지 않는다.
- 없음·0바이트 분기(`FAILED` → `notify_job_finished` → 커밋 → `remove_source_dir` → `return`)는 `timer_factory`를 **읽지도 부르지도 않는다**. 측정기·콜백 0, 동작·SQL·로그 무변경.
- 정상 분기: `source.status = QUEUED` → `session.commit()`(그대로) 다음, 기존 `try` **앞**에서 측정기를 만들고 `try` 안 호출을 고른다.

```python
    source.status = SourceStatus.QUEUED
    session.commit()
    timer = None if timer_factory is None else timer_factory()
    try:
        if timer is None:
            pipeline.process_upload_job(session, source.id, recording, processor=processor)
        else:
            pipeline.process_upload_job(session, source.id, recording, processor=processor, timer=timer)
    except Exception:
        logger.exception("Could not analyse the recording for source %s", source.id)
```

- `timer_factory`가 `None`이면(기본, 훅 없음, 복구) 호출 인자가 지금과 같다(키워드 `processor` 하나). 팩토리가 `None`을 돌려줘도(훅이 그 사이 꺼짐) 같다.
- 팩토리는 `try` 밖에서 부른다. 넘기는 팩토리는 `pipeline.fresh_analysis_timer`뿐이고 전역 한 번 읽기 + 대입만 하는 `AnalysisTimer.__init__`라 실패하지 않는다. 팩토리 예외를 잡는 새 경로는 만들지 않는다(커버리지용 분기 없음).
- `run_monitor`: 마지막 줄 `finish_monitor(session, source, monitor, reason, processor)`를 아래로 바꾼다. 측정기를 만들지 않고 **훅이 있을 때 팩토리만** 넘긴다.

```python
        if pipeline.ANALYSIS_HOOKS is None:
            finish_monitor(session, source, monitor, reason, processor)
        else:
            finish_monitor(session, source, monitor, reason, processor, timer_factory=pipeline.fresh_analysis_timer)
```

- 훅 확인은 "팩토리를 넘길지"만 정한다. 실제 훅 객체는 `fresh_analysis_timer()`가 측정기를 만들 때 **한 번** 읽어 그 분석 내내 쓴다(spec R2). 둘 사이에 훅이 꺼지면 측정기 없이 지금처럼 돈다.
- 줄이 110자를 넘으면 `ruff format`이 나누는 대로 둔다(문구·인자 동일).

- `recover_monitors`·`recover_monitors_on_startup`·`check_window`는 바꾸지 않는다(복구, spec Q3). `recover_monitors_on_startup`은 `finish_monitor`를 위치 인자 5개로 부르므로 `timer_factory`가 `None` → 녹화가 정상이어도 측정기 0. `resume.py`는 열지 않는다.

## 4. 콜백 시점 (T2·T3)

측정기가 있고 `hooks is not None`일 때만. 모든 콜백은 6절 격리 안에서, **어떤 `pipeline.py` 잠금도 쥐지 않은 채** 작업 스레드에서 동기로 부른다.

### 4.1 `started` (T3)

- `_stage(name)`이 측정기에서 **처음** 불릴 때만 판단한다(YouTube는 `"download"`, 업로드·녹화는 `"extract"` — 둘 다 첫 단계 `commit()` 직후 자리, 111 3절). 이후 `_stage` 호출은 `started`를 부르지 않는다.
- 그 시각을 기록했으면(시계 성공) 잠금을 놓은 뒤 `hooks.started(source_id, 그 값)`. 시계가 실패해 그 단계가 비면 부르지 않는다(경고는 111 6절 그 단계 이름 1건뿐, 훅 쪽 추가 경고 없음).
- 넘긴 값은 그 분석의 `timing()`이 돌려줄 `download_started_ms`(YouTube) 또는 `extract_started_ms`(업로드)와 **같다**(새 시계 호출 없음).

### 4.2 `progress` (T3)

- `_TimedExecutor.submit`은 안쪽 `submit`이 성공하면 시작 시계 성공 여부와 **무관하게** 완료 콜백을 붙인다. 콜백은 (a) 시작 시계가 있었으면 지금처럼 그 청크 시간을 두고, (b) `not future.cancelled() and future.exception() is None`이면 측정기의 완료 수를 1 늘린다. 콜백 등록에 성공한 수도 센다.
  (a)·(b)는 서로의 실패에 영향받지 않는다(각각 `except Exception`, 경고 단계 `"chunk_wall"`). 111 측정값(`chunk_wall_seconds` 규칙 포함)은 바뀌지 않는다.
- `_extract_chunks_and_finish`: `process_chunks(...)`가 **정상 반환한 직후**, `finalize_source` 앞에서 `timer._chunks_committed()`(측정기 있을 때만).
- `_chunks_committed()`: 훅이 있고, `_executor_factory`가 감싼 팩토리를 돌려줬고(실패 아님), 제출 수 == 콜백 등록 수일 때 측정기 `wall_ms()`를 한 번 읽어 `hooks.progress(source_id, 완료 수, 그 값)`. 하나라도 아니면 부르지 않는다. 시계 예외는 경고 단계 `"progress"`.
  훅이 없으면 시계를 읽지 않는다(111 시계 호출 순서 그대로).
- 시계 호출 순서(훅 있을 때): YouTube `download → extract → segmenting → progress → finalize → terminal`, 업로드 `extract → segmenting → progress → finalize → terminal`(spec O9).
- 완료 수는 `process_chunks`가 `DONE`으로 둔 청크 수와 같다(`with executor:`의 `shutdown(wait=True)` 뒤 `commit`, spec 관찰 4). 추가 SQL이 없다.

### 4.3 `finished` (T2)

- `_cleaned()`: 오디오 삭제 성공 표시. 부르는 곳은 측정기 있을 때 (1) `finalize_source`의 `remove_source_dir(source.id)` 정상 반환 직후, (2) `process_youtube_job`·`process_upload_job`의 `except`에서 `remove_source_dir(source_id)` 정상 반환 직후·`raise` 앞. 상태만 바꾸고(잠금 안) 실패할 수 없다.
- `process_*_job`의 구조(둘 다):

```python
    source = _get_source_or_raise(session, source_id)
    token = _ACTIVITY.enter(timer)
    try:
        ...  # 111 본문 그대로 + except 경로의 remove_source_dir 뒤 `if timer is not None: timer._cleaned()`
    finally:
        _ACTIVITY.leave(token)
        if timer is not None:
            timer._finish()
```

- `_finish()`: 잠금 안에서 훅이 있고 `_cleaned`가 표시됐고 아직 보내지 않았을 때만 "보냄"으로 표시한다. 잠금을 놓은 뒤 `timing = self.timing()`, `hooks.finished(source_id, timing)`을 **한 `try` 안에서** 부른다(`ValidationError` 포함 `Exception` → 경고 단계 `"finished"`).
  한 측정기에서 많아야 한 번이다.
- 결과: 정상·부분 → `finalize_source` 삭제 뒤 표시, `finally`에서 보냄. 실패 → `except` 삭제 뒤 표시, `finally`에서 보낸 뒤 원래 예외 전파. 111 O6(첫 삭제 실패 → `FAILED` 재커밋 → 두 번째 삭제 성공) → 한 번, `terminal_ms`는 두 번째 커밋. 마지막 삭제 실패 → 표시 없음 → 보내지 않음, 삭제 예외 전파.
- 보낼 때 그 분석은 이미 장부에 없다(`leave` 뒤). 세션에는 커밋되지 않은 변경이 없다.

## 5. 시각 출처와 F1·F4 연결 (설계, 112 구현 아님)

| F1이 넘길 값 | 출처 | 비고 |
|---|---|---|
| `analysis_started(started_at=…)`, `RunOpening.start_time_ms`, 102 `registered_ms` | `started`의 `started_ms` = `finished`의 `timing.download_started_ms or extract_started_ms`(같은 값) | `started`가 없었으면(첫 단계 시계 실패) F1은 `finished`에서 여는 사건 없이 `analysis_finished`만 부르고 `registered_ms`는 F1이 정한다(F1 결정) |
| `analysis_progress(chunks_done=…, at=…)` | `progress`의 두 인자 | 분석당 한 번(spec 관찰 5) |
| `analysis_finished(ended_at=…)`, 102 `terminal_ms` | `timing.terminal_ms` | `None`이면 111 `IncompleteTimingError` → F1이 기록만 건너뜀 |
| 102 `as_of_ms` | F1이 스냅샷을 읽은 직후 자기 시계 | 110 계약 그대로 |
| `created_at`(분석 키) | F1이 새 세션으로 읽은 110 스냅샷 `sources.created_at` | 112는 넘기지 않음(가림) |
| `git_sha`·`classifier_is_stub`·`resource_supported` | F1(런처 설정)·`timing.classifier_is_stub`·`timing.resource_supported` | 111 5절 |

- F4 재조정은 측정기·콜백과 무관하다. lifespan의 `recover_on_startup` 뒤(같은 자리), 110 사실로 `analysis_finished`를 다시 부른다. 실시간 기록이 있으면 측정이 달라 `CONFLICT`(첫 기록 유지, 102 10절), 없으면(spec R5 마지막 삭제 실패·훅 실패·종료와 훅 사이 프로세스 종료) 처음 기록한다. **112는 복구에 새 타이머·스레드를 만들지 않는다.**
- F2 등록은 런처(`scripts/local_recognition.py`의 `LOCAL_RECOGNIZER`와 같은 방식)가 `from setlister.api.main import app` 뒤 `pipeline.ANALYSIS_HOOKS = live_tracking.hooks(lambda: getattr(app.state, "tracking", None))` 꼴로 한다. 기록기가 없거나 닫혔으면 F1 콜백이 아무것도 하지 않는다. `api/main.py` lifespan 순서(추적 열기 → 복구 → 전송 시작)는 그대로다.
- F3(106 C3): `artifacts=`와 `artifact_uploads=True`는 F1·F2와 **같은 변경**에서 켠다. C2 사용자 결정 전에는 둘 다 켜지 않는다.

## 6. 실패 허용·동시성·가림 (T2·T3·T5)

- 콜백 호출(과 `_finish`의 `timing()`)은 `except Exception`으로 감싸고 `logger.warning("Analysis hook skipped %s for source %s", step, source_id)`만 남긴다(`exc_info` 없음, 값·경로·예외 문구 없음). `step`은 `"started"`·`"progress"`·`"finished"` 중 하나다. `BaseException`은 잡지 않는다.
  `_chunks_committed`의 시계 실패는 111 문구 `"Analysis timing skipped %s for source %s"`에 단계 `"progress"`다.
- 콜백 실패는 분석 상태·커밋·SQL·오디오 삭제·예외 전파·다음 콜백 호출을 바꾸지 않는다(`started`가 실패해도 `progress`·`finished`는 불린다).
- 잠금: 측정기 잠금·장부 잠금을 쥔 채 콜백·`timing()`·DB를 부르지 않는다(7절 포함). 잠금 순서는 111 그대로 장부 → 측정기 한 방향이다.
- 가림: 콜백 인자는 2절 타입뿐이고 세션·ORM 객체·처리 함수·경로를 넘기지 않는다.

## 7. 병합 전 읽기 (T5, 111 4.2절 수정)

```python
    def _pre_merge(self, session: Session, source_id: int) -> None:
        try:
            spans = _read_pre_merge(session, source_id)
        except Exception:
            spans = None
            logger.warning("Analysis timing skipped %s for source %s", "pre_merge", source_id)
        with self._lock:
            self._pre_merge_spans = spans
```

- `_read_pre_merge`·SQL·읽는 행·실패 결과(`None`)·로그는 111 그대로다. 달라지는 것은 SELECT 동안 측정기 잠금을 쥐지 않는다는 것뿐이다.

## 8. 테스트 입력과 기대값

합성 값만. 실제 DB·`data/`·파일 DB·`.env`·네트워크·서브프로세스·실제 ffmpeg·PANNs·`ProcessPoolExecutor`·`TestClient`·`time.sleep` 없음. 세션은 111 7절과 같다.
각 테스트 파일은 111 7절 autouse fixture(`DATA_ROOT` → `tmp_path`, `CHUNK_EXECUTOR_FACTORY` → `InlineExecutor`)에 더해 `ANALYSIS_HOOKS`를 `None`으로 되돌리는 autouse fixture를 둔다(`monkeypatch.setattr`). 실행 뒤 `_ACTIVITY`가 빈다.
`run_*_job`·`run_monitor`를 부르는 테스트는 `pipeline_module.SessionLocal`·`monitor_module.SessionLocal`을 in-memory `sessionmaker`로 바꾼다(기본 엔진 `data/setlister.db` 금지).

### 8.1 도우미 (`tests/analysis_hooks_fixtures.py`)

- 111 도우미(`analysis_timing_fixtures`)의 `T0`·`SECRET`·`pipeline_db`·`add_queued_source`·`ticking`·`InlineExecutor`·`two_chunk_processor`·`failing_second_processor`·`chunk_plan`·`MONO`와 110 `capture_sql`을 다시 내보낸다(import만, 111·110 도우미 무수정).
- `RecordedHooks`: 잠금으로 지킨 `events: list[tuple[str, int, int | None, int | None]]`(`("started", sid, ms, None)`·`("progress", sid, done, ms)`·`("finished", sid, None, None)`)와 `timings: list[AnalysisTiming]`, `hooks() -> AnalysisHooks`.
  선택 인자 `on_event: Callable[[str], None] | None`(콜백 안에서 상태 확인·예외 주입용, 이벤트 기록 뒤 부름).
- 시각 표(훅 있을 때, `T0 +` 절대값): 업로드 `UP_HOOK_WALL = (30000, 60000, 70000, 80000, 90000)`, YouTube `YT_HOOK_WALL = (60000, 120000, 150000, 200000, 240000, 270000)`.

### 8.2 `finished` (T2, 업로드는 `chunk_plan`·`two_chunk_processor`, `UP_HOOK_WALL` — 아래 시계는 `T0 +`)

| 경우 | 이벤트 | 측정·상태 |
|---|---|---|
| 정상 | `started(+30000)`, `progress(2, +70000)`, `finished` | `terminal_ms=+90000`, `done`. `finished` 순간 새 세션의 상태 `done`, `DATA_ROOT/<id>` 없음, `_ACTIVITY` 빔, 넘긴 측정 == 그 뒤 `timer.timing()` |
| 부분(`failing_second_processor`) | `progress(1, +70000)` 포함 셋 | `partial` |
| 다운로드 실패(YouTube, 시계 `(60000, 65000)`) | `started(+60000)`, `finished` | `terminal_ms=+65000`, `failed`, `RuntimeError` 전파 |
| 추출 실패(시계 `(30000, 31000)`) | `started(+30000)`, `finished` | `progress` 없음, `failed`, 전파 |
| 마무리 실패(`merge_stored_segments` `RuntimeError`, 시계 `(30000, 60000, 70000, 80000, 85000)`) | 셋 | `terminal_ms=+85000`, `failed`, 전파 |
| 종료 뒤 삭제 실패(O6, `remove_source_dir` `side_effect=[OSError(), None]`, 시계 `(30000, 60000, 70000, 80000, 90000, 95000)`) | 셋, `finished` 1번 | `terminal_ms=+95000`, `failed`, `OSError` 전파 |
| 삭제 두 번 실패(`side_effect=[OSError(), OSError()]`, 시계는 O6와 같음) | `started`, `progress` (`finished` 없음) | `OSError` 전파, 경고 없음 |
| `finished`가 `RuntimeError()` | 셋 | 상태·DB 행·전파가 훅 없는 측정 실행과 같음, 경고 `Analysis hook skipped finished for source <id>` 1건 |
| 종료 시계가 `-1`(시계 `(30000, 60000, 70000, 80000)` 뒤 원시값 `-1`) | `started`, `progress` (`finished` 없음) | `done`, 경고 `finished` 1건(`timing()` `ValidationError`), 문구에 `-1` 없음 |
| 훅 없는 측정기(`AnalysisTimer()`) | 없음 | 111 측정 그대로 |

### 8.3 `started`·`progress` (T3)

| 경우 | 결과 |
|---|---|
| YouTube 정상(`YT_HOOK_WALL`) | `started(+60000)` 한 번(추출 단계에서 다시 없음), `progress(2, +200000)`, 측정 `download_started_ms=+60000`, `finalize_started_ms=+240000` |
| `started` 순간 | 새 세션 상태가 첫 단계(`downloading`·`extracting_audio`) |
| `progress` 순간 | 새 세션의 청크 상태가 커밋됨(`done` 2개), 소스 상태 `segmenting`, `finalize_started_ms` 아직 `None` |
| 첫 단계 시계 예외(업로드, 시계 `(RuntimeError(), 60000, 70000, 80000, 90000)`) | `started` 없음, `progress`·`finished` 있음, 경고는 111 `extract` 1건 |
| `progress` 시계 예외(시계 `(30000, 60000, RuntimeError(), 80000, 90000)`) | `progress` 없음, 경고 `Analysis timing skipped progress …` 1건, `finished` 있음 |
| 단조 시계 첫 값 예외(`(RuntimeError(), 12_500_000_000, 20_000_000_000)` — 첫 청크 시간 없음) | `chunk_wall_seconds is None`(111 규칙), `progress(2, …)`는 그대로 |
| `started`·`progress`가 `RuntimeError()` | 다음 콜백 모두 불림, 경고 각 1건, 상태·DB 행 같음 |
| SQL | 훅 있는 측정 실행 == 훅 없는 측정 실행(`capture_sql`) |

### 8.4 진입점 (T1·T4)

| 경우 | 결과 |
|---|---|
| 훅 없음, `run_youtube_job`·`run_upload_job` | `process_*_job` 목의 `call_args.kwargs == {"processor": p}`, `AnalysisTimer`를 `Mock(side_effect=AssertionError)`로 바꿔도 통과 |
| 훅 있음 | 목의 `kwargs["timer"]`가 `AnalysisTimer`, 호출마다 다른 객체, 실제 실행(`run_upload_job`, in-memory)에서 콜백 셋 |
| 진입 뒤 교체 | 첫 분석의 `started` 콜백 안에서 `ANALYSIS_HOOKS = B` → 그 분석의 `progress`·`finished`는 A, B 0번 |
| 훅 없음, `run_monitor`(가짜 `popen`, 즉시 종료) | `finish_monitor` 목의 `call_args.kwargs == {}`(위치 인자 5개), `pipeline.fresh_analysis_timer`·`AnalysisTimer`를 `Mock(side_effect=AssertionError)`로 바꿔도 통과 |
| 훅 있음, `run_monitor` | `finish_monitor` 목의 `call_args.kwargs == {"timer_factory": pipeline.fresh_analysis_timer}`(위치 인자 5개 그대로), `run_monitor` 안에서 `AnalysisTimer`가 만들어지지 않음(`Mock(side_effect=AssertionError)`) |
| `finish_monitor` 직접, 정상 녹화(0바이트 아님) + 팩토리 | 팩토리 1번, `process_upload_job` 목 kwargs가 `{"processor": p, "timer": 팩토리가 준 측정기}`. 팩토리가 `None`을 주면 `{"processor": p}`. 실제 실행(`run_monitor` 훅 있음, in-memory)에서 콜백 `started → progress → finished` |
| `finish_monitor` 직접, 녹화 없음·0바이트(parametrize) + 훅 설치 + 팩토리 `Mock(side_effect=AssertionError)` | 팩토리 0번, 콜백 0, `process_upload_job` 미호출, `failed`·알림 1건·폴더 없음(기존 `test_finish_monitor_fails_and_notifies_when_there_is_no_recorded_audio`와 같은 결과). `run_monitor`로 끝까지 돌려도(녹화 파일 안 씀) 같음 |
| 훅 있음, `recover_monitors_on_startup`(정상 녹화 파일 있음)·`resume.reprocess_sources` | `pipeline.fresh_analysis_timer`·`AnalysisTimer`가 불리지 않고(`Mock(side_effect=AssertionError)`) 콜백 0, `process_upload_job` 목 kwargs에 `timer` 없음, `finish_monitor` kwargs에 `timer_factory` 없음 |

### 8.5 격리·동시성·구조 (T5)

- 동시: 엔진 둘·스레드 둘·`ThreadPoolExecutor`, `threading.Barrier`(시간 제한 5초)로 구간 단계에서 맞춘 두 업로드 → 각 `RecordedHooks`의 이벤트가 자기 source id만, 순서 `started → progress → finished`, 측정 청크 시간 개수가 자기 청크 수.
- 잠금 없음: 세 콜백 안에서 다른 스레드로 `timer.timing()`과 `_ACTIVITY.enter(None)`/`leave`를 돌려 `join(5)` 뒤 살아 있지 않다.
- 병합 전 읽기: 엔진 `before_cursor_execute`에서 병합 전 SELECT(`FROM segments` + `ORDER BY`, 측정기 있을 때 첫 것)를 만나면 다른 스레드로 `_ACTIVITY.enter(None)`/`leave`를 돌려 `join(5)` 뒤 끝나 있다(T5 전 코드에서는 실패 — RED). 측정 `pre_merge`는 111 7.2·AC-3과 같다.
- 구조(`ast`): `src/`·`scripts/`에서 `ANALYSIS_HOOKS` 대입이 정의 한 줄뿐, `finalize_source(…, timer=…)` 호출이 `ingest/pipeline.py` 한 곳뿐, `ingest/pipeline.py`·`monitor.py` import에 `setlister.pipeline`·`setlister.tracking`·`setlister.api` 없음. 콜백 인자 타입이 2절과 같고(`int`·`AnalysisTiming`) 이벤트·측정 JSON에 `SECRET` 없음.

## 9. 선행 계약과의 관계·충돌

| 선행 | 관계 |
|---|---|
| 099 9절 1~3 | 1(커밋 → 오디오 삭제 → 기록)은 `finished` 시점으로, 3(시작·진행)은 `started`·`progress`로 자리를 만든다. 2(`recorder is None`이면 건너뜀)와 반환값 무시는 F1 몫. 4(재조정)는 F4 |
| 101 7절 G-Z5 | 닫힌 채. 등록이 없어 콜백이 운영에서 불리지 않는다 |
| 102 3·5절 | `registered_ms` = `analysis_started` 시각을 `started_ms`로 맞춘다(5절). 측정 경계 무변경 |
| 105·106 C1~C4 | C1(L1) 통과 상태, **C2 미결(사용자)**, C3은 F3에서 F1·F2와 한 변경, C4는 Dev. 112는 어느 것도 바꾸지 않는다 |
| 110 B2(a)·B3·B4 | B2 = (a) 모듈 수준 훅 자리. B3·B4는 F1·F4 |
| 111 3·4.1·4.2절 | `AnalysisTimer`에 `hooks` 키워드 추가, `_TimedExecutor` 완료 콜백 항상 등록(4.2), `_pre_merge` 잠금 밖 읽기(7절). 측정값·로그 문구·기존 시그니처 불변. 111 F1 "`resume`은 측정기를 만들지 않음" 유지 |

**충돌·미정의(T1~T5를 막지 않음. K1은 Q2와 함께 총괄 승인 — 분석당 한 번·`DONE`만, K2·K3은 F1·FU-1 몫)**

- K1. 099 9절 3 "청크 결과 커밋 뒤 `analysis_progress`"는 청크마다를 뜻할 수 있지만 `process_chunks`가 한 번만 커밋한다. 112는 분석당 한 번(spec F7).
- K2. 101 `analysis_started`의 `started_at`과 102 `registered_ms`의 관계는 102 5절대로 같은 값으로 둔다. 첫 단계 시계가 실패한 분석의 여는 시각은 F1 결정(5절 표).
- K3. 111 R7 "검증 예외는 그 값만 `None`"과 실제 `timing()` 전체 `ValidationError`(spec FU-1). 112는 `finished`를 건너뛰어 분석을 지킨다. 칸별 검증은 111 계약 수정으로 따로.
