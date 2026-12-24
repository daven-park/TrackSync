# 116 계약

1~6절은 T1~T3의 기준이다. **확정**(2026-12-24 총괄 — 7절 D1~D6·Q3을 `007ebc6` 권고 그대로). 값·이름·문구·시그니처는 구현에서 그대로 복사한다.
4절(T3)은 확정됐고 **106 C2 사용자 결정**(T3에만 걸린 외부 활성화 선행 조건)이 2026-12-24 내려졌다(선택지 1 — 보존·114/115 수동 재시도만, 폐기·끝내기 없음). 4절은 그대로 구현한다. T1·T2에 남은 미결 설계 항목은 없다.
여기 적지 않은 089·099·101·102·104·105·106·108~113 계약은 **바뀌지 않는다.** 112 계약은 5절(F1·F2·F3 설계)을 이 문서가 구체화하고, 1절 구조 단언 하나를 T3이 바꾼다(6.3절).

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/pipeline/live_tracking.py` (새) | 타입 별칭 둘·`_at`, `LiveTracking.__init__`·`_recorder`·`started`·`progress` | T1 |
| 같은 파일 | `AnalysisNotTerminalError`·`_registered_ms`, `LiveTracking.finished`·`hooks()` | T2 |
| 같은 파일 | `install_live_tracking` | T3 |
| `src/setlister/api/main.py` | lifespan의 `open_tracking_runtime` 호출에 키워드 하나 | T3 |
| `scripts/live_tracking.py` (새) | 런처: getter·설치·`uvicorn.run` | T3 |
| `tests/live_tracking_fixtures.py` (새 도우미) | 5.1절 | T1(만듦), T2·T3(덧붙임) |
| `tests/test_live_tracking_open.py` (새, `pytest.mark.unit`) | 2·3.1·3.2절, 5.2절 | T1 |
| `tests/test_live_tracking_finished.py` (새, unit) | 3.3절, 5.3절 | T2 |
| `tests/test_live_tracking_upload.py` (새, unit) | 3.3·3.4절, 5.4절 | T2 |
| `tests/test_live_tracking_activation.py` (새, `pytest.mark.integration` — 5.5 끝까지 경우가 `TestClient(main.app)`, CONTRIBUTING 5.2·`tests/conftest.py` 티어 훅) | 4절, 5.5절 | T3 |
| `tests/test_analysis_hooks_isolation.py`(unit)·`tests/test_tracking_upload_outbox.py`(integration)·`tests/test_tracking_lifespan.py`(integration) (기존, 티어 그대로) | 6.3절의 세 곳만 | T3 |

- `live_tracking.py`의 import는 아래가 **전부**다(T1 기준, T2·T3에서 늘어나는 것은 표 오른쪽).

| import | T1 | T2 추가 | T3 추가 |
|---|---|---|---|
| `collections.abc` `Callable` | ○ | | `Mapping` |
| `datetime` `UTC`·`datetime`·`timedelta` | ○ | | |
| `sqlalchemy` `select`, `sqlalchemy.orm` `Session` | ○ | | |
| `setlister.db.database` `SessionLocal`, `setlister.db.models` `SourceRecord` | ○ | | |
| `setlister.ingest.pipeline` `AnalysisHooks`·`AnalysisTiming` | | ○ | `from setlister.ingest import pipeline as ingest_pipeline` |
| `setlister.pipeline.analysis_snapshot` `epoch_ms` | ○ | `read_analysis_snapshot` | |
| `setlister.pipeline.live_facts` `IncompleteTimingError`·`live_analysis_facts` | | ○ | |
| `setlister.pipeline.backfill_plan` `assemble_run` | | ○ | |
| `setlister.tracking.config` `TrackingConfig` | ○ | | `TrackingConfigError`·`load_tracking_config` |
| `setlister.tracking.keys` `analysis_key` | | ○ | |
| `setlister.tracking.lifecycle` `TrackingRuntime`·`wall_clock_ms` | ○ | | |
| `setlister.tracking.outbox` `RunKind` | ○ | | |
| `setlister.tracking.payload` `RunContext`·`build_opening_tags` | ○ | | |
| `setlister.tracking.recorder` `OutboxRecorder` | ○ | | |

- **`setlister.api`·`os`·`logging`·`threading`·`resource`·`inspect`·`httpx` 금지.** 로거·잠금·스레드·전역 상태·캐시를 만들지 않는다. `from __future__ import annotations`를 쓴다.
- **역방향**: `api`·`ingest`·`db`·`tracking`·`segmentation`·`recognition`의 어떤 파일도 `setlister.pipeline.live_tracking`을 import하지 않는다(모든 태스크). T1·T2에서는 `src/`·`scripts/` 전체에 importer가 0이다. T3에서는 `scripts/live_tracking.py` 하나다.
- **등록**: T1·T2에서 `src/`·`scripts/`의 `ANALYSIS_HOOKS` 대입은 112 정의 한 줄뿐이다(112 isolation 테스트 무수정 통과). T3에서 `live_tracking.py`의 `install_live_tracking` 안 한 줄이 더해진다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·`# pragma: no cover` 금지. Protocol·추상 클래스·새 pydantic 모델 없음. 새 클래스는 `LiveTracking`·`AnalysisNotTerminalError` 둘이다.
- 새 클래스·함수는 T1 `LiveTracking`, T2 `AnalysisNotTerminalError`·`_registered_ms`, T3 `install_live_tracking`뿐이다.
- 새 의존성·락파일·DB 스키마·환경 변수 이름 없음(기존 `SETLISTER_TRACKING_*`만 읽음, T3). 네트워크·서브프로세스·파일 쓰기는 기존 기록기·전송자를 거치는 것뿐.

## 2. 형태 (T1)

```python
"""Record fresh analyses in the tracking outbox through the 112 hooks (specs/116). Off until installed."""

type RuntimeGetter = Callable[[], TrackingRuntime | None]
type SessionFactory = Callable[[], Session]


class AnalysisNotTerminalError(ValueError):  # T2
    """The finished hook found no terminal analysis to record."""


def _at(ms: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)


class LiveTracking:
    def __init__(
        self,
        config: TrackingConfig,
        *,
        runtime: RuntimeGetter,
        session_factory: SessionFactory = SessionLocal,
        clock_ms: Callable[[], int] = wall_clock_ms,
    ) -> None: ...

    def hooks(self) -> AnalysisHooks:  # T2
        return AnalysisHooks(started=self.started, progress=self.progress, finished=self.finished)

    def _recorder(self) -> OutboxRecorder | None:
        runtime = self._runtime()
        if runtime is None or runtime.closed:
            return None
        return runtime.recorder
```

- 생성자는 인자를 비공개 속성에 두기만 한다(검증·I/O 없음). 생성 뒤 바뀌는 속성이 없다.
- `_at`은 099 기록기 모듈 함수 `recorder._milliseconds`와 왕복이 정확하다(`timedelta(milliseconds=)` 정수, 부동소수 없음). T1 테스트가 경계값(`0`·`T0`·`2**41`)으로 고정한다.
- **T1은 `__init__`·`_recorder`·`started`·`progress`만** 만든다. `finished`와 `hooks()`는 T2다(빈 몸체·자리 표시 메서드를 만들지 않음). T1 테스트는 측정기에 `AnalysisHooks(started=lt.started, progress=lt.progress, finished=<도우미 기록>)`을 넘긴다(5.1절 `live_hooks_without_finished`).

## 3. 콜백 (T1·T2)

모든 콜백은 **처음에** `recorder = self._recorder()`이고 `None`이면 즉시 `return`(세션·시계·outbox 접근 0, 로그 0 — spec R5). 세션은 `with self._session_factory() as session:` 안에서만 쓰고 기록기 호출 **전에** 닫는다. 예외는 잡지 않는다(D6, 112 R6가 잡음).

### 3.1 `started(source_id: int, started_ms: int) -> None` (T1)

```python
        with self._session_factory() as session:
            row = session.execute(
                select(SourceRecord.created_at, SourceRecord.platform).where(SourceRecord.id == source_id)
            ).one()
        tags = build_opening_tags(
            RunContext(
                run_kind=RunKind.LIVE,
                platform=None if row.platform is None else row.platform.value,
                git_sha=self._config.git_sha,
                created_ms=epoch_ms(row.created_at),
                registered_ms=started_ms,
            )
        )
        recorder.analysis_started(source_id, row.created_at, started_at=_at(started_ms), tags=tags)
```

- 행이 없으면 `.one()`의 `NoResultFound`가 그대로 나간다(112가 경고 `started`).
- 결과: outbox `runs`에 키 `analysis_key(config.salt, source_id, created_at)` 행 하나(`run_kind=live`, `run_name=analysis-<앞 8자>`, `start_time_ms=started_ms`, 태그 = 위 `tags`). 반환값 무시.

### 3.2 `progress(source_id: int, chunks_done: int, at_ms: int) -> None` (T1)

```python
        with self._session_factory() as session:
            created_at = session.execute(
                select(SourceRecord.created_at).where(SourceRecord.id == source_id)
            ).scalar_one()
        recorder.analysis_progress(source_id, created_at, chunks_done=chunks_done, at=_at(at_ms))
```

- 등록되지 않은 키면 outbox가 `NOT_REGISTERED`(쓰기 없음)를 돌려주고 기록기가 `False` — 무시.

### 3.3 `finished(source_id: int, timing: AnalysisTiming) -> None` (T2)

```python
        with self._session_factory() as session:
            snapshot = read_analysis_snapshot(session, source_id)
        if snapshot is None:
            raise AnalysisNotTerminalError("analysis is not terminal")
        as_of_ms = self._clock_ms()
        registered_ms = _registered_ms(timing)
        facts = live_analysis_facts(
            snapshot, timing, git_sha=self._config.git_sha, registered_ms=registered_ms, as_of_ms=as_of_ms
        )
        plan = assemble_run(
            snapshot,
            facts,
            analysis_key=analysis_key(self._config.salt, source_id, snapshot.created_at),
            start_time_ms=registered_ms,
        )
        recorder.analysis_finished(
            source_id,
            snapshot.created_at,
            started_at=_at(plan.opening.start_time_ms),
            tags=plan.opening.tags,
            outcome=plan.terminal.outcome,
            ended_at=_at(plan.terminal.end_time_ms),
            record=plan.terminal.record,
            artifacts=plan.artifacts,
        )
```

```python
def _registered_ms(timing: AnalysisTiming) -> int:
    for value in (timing.download_started_ms, timing.extract_started_ms, timing.terminal_ms):
        if value is not None:
            return value
    raise IncompleteTimingError("timing has no terminal commit")
```

- `_registered_ms`가 쓰는 `IncompleteTimingError`는 `setlister.pipeline.live_facts`에서 import한다(T2 import 표의 `live_facts` 줄에 함께). 세 값이 모두 `None`이면 `live_analysis_facts`도 같은 오류를 내므로 순서만 앞당긴다.
- `registered_ms`(D3): 112 4.1절대로 첫 단계 시각 == `started`에 넘긴 값 → 여는 태그·`start_time_ms`가 `started` 때와 같다(outbox `_register`는 이미 있으면 `DUPLICATE`, 저장된 여는 값 유지).
- 오래 남는 인계: 기록기가 `encode_artifact_facts`로 스풀을 만들어 `add_terminal(..., artifact_spool=)` **한 트랜잭션**에 넣는다(105). `plan.artifacts is None`(`invalid_input`·`privacy_refused`)이거나 기록기의 인코딩이 실패하면 스풀 없는 종료 사건이다(D2 — 업로더 아래 `artifacts_absent`, C2).
- 실패(모두 112 경고 `finished` 1건): 스냅샷 SELECT 예외, `ValidationError`(110·111·102·104), `UnmergedSegmentsError`, `IncompleteTimingError`, `AnalysisNotTerminalError`, `ValueError`(키 형식). 기록기 내부 실패는 기록기가 `tracking recorder analysis_finished skipped: <형 이름>`로 남기고 `False`(099).
- 시계 순서: 스냅샷을 **읽은 뒤** `clock_ms()` 한 번(110 `as_of` = "읽은 시각"). 다른 시계 호출 없음.

### 3.4 동시성·종료·정리

- 콜백은 112대로 분석 작업 스레드에서 동기로, `pipeline.py` 잠금 없이 불린다. `LiveTracking`은 잠금이 없고 공유 가변 상태가 없다. outbox 쓰기 경합은 099 엔진(`BEGIN IMMEDIATE`, busy timeout 5초)과 기록기 예외 처리 몫이다.
- 종료: lifespan `finally`의 `tracking.close()` 뒤 `closed is True` → 이후 콜백은 건너뜀. 확인과 쓰기 사이의 닫힘은 막지 않는다(spec 관찰 6 — 쓰기는 오래 남고 다음 시작에 전송).
- 정리: 콜백마다 세션을 닫는다. 오디오 삭제는 112대로 `finished` **앞**이라 훅이 늦춰도 늦어지지 않는다. 훅은 파일을 만들거나 지우지 않는다.
- `finished`가 오지 않은 분석의 열린 Run은 남는다(D4, F4).

## 4. 활성화 (T3 — 106 C2 사용자 결정 2026-12-24, 범위 변경 없음)

### 4.1 `install_live_tracking`

```python
def install_live_tracking(environ: Mapping[str, str], *, runtime: RuntimeGetter) -> bool:
    """Install the live hooks when tracking is configured; the app then uploads artifacts too (specs/116 D1)."""
    if ingest_pipeline.ANALYSIS_HOOKS is not None:
        raise RuntimeError("analysis hooks are already installed")
    try:
        config = load_tracking_config(environ)
    except TrackingConfigError:
        return False
    if config is None:
        return False
    ingest_pipeline.ANALYSIS_HOOKS = LiveTracking(config, runtime=runtime).hooks()
    return True
```

- 설정 오류 문구·환경 값을 돌려주거나 남기지 않는다(lifespan이 `tracking disabled: …`를 따로 남김, 101).

### 4.2 `api/main.py` (한 줄)

```python
    tracking = open_tracking_runtime(
        os.environ, data_root=pipeline.DATA_ROOT, artifact_uploads=pipeline.ANALYSIS_HOOKS is not None
    )
```

- 다른 줄·import·순서(추적 열기 → 복구 → 전송 시작)는 그대로. `ANALYSIS_HOOKS`는 lifespan 시작 때 한 번 읽는다(런처가 `uvicorn.run` 전에 넣음).

### 4.3 `scripts/live_tracking.py`

```python
"""Run the TrackSync API with live MLflow analysis tracking (specs/116). Local opt-in; Dev waits for C4."""


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    import uvicorn

    from setlister.api.main import app
    from setlister.pipeline.live_tracking import install_live_tracking
    from setlister.tracking.lifecycle import TrackingRuntime

    def runtime() -> TrackingRuntime | None:
        value = getattr(app.state, "tracking", None)
        return value if isinstance(value, TrackingRuntime) else None

    if not install_live_tracking(os.environ, runtime=runtime):
        parser.error("live tracking needs a valid SETLISTER_TRACKING_URI configuration")
    uvicorn.run(app, host=args.host, port=args.port, workers=1)


if __name__ == "__main__":
    main()
```

- `parser.error`는 종료 코드 2, 문구에 환경 값 없음. 환경 변수를 쓰거나 `.env`를 읽지 않는다. `workers=1` 고정(훅은 프로세스 전역).

## 5. 테스트 입력과 기대값

합성 값만. 실제 앱 DB·`data/`·실제 outbox·`.env`·네트워크·서브프로세스·실제 ffmpeg·PANNs·`ProcessPoolExecutor`·`time.sleep` 없음. outbox는 `tmp_path/"tracking"/"outbox.db"`(파일, 099 엔진 그대로), 앱 DB는 112 `pipeline_db()`(in-memory) — `session_factory`는 같은 엔진의 `sessionmaker`.
각 파일은 112 8절 autouse fixture(`DATA_ROOT` → `tmp_path/"sources"`, `CHUNK_EXECUTOR_FACTORY` → `InlineExecutor`, `ANALYSIS_HOOKS` → `None`, `extract_and_chunk` 패치)를 그대로 둔다. MLflow는 `tracking_upload_fixtures.ArtifactMlflow` + `httpx.MockTransport`.

### 5.0 테스트 import 범위 (단계별)

| 태스크 | `setlister.pipeline.live_tracking`에서 | 그 밖의 `src` | 금지 |
|---|---|---|---|
| T1 | `LiveTracking`·`_at` | `tracking.lifecycle`(`open_tracking_runtime` — `artifact_uploads` 없이, `TrackingRuntime`)·`tracking.recorder._milliseconds`·`tracking.keys`·`tracking.payload`·`tracking.outbox`·`ingest.pipeline`·`db.*`·`pipeline.analysis_snapshot` | `finished`·`hooks()` 참조, `setlister.api`, `scripts`, `install_live_tracking` |
| T2 | + `AnalysisNotTerminalError` | + `pipeline.backfill_plan`·`pipeline.live_facts`·`tracking.sender`·`tracking.uploader`·`tracking.rest`·`tracking.spool`·`tracking.artifacts` | `setlister.api`, `scripts`, `install_live_tracking`, `open_tracking_runtime(artifact_uploads=True)` |
| T3 | + `install_live_tracking` | + `setlister.api.main`, `scripts/live_tracking.py`(`syspath_prepend`) | — |

- 새 테스트 파일이 import할 수 있는 테스트 모듈은 `live_tracking_fixtures` 하나다. `live_tracking_fixtures`는 기존 도우미 `analysis_hooks_fixtures`·`analysis_timing_fixtures`·`analysis_snapshot_fixtures`·`tracking_upload_fixtures`만 import한다(그들이 다시 import하는 도우미는 그대로). `test_*` 모듈·`conftest.py`에서 import하지 않는다 — 112 `measured`·YouTube 다운로드 패치는 도우미에 같은 꼴로 새로 쓴다. 기존 도우미는 고치지 않는다.
- 단계마다 바뀌는 구조 기대값은 도우미 상수 셋이다. 테스트 파일은 상수와 비교만 하고, 상수만 태스크마다 바꾼다.

| 상수 | T1 | T2 | T3 |
|---|---|---|---|
| `LIVE_TRACKING_IMPORTS` | 1절 표 T1 열 | + T2 열 | + T3 열 |
| `LIVE_TRACKING_IMPORTERS` (`src/`·`scripts/` 상대 경로) | 빈 집합 | 빈 집합 | `{"scripts/live_tracking.py"}` |
| `HOOK_ASSIGNMENTS` (경로, 줄 텍스트) | 정의 `ANALYSIS_HOOKS: AnalysisHooks \| None = None` 한 줄 | 같음 | + `src/setlister/pipeline/live_tracking.py`의 `install_live_tracking` 안 한 줄 |

### 5.1 도우미 (`tests/live_tracking_fixtures.py`)

- 112 `analysis_hooks_fixtures`의 `T0`·`SECRET`·`UP_HOOK_WALL`·`YT_HOOK_WALL`·`MONO`·`ticking`·`pipeline_db`·`add_queued_source`·`two_chunk_processor`·`failing_second_processor`·`chunk_plan`·`InlineExecutor`·`RecordedHooks`·`capture_sql`, 106 `tracking_upload_fixtures`의 `ArtifactMlflow`·`EXPERIMENT`·`FakeClock`를 다시 내보낸다(import만).
- 5.0절 상수 셋(`LIVE_TRACKING_IMPORTS`·`LIVE_TRACKING_IMPORTERS`·`HOOK_ASSIGNMENTS`).
- `CONFIG = TrackingConfig("http://mlflow:5000", EXPERIMENT, b"s" * 32, 5.0, "0123abc")`.
- `open_runtime(tmp_path, fake) -> TrackingRuntime`: `open_tracking_runtime({"SETLISTER_TRACKING_URI": …, "SETLISTER_TRACKING_SALT": "s"*32, "SETLISTER_GIT_SHA": "0123abc", "SETLISTER_TRACKING_OUTBOX_PATH": str(tmp_path/"tracking"/"outbox.db")}, data_root=tmp_path/"sources", transport=httpx.MockTransport(fake), join_seconds=0.2)` — **`start()`하지 않는다**(전송은 테스트가 `drain`으로).
- `live_hooks_without_finished(lt, recorded) -> AnalysisHooks`(T1): `started=lt.started`, `progress=lt.progress`, `finished=recorded`의 기록 콜백.
- `outbox_rows(path) -> dict[str, …]`·`outbox_bytes(path) -> bytes`(본 파일 + `-wal`): 표 읽기 전용(`mode=ro`) — 가림 단언용.
- `measured_upload(lt_hooks, session, sid, wall=UP_HOOK_WALL, processor=two_chunk_processor)`: 112 `measured`와 같이 측정기를 만들어 `process_upload_job` 실행. YouTube는 112 `test_analysis_hooks_progress.py`의 다운로드 패치와 같다.

### 5.2 `started`·`progress` (T1)

| 경우 | 결과 |
|---|---|
| 업로드 정상 | `runs` 1행: 키 = `analysis_key(CONFIG.salt, sid, created_at)`, `start_time_ms=T0+30000`, 태그 = `build_opening_tags(RunContext(LIVE, "upload", "0123abc", epoch_ms(created_at), T0+30000))`(7개, `tracksync.registered_at` = `T0+30000`의 ISO). 진행 사건 1개 `chunks_done=2` |
| 부분(`failing_second_processor`) | 진행 `chunks_done=1` |
| YouTube 정상 | `start_time_ms=T0+60000`, 태그 `platform=youtube` |
| 런타임 `None`(getter가 `None`) | outbox 파일 없음, 앱 DB SELECT 0(`capture_sql`의 `live_tracking` 쪽 문장 0 — 분석 SQL은 훅 없는 측정 실행과 같음) |
| 런타임 닫힘(`close()` 뒤) | outbox 바이트 그대로(`outbox_bytes` 전후 같음) |
| `started`의 행 없음(존재하지 않는 id로 직접 호출) | `NoResultFound`가 나감(직접 호출), 측정기 경유면 112 경고 `started` 1건·분석 `done` |
| outbox 쓰기 실패(`TrackingOutbox.register`·`add_progress`를 `OutboxError` 내게 monkeypatch) | 기록기 경고 `tracking recorder analysis_started skipped: OutboxError`·`… analysis_progress …` 각 1건, 112 경고 0, 분석 `done`·SQL·오디오 삭제 같음 |
| `_at` | `0`·`T0`·`2**41`에서 `setlister.tracking.recorder._milliseconds(_at(ms)) == ms` |
| 가림 | outbox 바이트·`caplog.text`에 `SECRET`·원본 경로(`str(tmp_path)`)가 없음 |
| 구조 | `ast` import 집합 == `LIVE_TRACKING_IMPORTS`, `src/`·`scripts/` importer == `LIVE_TRACKING_IMPORTERS`, 역방향 0, `ANALYSIS_HOOKS` 대입 == `HOOK_ASSIGNMENTS`(5.0절 — T1 값: 열 T1·빈 집합·정의 한 줄), 112 isolation·`test_tracking_upload_outbox.py`·`test_tracking_lifespan.py` 무수정 |

### 5.3 `finished` (T2)

| 경우 | 결과 |
|---|---|
| 업로드 정상·부분 | 종료 사건 1개 + 스풀 1행. 파일을 다시 연 `load_artifact_bundle(outbox, key)` `ready`, 파일 경로·바이트 == 같은 스냅샷·측정·`as_of`로 직접 부른 `assemble_run(...).bundle`(키는 기록기 소금 — `CONFIG.salt`와 같음). `runs` 여는 태그 == 5.2와 같음 |
| 추출 실패(시계 `(T0+30000, T0+31000)`) | `failed` 종료 + 스풀, `RuntimeError` 전파 그대로 |
| YouTube 다운로드 실패 | `failed`, `start_time_ms=T0+60000` |
| 첫 단계 시계 실패(시계 `(RuntimeError(), T0+60000, T0+70000, T0+80000, T0+90000)`) | `started` 없음 → `finished`가 처음 등록: `start_time_ms = terminal_ms = T0+90000`, 태그 `registered_at` 같은 값 |
| `as_of` | `clock_ms`가 스냅샷 SELECT **뒤** 한 번(호출 순서 기록) |
| 종료 시계 `-1`(112 8.2) | `finished` 안 불림 → 종료 사건 없음, 열린 행(D4) |
| `live_analysis_facts`를 `IncompleteTimingError`로 바꿈(monkeypatch) | 112 경고 `finished` 1건, 종료 사건 없음, 분석 결과·DB·전파 같음 |
| 스냅샷 SELECT 예외(세션 팩토리가 `OperationalError` 내는 세션) | 같음 |
| `AnalysisNotTerminalError` | `read_analysis_snapshot`을 `None`으로 바꿈 → 경고 1건 |
| artifact 거절(`setlister.pipeline.backfill_plan.snapshot_artifact_facts`를 `ArtifactPrivacyError` 내게 monkeypatch → `privacy_refused`, `build_artifact_bundle`을 합성 `ValidationError` 내게 → `invalid_input`, parametrize) | 종료 사건 있음·스풀 없음(D2), 경고 0 |
| 런타임 `None`·닫힘 | SELECT·시계·outbox 0 |

### 5.4 업로더 인계·동시성·종료 (T2)

| 경우 | 결과 |
|---|---|
| 5.3 정상 outbox를 `OutboxSender(outbox, MlflowRestClient(...), experiment=EXPERIMENT, clock_ms=FakeClock, upload_artifacts=SpoolArtifactUploader(outbox, client)).drain(limit=10)` | `PassResult.FINALIZED` 포함, 가짜 라벨 순서 = 106 `test_sender_finalizes_after_uploading_the_bundle`와 같은 꼴(PUT 11개, `manifest.json` 마지막, 그 뒤 `runs/update`·`runs/set-tag`), 저장소 == 묶음 바이트, 스풀 `None`, 행 `finalized`, Run 상태 `FINISHED`(부분도 `FINISHED`, 실패 `FAILED`) |
| 5.3 artifact 거절 outbox를 같은 전송자로 | 행 `stopped`·`artifacts_absent`(106 AC-7), `finalize` 없음 — C2가 다룰 행임을 확인만 |
| 동시 두 업로드(엔진 둘·스레드 둘·`Barrier(2, timeout=5)`, 같은 런타임) | 키 둘, 각 키의 사건만, 둘 다 스풀 `ready` |
| 분석 도중(`progress` 콜백 직후) 런타임 `close()` | 그 뒤 `finished`가 쓰지 않음 → 그 키는 여는 행 + 진행만(D4) |
| 가림 | 가짜 MLflow가 받은 모든 요청 본문·경로, outbox 바이트, 로그에 `SECRET`·원본 경로가 없음 |

### 5.5 활성화 (T3)

| 경우 | 결과 |
|---|---|
| `install_live_tracking({}, runtime=…)` / 틀린 설정(`SETLISTER_TRACKING_SALT` 짧음) | `False`, `ANALYSIS_HOOKS is None` |
| 유효 설정 | `True`, `ANALYSIS_HOOKS`가 `AnalysisHooks`이고 세 콜백이 한 `LiveTracking`의 메서드 |
| 이미 설치됨 | `RuntimeError("analysis hooks are already installed")`, 값 그대로 |
| lifespan, 훅 없음 | `open_tracking_runtime` 캡처의 `artifact_uploads is False` |
| lifespan, 훅 있음 | `artifact_uploads is True` |
| 끝까지: 유효 환경 + `install_live_tracking(env, runtime=lambda: main.app.state.tracking)` + `TestClient(main.app)`(가짜 MLflow transport를 넣는 캡처) 안에서 `run_upload_job` 하나(in-memory `SessionLocal`) → 런타임 전송 | 행 `finalized`, 묶음 업로드, `manifest.json` 마지막 |
| 런처 `main([])`, 설정 없음 | `SystemExit(2)`, `uvicorn.run` 미호출(monkeypatch), 훅 `None` |
| 런처, 유효 설정 | `uvicorn.run(app, host="127.0.0.1", port=8000, workers=1)` 한 번, 그 전에 훅 설치 |
| 구조 | 5.0절 상수 T3 값으로 T1 구조 테스트가 무수정 통과. `ANALYSIS_HOOKS` 대입 = 정의 한 줄 + `install_live_tracking` 한 줄, `main.py`의 `open_tracking_runtime` 키워드 `artifact_uploads`의 `ast.unparse` == `"pipeline.ANALYSIS_HOOKS is not None"`, `live_tracking` importer는 `scripts/live_tracking.py` 하나 |

## 6. 실패·가림 표와 기존 테스트 변경

### 6.1 실패 표

| 실패 | 처리 | 분석 영향 |
|---|---|---|
| 런타임 없음·닫힘 | 즉시 반환, 로그 없음 | 없음 |
| 앱 DB 읽기(세 콜백) | 예외 → 112 경고 `<step>` | 없음 |
| outbox 잠김·쓰기 실패 | 기록기 경고(형 이름만), `False` | 없음 |
| 사실·묶음 검증 | 예외 → 112 경고 `finished` | 없음 |
| artifact 거절(`invalid_input`·`privacy_refused`)·스풀 인코딩 실패 | 스풀 없는 종료 사건(D2) | 없음. 업로더 아래 행 멈춤(C2) |
| `finished` 미호출(112 R5·`-1` 시계·프로세스 종료) | 여는 행만(D4) | 없음. F4 |
| `BaseException` | 잡지 않음(112) | 112와 같음 |

### 6.2 가림

- 읽는 열: `sources.created_at`·`sources.platform`(3.1·3.2), 110 스냅샷(3.3). 제목·URL·채널·메모·사용자·원본 경로를 읽지 않는다.
- 로그: 112 `Analysis hook skipped %s for source %s`와 099 기록기 문구뿐. `live_tracking.py`는 로그를 남기지 않는다.

### 6.3 T3이 바꾸는 기존 테스트 (이 셋만)

세 파일의 기존 `pytestmark`는 바꾸지 않는다 — `test_analysis_hooks_isolation.py` unit, `test_tracking_upload_outbox.py`·`test_tracking_lifespan.py` integration.

| 파일 | 지금 | T3 뒤 |
|---|---|---|
| `test_analysis_hooks_isolation.py` | `test_hooks_are_never_registered_and_imports_stay_inside_ingest`: 대입 한 곳(정의) | 이름 `test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest`(Q3 확정), 대입 정확히 두 곳 = 정의 한 줄 + 설치 지점 **하나**(`pipeline/live_tracking.py`의 `install_live_tracking` 안, 다른 함수·파일이면 실패). 나머지 단언(`finalize_source(timer=)` 한 곳, `ingest/pipeline.py`·`monitor.py`의 import 금지 집합) 글자 그대로 |
| `test_tracking_upload_outbox.py` | `test_app_lifespan_keeps_artifact_uploads_off`: 키워드 없음 | `test_app_lifespan_ties_artifact_uploads_to_the_hooks`: 키워드 하나, `ast.unparse` == `"pipeline.ANALYSIS_HOOKS is not None"` |
| `test_tracking_lifespan.py` | `enabled` fixture `capture(environ, *, data_root)` | `capture(environ, *, data_root, artifact_uploads)` + `assert artifact_uploads is False`, 나머지 그대로 |

## 7. 결정 (2026-12-24 총괄 확정 — 권고 그대로)

| # | 결정 | 권고 | 대안·이유 | 태스크 |
|---|---|---|---|---|
| D1 | 활성화 스위치 | lifespan `artifact_uploads=pipeline.ANALYSIS_HOOKS is not None` | (a) 런처가 두 값을 따로 — 빠뜨리면 반쪽 (b) 환경 변수 — 런처 없이 업로더만 켜짐 | T3 |
| D2 | 스풀 없는 종료 | 기록(멈춤 행 보존 — C2 결정: 114·115 수동 재시도만, 폐기·끝내기 없음) | 건너뜀 — 영원히 열린 Run | T2 |
| D3 | 등록 시각 | 첫 단계, 없으면 `terminal_ms` | `as_of_ms` — 시작이 끝보다 늦음 | T2 |
| D4 | 열린 Run | 116 범위 밖 — 복구를 F4로 **미룸**(재시작 복구 요구사항의 완료 아님) | 116에서 `FAILED`로 닫기 — C2·F4와 겹침 | T2 |
| D5 | 런처 | `scripts/live_tracking.py`, 설정 없으면 종료 코드 2 | `src/` 진입점 — 구조 규칙상 `api`·`pipeline` 둘 다 불가 | T3 |
| D6 | 예외 | 112 R6 한 곳 | 훅 안에서 다시 잡기 — 경고 중복 | T1·T2 |
| Q3 | isolation 테스트 이름 | `test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest`, 단일 설치 지점·import 경계 단언 유지 | 이름 유지 — 단언과 이름이 어긋남 | T3 |

- **미결**: 없음. 106 C2(Q2) 사용자 결정은 2026-12-24 선택지 1로 내려졌다(중단된 전송 보존, 관리자 수동 재시도만, 폐기·자동 삭제·자동 성공·artifact 없이 끝내기 없음) — 1~6절 변경 없음.

## 8. 선행 계약과의 관계

| 선행 | 관계 |
|---|---|
| 099 9절 1~3 | 1(커밋 → 오디오 삭제 → 기록)은 112 시점 그대로, 2(기록기 없음 → 건너뜀·반환값 무시)는 3절 첫 줄, 3은 3.1·3.2 |
| 101 3·7절 | `open_tracking_runtime` 시그니처 그대로(키워드 하나 사용), lifespan 순서 그대로. G-Z5는 T3에서 열린다(C2 결정됨 2026-12-24, 로컬 런처만 — Dev는 C4) |
| 102 5·10절 | `registered_ms` = `analysis_started` 시각(D3). 같은 여는 사건 → `DUPLICATE`, 다른 종료 → `CONFLICT`(첫 기록 유지) |
| 104·105·106 | 묶음·스풀·업로드 순서 그대로. C3 = T3 한 커밋 |
| 110·111·113 | `read_analysis_snapshot`·`live_analysis_facts`·`assemble_run` 무수정 재사용(113 FB-4) |
| 112 | 콜백 타입·시점·격리 그대로. 5절 F1·F2·F3 설계를 3·4절로 구체화. 1절 "등록 없음" 단언만 T3이 바꿈 |
| 114·115 | 멈춘 행 조회·requeue는 C2가 아니다. D2의 멈춤 행은 114로 보이고 115는 스풀 있는 행을 거절한다(115 D8) |
