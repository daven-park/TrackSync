# 101 계약

1~6절은 **확정**이며 T1~T5의 기준이다. 7절은 후속 관문 기록으로 이 스펙의 완료 조건이 아니다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/lifecycle.py` (새 파일) | outbox 경로, 수명주기 열기·닫기, 전송 스레드 | T1~T4 |
| `src/setlister/api/main.py` | lifespan에서 열기·시작·닫기, `app.state.tracking` | T5 |
| `tests/conftest.py` | 추적 환경변수를 지우는 자동 픽스처 1개 | T5 |

- `lifecycle.py`가 import하는 것: 표준 라이브러리(`logging`, `math`, `threading`, `time`, `collections.abc`, `pathlib`), `httpx`(타입 `BaseTransport`만), `sqlalchemy`(`Engine` 타입·`SQLAlchemyError`),
  같은 패키지의 공개 이름 — `config.TrackingConfig`·`TrackingConfigError`·`load_tracking_config`, `outbox.OutboxError`·`TrackingOutbox`·`make_outbox_engine`·`ensure_outbox_schema`,
  `recorder.OutboxRecorder`, `rest.MlflowRestClient`·`build_http_client`, `sender.OutboxSender`·`PassResult`·`ArtifactUpload`. 밑줄 이름은 import하지 않는다.
- `lifecycle.py`는 `setlister.api`·`setlister.ingest`·`setlister.db`·numpy·torch·mlflow를 import하지 않는다. `DATA_ROOT`는 인자로 받는다.
- `setlister/ingest/`·`setlister/db/` 모듈은 `setlister.tracking`을 import하지 않는다(파이프라인 연결은 Z2).
- `outbox.py`·`sender.py`·`recorder.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`와 그 테스트, `tests/test_architecture.py`는 **수정하지 않는다**. 새 의존성·락파일 변경 없음.
- 로그는 `logging.getLogger("setlister.tracking")`. 경로·URI·salt·예외 메시지 원문(설정 오류 제외)을 로그에 넣지 않는다.
- 구현이 하나뿐인 Protocol·추상 클래스는 만들지 않는다. 시계는 `Callable[[], int]`(ms) 인자다. `Any`·맨 컬렉션·`# type: ignore` 금지.

## 2. outbox 경로 — `lifecycle.py` (T1)

```python
OUTBOX_PATH_ENV = "SETLISTER_TRACKING_OUTBOX_PATH"
DEFAULT_OUTBOX_DIRNAME = "tracking"
DEFAULT_OUTBOX_FILENAME = "outbox.db"


class TrackingLifecycleError(Exception): ...


def resolve_outbox_path(environ: Mapping[str, str], *, data_root: Path) -> Path: ...
```

순서대로 검사하고 처음 어긴 규칙의 문구로 `TrackingLifecycleError`(경로 원문을 넣지 않는다, 원인 예외를 연결하지 않는다 — `from None`).

1. `root = data_root.resolve()`.
2. `environ.get(OUTBOX_PATH_ENV)`가 빈 문자열이 아니면 `path = Path(값)`:
   - `path.is_absolute()`가 아니면 → `tracking outbox path must be absolute`
   - `path.resolve()`가 `root`와 같거나 `root` 안(`is_relative_to(root)`)이면 → `tracking outbox path must be outside the audio data root`
   - 통과하면 `path.resolve()`를 돌려준다. **디렉터리를 만들지 않는다**(없으면 2절 뒤 `make_outbox_engine`이 `OutboxError`로 거절한다).
3. 변수가 없거나 빈 문자열이면 `path = root.parent / DEFAULT_OUTBOX_DIRNAME / DEFAULT_OUTBOX_FILENAME`:
   - `path`가 `root` 안이면(예: `root`가 파일시스템 루트라 `root.parent == root`) → `tracking outbox path must be outside the audio data root`
   - `path.parent.mkdir(exist_ok=True)`(부모를 더 만들지 않음 — `parents=False`). `OSError`면 → `tracking outbox directory could not be created`
   - `resolved = path.resolve()`. `resolved`가 `root`와 같거나 `root` 안이면(이미 있던 `tracking` 디렉터리나 `outbox.db`가 심볼릭 링크·Windows junction으로 `root` 안을 가리킴) → `tracking outbox path must be outside the audio data root`.
     만든 디렉터리는 지우지 않는다.
   - `resolved`를 돌려준다(2의 변수 경로와 같이 링크를 푼 실제 경로).

- 포함 판정은 두 갈래 모두 **링크를 푼 경로**(`resolve()`)로 한다. 3의 첫 어휘 검사는 디렉터리를 만들기 전에 파일시스템 루트를 거르는 용도로 남긴다.

- `data_root`는 존재하지 않아도 된다(앱이 첫 작업에서 만든다). `resolve()`는 `strict=False`.
- 반환 경로는 `remove_source_dir`(`DATA_ROOT/<id>` 삭제)와 모니터 창 삭제(`DATA_ROOT/<id>/live/…`)의 대상 밖이다.

## 3. 수명주기 열기 — `lifecycle.py` (T2)

```python
DRAIN_INTERVAL_SECONDS = 10.0
DRAIN_LIMIT = 20
STOP_JOIN_SECONDS = 10.0
SENDER_THREAD_NAME = "setlister-tracking-sender"


def wall_clock_ms() -> int:  # time.time_ns() // 1_000_000
    ...


class TrackingRuntime:
    def __init__(
        self,
        *,
        engine: Engine,
        http: httpx.Client,
        recorder: OutboxRecorder,
        sender: OutboxSender,
        interval_seconds: float = DRAIN_INTERVAL_SECONDS,
        drain_limit: int = DRAIN_LIMIT,
        join_seconds: float = STOP_JOIN_SECONDS,
    ) -> None: ...
    @property
    def recorder(self) -> OutboxRecorder: ...
    @property
    def running(self) -> bool: ...  # 스레드가 살아 있음
    @property
    def closed(self) -> bool: ...  # 자원을 놓았음
    def start(self) -> None: ...  # 4절
    def close(self, *, join_seconds: float | None = None) -> bool: ...  # 5절


def open_tracking_runtime(
    environ: Mapping[str, str],
    *,
    data_root: Path,
    transport: httpx.BaseTransport | None = None,
    clock_ms: Callable[[], int] = wall_clock_ms,
    upload_artifacts: ArtifactUpload | None = None,
    interval_seconds: float = DRAIN_INTERVAL_SECONDS,
    drain_limit: int = DRAIN_LIMIT,
    join_seconds: float = STOP_JOIN_SECONDS,
) -> TrackingRuntime | None: ...
```

**`TrackingRuntime.__init__`** 인자 검사(프로그래머 오류이므로 `ValueError`, 수명주기 열기 전에 호출자가 고정값을 넘긴다):
`interval_seconds`·`join_seconds`가 유한하고 `> 0`이 아니면 `ValueError("tracking runtime intervals must be positive and finite")`,
`drain_limit`이 `bool`이거나 `< 1`이면 `ValueError("tracking drain limit must be a positive integer")`. 스레드는 만들기만 하고 시작하지 않는다(`daemon=True`, 이름 `SENDER_THREAD_NAME`).

**`open_tracking_runtime`** — 예외를 밖으로 던지지 않는다(인자 `ValueError` 제외: 위 검사는 자원을 만들기 **전에** 같은 문구로 먼저 한다).

| 단계 | 하는 일 | 실패 | 경고 로그 (한 줄) | 정리 |
|---|---|---|---|---|
| 1 | `config = load_tracking_config(environ)` | `None` | 없음 | — (아무것도 만들지 않음) |
| | | `TrackingConfigError` | `tracking disabled: <고정 문구>` (`str(exc)`, 089 AC-2가 원문 없음을 보장) | — |
| 2 | `path = resolve_outbox_path(environ, data_root=data_root)` | `TrackingLifecycleError` | `tracking disabled: <고정 문구>` | — |
| 3 | `engine = make_outbox_engine(path)` → `ensure_outbox_schema(engine)` | `OutboxError`·`SQLAlchemyError`·`OSError` | `tracking disabled: <예외 클래스 이름>` | 엔진이 만들어졌으면 `engine.dispose()` |
| 4 | `http = build_http_client(config.timeout_seconds, transport)` | `Exception` | 같음 | `engine.dispose()` |
| 5 | `outbox = TrackingOutbox(engine)`, `recorder = OutboxRecorder(outbox, salt=config.salt)`, `client = MlflowRestClient(config.uri, http)`, `sender = OutboxSender(outbox, client, experiment=config.experiment, clock_ms=clock_ms, upload_artifacts=upload_artifacts)`, `TrackingRuntime(...)` | `Exception` | 같음 | `http.close()`, `engine.dispose()` |

- 성공하면 정보 로그 `tracking enabled`(경로·URI 없음) 뒤 `TrackingRuntime`. 기록기·전송자는 **같은 `TrackingOutbox`(같은 엔진)**을 쓴다. 엔진은 1개다.
- `open_recorder`를 부르지 않는다(엔진을 돌려주지 않아 공유·정리가 불가능하다). 단계 3은 `open_recorder`와 같은 예외 집합을 잡는다.
- 단계 2~5의 정리는 `try/except` 한 곳에서 "만들어진 것만" 역순으로 놓는다. 정리 중 예외는 다시 던지지 않는다(삼키고 같은 경고 한 줄만).

## 4. 전송 스레드 — `TrackingRuntime.start` (T3)

- `start()`: 닫혔으면 `RuntimeError("tracking runtime is closed")`. 이미 시작했으면 아무것도 하지 않는다. 아니면 스레드를 시작한다.
- 스레드 본문:

```text
loop:
    cycle()
    if stop.wait(interval_seconds): break   # 멈춤 신호가 오면 즉시 깨어 끝난다
cycle():
    repeat drain_limit times:
        if stop.is_set(): return
        try: result = sender.run_once()
        except Exception as exc: warn "tracking sender pass failed: <클래스 이름>"; continue
        if result == PassResult.IDLE: return
```

- 첫 주기는 시작 직후 바로 돈다(대기 없음). `run_once`는 099에서 예외를 내지 않지만, 스레드를 지키기 위해 넓게 잡는다(의도된 넓은 catch).
- `STORE_ERROR`·`LEASE_LOST`·`RETRY_SCHEDULED`·`STOPPED`·`DELIVERED`·`FINALIZED`는 같은 주기의 다음 패스로 넘어간다(상한 `drain_limit`).
- 같은 outbox를 연 수명주기가 여럿이면(여러 프로세스) 각자 스레드를 돌린다. 한 행은 099 리스 소유자 하나만 다룬다. 전송자 소유자 토큰은 수명주기마다 새로 만든다(`OutboxSender` 기본값).

## 5. 종료 — `TrackingRuntime.close` (T3·T4)

```text
close(join_seconds=None) -> bool:
    if closed: return True
    stop.set()
    if thread was started:
        thread.join(join_seconds if not None else self.join_seconds)
        if thread.is_alive():
            warn "tracking sender still running at shutdown"
            return False                      # 자원을 닫지 않는다
    release once: http.close(); engine.dispose()   # 각각 예외는 클래스 이름만 경고하고 계속
    closed = True
    return True
```

- 합류하지 못한 경우(진행 중 HTTP·SQLite 대기) HTTP 클라이언트·엔진을 **닫지 않는다**. 그 스레드가 쓰는 자원을 다른 스레드가 닫는 경합이 없다. 다시 `close()`하면 다시 합류를 시도한다.
  데몬 스레드라 프로세스 종료를 막지 않는다. 잡혀 있던 리스는 만료(120초) 뒤 다음 프로세스가 이어받는다(099 멱등 재전송).
- 시작하지 않은 수명주기의 `close()`는 합류 없이 자원만 놓고 `True`.
- `closed` 뒤 기록기 호출은 예외 없이 `bool`을 돌려준다(`dispose`한 엔진은 필요하면 새 연결을 연다. 기록기는 099대로 모든 예외를 삼킨다).
- `join_seconds` 인자는 유한하고 `> 0`이어야 한다(아니면 3절 같은 `ValueError`).

## 6. 앱 lifespan — `api/main.py` (T5)

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    jwt_secret()
    Base.metadata.create_all(engine)
    tracking = open_tracking_runtime(os.environ, data_root=pipeline.DATA_ROOT)
    app.state.tracking = tracking
    try:
        recover_on_startup()
        recover_monitors_on_startup()
        if tracking is not None:
            tracking.start()
        yield
    finally:
        if tracking is not None:
            tracking.close()
```

- import: `from setlister.ingest import pipeline`(호출 시점에 `pipeline.DATA_ROOT`를 읽어 테스트의 `monkeypatch.setattr(pipeline, "DATA_ROOT", …)`를 따른다),
  `from setlister.tracking.lifecycle import open_tracking_runtime`. 기존 import·라우터·미들웨어·`/health`·`install_oauth_session`은 그대로다.
- `jwt_secret()` 실패·`create_all` 실패는 수명주기를 열기 **전**이라 정리할 것이 없다. 열기 뒤 실패(복구 예외)는 `finally`가 닫는다(시작 전이라 합류 없음).
- `close()`의 반환값으로 종료를 막지 않는다(경고는 4절 문구).
- 기존 docstring은 유지하고 "추적 수명주기는 복구 앞에서 열고, 전송은 복구 뒤 시작한다(specs/101)" 한 문장을 더한다.
- `tests/conftest.py`: 기존 `test_jwt_secret` 옆에 자동 픽스처

```python
@pytest.fixture(autouse=True)
def tracking_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tracking is off unless a test turns it on (specs/101); a developer's shell must not enable it."""
    monkeypatch.delenv("SETLISTER_TRACKING_URI", raising=False)
    monkeypatch.delenv("SETLISTER_TRACKING_OUTBOX_PATH", raising=False)
```

## 7. 후속 관문 (이 스펙 밖)

| 관문 | 규칙 |
|---|---|
| G-Z2 기록기 접근 | Z2는 `app.state.tracking`(`TrackingRuntime | None`)의 `.recorder`를 쓴다. `recover_on_startup`·백그라운드 작업에 넘기는 시그니처는 Z2가 정하고 `main.py`(A 소유)를 함께 고친다. 099 9절 1~5 그대로(커밋 뒤 기록, 오디오 삭제 뒤 종료 기록, 반환값 무시) |
| G-Z5 artifact | 101은 `upload_artifacts=None`이라 종료 사건은 artifact 단계 없이 `finalized`가 된다. **Z2가 `analysis_finished`를 켜기 전에** Z5가 업로더를 넘기거나, 사용자가 "artifact 없는 v1 Run"을 수용해야 한다. 그 전에는 Z2를 Dev에서 켜지 않는다(이미 `finalized`된 Run은 099가 다시 보내지 않는다) |
| G-Z3 앱 DB | outbox를 앱 DB로 옮기면 3절 단계 2·3이 앱 엔진 공유로 바뀌고 5절 `engine.dispose()`는 수명주기 소유가 아니게 된다 |
| G-Z6 운영 | `SETLISTER_TRACKING_OUTBOX_PATH`·기본 경로·백업을 `deploy/README.md`에 적고, Dev에서 컨테이너 재생성·MLflow 중단·재시작 뒤 Run 1개를 확인한다(089 AC-17) |
| 다중 프로세스 | outbox는 같은 호스트 로컬 파일시스템에만 둔다. NFS 등은 지원하지 않는다 |
