# 100 곡명 추천 자식 프로세스 격리 계약

1~3절은 이 스펙의 확정 계약이다. 4절은 다음 연결을 위한 계약이며 이 스펙에서 구현하지 않는다.
순위 계약은 093 contract 1절(`SongRanker`·`RankedSong`), 관문·상태·보고서는 095 contract 1·2절을 그대로 쓴다. 여기서 다시 정의하지 않는다.

## 1. 격리 순위기 — `src/setlister/recognition/isolation.py` (T1)

새 의존성은 없다(표준 라이브러리 `multiprocessing`·`threading`·`os`·`time`과 기존 pydantic).
`setlister.api`, `setlister.ingest`, torch, numpy, `scripts/`를 import하지 않는다. `setlister.recognition.candidates`와 `setlister.recognition.runtime`(`RecognitionTimeout`)만 가져온다. runtime.py는 isolation.py를 import하지 않는다(순환 없음).

```python
class IsolationLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    load_timeout_seconds: float = Field(default=120.0, gt=0, le=900)  # spawn + import + load + Ready
    inference_timeout_seconds: float = Field(default=20.0, gt=0, le=300)  # 요청 하나의 왕복
    shutdown_grace_seconds: float = Field(default=5.0, gt=0, le=30)  # 종료 단계마다
    max_message_bytes: int = Field(default=65_536, ge=1_024, le=1_048_576)  # 한 방향 메시지 하나


class IsolatedRankerError(Exception):
    pass  # 인자는 고정 토큰 또는 예외 클래스 이름 하나뿐이다


class ChildProcess(Protocol):  # 표준 SpawnProcess의 모양. 가짜는 테스트에만 있다
    @property
    def exitcode(self) -> int | None: ...
    def is_alive(self) -> bool: ...
    def join(self, timeout: float | None = None) -> None: ...
    def terminate(self) -> None: ...
    def kill(self) -> None: ...
    def close(self) -> None: ...


type RankerLoader = Callable[[Path], SongRanker]
type ChildStarter = Callable[[Connection, RankerLoader, Path, int], ChildProcess]


def spawn_child(
    conn: Connection, load: RankerLoader, bundle: Path, max_message_bytes: int
) -> ChildProcess: ...


class IsolatedSongRanker:  # SongRanker를 만족한다
    def __init__(
        self,
        load: RankerLoader,
        limits: IsolationLimits | None = None,  # None이면 IsolationLimits() (ruff B008)
        *,
        start_child: ChildStarter = spawn_child,
    ) -> None: ...

    @property
    def model(self) -> str: ...  # Ready 전에는 IsolatedRankerError

    @property
    def alive(self) -> bool: ...  # 진단용. 시작했고 닫히지 않았고 자식이 살아 있음

    def start(self, bundle: Path) -> IsolatedSongRanker: ...  # 095 RecognitionRuntime의 load로 쓴다

    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...

    def close(self) -> None: ...  # 095 RecognitionRuntime의 release로 쓴다
```

`Connection`은 `multiprocessing.connection.Connection`이다. 생성자는 자식을 만들지 않는다. 자식은 `start()`에서만 생긴다.

### 1.1 메시지 규약

부모와 자식은 `Pipe(duplex=True)` 하나로 이야기한다. 메시지는 모두 pydantic 모델(frozen, `extra="forbid"`)의 JSON 바이트이며 `kind`로 구분한다.
보낼 때 `send_bytes(model.model_dump_json().encode())`, 받을 때 `recv_bytes(max_message_bytes)` 뒤 `TypeAdapter.validate_json`이다. `send`/`recv`(pickle)는 쓰지 않는다.

| 방향 | `kind` | 필드 |
|---|---|---|
| 부모→자식 | `rank` | `audio: str`, `start: float` |
| 부모→자식 | `stop` | 없음 |
| 자식→부모 | `ready` | `model: str` |
| 자식→부모 | `ranked` | `songs: list[RankedSong]` (093 모델 그대로) |
| 자식→부모 | `failed` | `error: str` (`max_length=100`, 예외 클래스 이름 또는 `reply_too_large`) |

- 자식은 보낼 바이트가 `max_message_bytes`를 넘으면 `ranked` 대신 `failed(error="reply_too_large")`를 보내고 계속 산다.
- 부모는 `recv_bytes`의 `EOFError`·`OSError`(크기 초과 포함)를 `child_lost`, 검증 실패(`ValidationError`)와 그 단계에 맞지 않는 `kind`를 `invalid_message`로 본다.
- Windows `PipeConnection.poll`은 끊긴 파이프에서 `OSError`를 던질 수 있다. 부모는 `poll`의 `EOFError`·`OSError`도 `child_lost`로 본다.

### 1.2 자식 쪽 (`spawn_child`, `child_main`, `watch_parent`)

```python
def child_main(
    conn: Connection,
    load: RankerLoader,
    bundle: Path,
    max_message_bytes: int,
    *,
    parent: Callable[[], BaseProcess | None] = multiprocessing.parent_process,
    exit_process: Callable[[int], object] = os._exit,
) -> None: ...


def watch_parent(sentinel: int | Connection, exit_process: Callable[[int], object]) -> Thread: ...
```

- `spawn_child`: `multiprocessing.get_context("spawn")`의 `Process(target=child_main, args=(conn, load, bundle, max_message_bytes), name="song-recognition-worker", daemon=True)`를 `start()`하고 돌려준다. **플랫폼과 관계없이 spawn**이다(Linux 3.12 기본 fork는 스레드가 있는 서버에서 안전하지 않다). `load`는 자식에서 이름으로 다시 import되므로 모듈 최상위 함수여야 한다. 아니면 `start()`가 pickle 예외를 던진다.
- `child_main` 순서:
  1. `parent()`가 None이 아니면 `watch_parent(parent().sentinel, exit_process)`를 시작한다. 이 스레드(daemon, 이름 `song-recognition-parent-watch`)는 `multiprocessing.connection.wait([sentinel])`로 부모 종료를 기다렸다가 `exit_process(70)`을 부른다. 추론이 막혀 있어도 부모가 죽으면 자식이 끝난다.
  2. `ranker = load(bundle)`. `Exception`이면 `failed(error=type(e).__name__)`를 보내고 돌아간다. 성공하면 `ready(model=ranker.model)`.
  3. 요청 루프: `recv_bytes(max_message_bytes)`가 `EOFError`·`OSError`이거나 검증에 실패하면 돌아간다(조용히 끝남). `stop`이면 돌아간다. `rank`이면 `ranker.rank(Path(audio), start)`를 한 번 부르고 `ranked` 또는 `failed(error=type(e).__name__)`를 보낸다. 보내기가 `OSError`이면 돌아간다.
  4. 돌아가기 전에 `conn.close()`. 경로·예외 메시지는 보내지도 로그로 남기지도 않는다.
- CPU 스레드 수는 자식 안의 로더가 정한다(연구 어댑터 `torch.set_num_threads(2)`, 095 contract 3절 그대로). 100은 환경 변수나 친화도를 건드리지 않는다.

### 1.3 부모 쪽 상태와 대기

- 잠금 두 개: **상태 잠금**(시작·닫힘 표시, 짧게만 잡음)과 **호출 잠금**(자식에 가 있는 요청은 최대 1개). 파이프는 호출 잠금을 가진 쪽만 읽고 쓰고 닫는다.
- 모든 대기에는 `time.monotonic()` 마감이 있다. `join()`·`recv_bytes()`를 마감 없이 부르지 않는다. 받기 전에 반드시 `poll(남은 시간)`이 참이어야 한다.

`start(bundle)`:

1. 상태 잠금 안에서 이미 시작했으면 `IsolatedRankerError("already_started")`. 아니면 시작 표시.
2. spawn 컨텍스트의 `Pipe()`로 부모·자식 끝을 만든다. `start_child(child_end, load, bundle, max_message_bytes)`가 예외를 던지면 두 끝을 닫고 닫힘 표시 후 `IsolatedRankerError(type(e).__name__)`(원인 연결 없이 `from None`).
3. 성공하든 실패하든 부모가 가진 **자식 끝을 바로 닫는다**. 그래야 자식이 죽을 때 부모 쪽에서 EOF가 보인다.
4. `load_timeout_seconds` 마감으로 답 하나를 받는다.
   - 마감 초과 → 종료 절차(1.4) 후 `RecognitionTimeout`.
   - `ready` → `model`을 기억하고 `self`를 돌려준다.
   - `failed` → 종료 절차 후 `IsolatedRankerError(error)`.
   - `child_lost`·`invalid_message`·`ranked` → 종료 절차 후 `IsolatedRankerError(<토큰>)`.

`rank(audio, start)`:

1. 마감 = 지금 + `inference_timeout_seconds`. 닫혔거나 시작 전이면 메시지 없이 `IsolatedRankerError("closed")`.
2. 호출 잠금을 마감까지 기다린다. 못 얻으면 종료 절차 후 `RecognitionTimeout`.
3. 잠금을 얻은 뒤 다시 닫힘을 확인한다(닫혔으면 1과 같음). `rank` 요청을 보낸다. 보내기 실패는 `child_lost`.
4. 마감까지 답을 기다린다.
   - 마감 초과 → 종료 절차 후 `RecognitionTimeout`.
   - `ranked` → `songs`를 그대로 돌려준다.
   - `failed` → 자식은 그대로 두고 `IsolatedRankerError(error)`.
   - `child_lost`·`invalid_message`·`ready` → 종료 절차 후 `IsolatedRankerError(<토큰>)`.
5. 호출 잠금은 `finally`에서 놓는다. 그 시점에 닫힘 표시가 있으면 파이프를 닫는다.

`close()`:

- 상태 잠금 안에서 닫힘 표시를 처음 세운 호출만 종료 절차를 한다. 나머지(동시 호출 포함)는 기다리지 않고 바로 돌아간다. 시작 전이면 표시만 한다.
- 호출 잠금을 `acquire(timeout=0)`으로 얻으면 요청이 없으므로 `stop`을 보내고(실패 무시) 종료 절차, 그 뒤 파이프를 닫고 잠금을 놓는다.
  얻지 못하면 요청이 자식에 가 있는 것이다. `stop` 없이 바로 terminate 단계로 간다. 자식이 끝나면 그 `rank`가 `child_lost`로 깨어나 파이프를 닫는다. 그래서 `close()`는 추론 상한을 기다리지 않는다.
- `close()`는 예외를 던지지 않는다.

### 1.4 종료 절차

`g = shutdown_grace_seconds`. 이미 끝난 자식이면 바로 5로 간다.

1. (`close()`의 정상 경로만) `stop`을 보낸 뒤 `join(g)`.
2. 살아 있으면 `terminate()` 후 `join(g)`. Linux는 SIGTERM, Windows는 `TerminateProcess`다.
3. 살아 있으면 `kill()` 후 `join(g)`. Linux는 SIGKILL이다.
4. 그래도 살아 있으면 `logger.warning("Song recognition worker did not exit")` 한 번. 핸들은 닫지 않는다(살아 있는 프로세스의 `close()`는 `ValueError`).
5. 끝났으면 `process.close()`로 핸들을 놓는다(`ValueError`는 무시).

- 부모가 종료 절차에 쓰는 시간은 최대 `3 × g`다. 따라서 부모 쪽 상한은 `start` ≤ 로드 상한 + 3g, `rank` ≤ 추론 상한 + 3g, `close` ≤ 3g다. 기본값으로 135초, 35초, 15초다.
- 정상 `close()`가 아닌 종료(시간 초과·사망·규약 위반·로드 실패)는 `logger.warning("Song recognition worker stopped: %s", <토큰 또는 클래스 이름>)`을 한 번 남긴다. `exc_info`·경로·메시지·pid는 남기지 않는다.
- 실패한 자식은 다시 띄우지 않는다. 이 `IsolatedSongRanker`는 닫힌 채로 남고, 프로세스를 재시작해야 다시 시도한다.
- 자식은 `daemon=True`라 부모가 정상 종료하면 `multiprocessing`의 종료 처리가 남은 자식을 terminate한다. 이것은 보조 장치이며 계약상 종료는 `close()`다.

### 1.5 명시적 한계

| 항목 | 값 | 비고 |
|---|---|---|
| 자식 프로세스 수 | 0 또는 1 | `start()`는 한 번만. 재시작 없음 |
| 자식에 가 있는 요청 | 최대 1 | 호출 잠금. 095 `TimedRanker` 실행 슬롯과 겹쳐 이중으로 막는다 |
| 로드·추론·종료 상한 | 120초·20초·단계마다 5초 | 잠정값(spec.md "정하지 못하는 것") |
| 메시지 크기 | 65,536바이트 | 양방향 |
| CPU 스레드 | 로더가 정함(연구 어댑터 2) | 100은 바꾸지 않음 |
| 메모리 | 상한 없음 | 자식을 끝내서 회수만 한다. 하드 상한은 범위 밖 |

## 2. 095 런타임 보강 — `src/setlister/recognition/runtime.py` (T2)

095 contract 1·2절은 아래 두 가지만 바뀐다. 나머지(상태 표, 필드, 기본값, 로그 문구, 실패 캐시)는 그대로다.

```python
class RecognitionRuntime:
    def __init__(
        self,
        config: RuntimeConfig,
        *,
        verify: Callable[[Path], None],
        load: Callable[[Path], SongRanker],
        clock: Callable[[], float] = time.perf_counter,
        memory_bytes: Callable[[], int | None] | None = None,
        release: Callable[[], None] | None = None,  # 100에서 추가
    ) -> None: ...

    def close(self) -> None: ...  # 100에서 추가
```

1. **`TimedRanker`**: 감싼 순위기가 `RecognitionTimeout`을 던지면 095 2절 4번의 트립과 똑같이 처리한다. 한 번짜리 전이, `on_timeout()` 1회, 호출자는 `RecognitionTimeout`을 받는다. 다른 예외는 지금처럼 그대로 다시 던진다.
2. **`release`**: 런타임은 `release`를 프로세스당 최대 한 번 부른다(잠금으로 보호한 한 번짜리 표시).
   - 트립 때: `_disable_after_timeout`이 상태를 `timed_out`으로 바꾸고 경고를 남긴 뒤, 런타임 잠금 밖에서 부른다.
   - `close()` 때: 부른 뒤 `prepare()`는 `(None, OFF 정책)`을 돌려준다. 보고서 상태는 바꾸지 않는다.
   - `release`가 `Exception`을 던지면 `logger.warning("Song recognition release failed: %s", type(e).__name__)` 후 삼킨다.
   - `release`가 None이면 `close()`는 `prepare()` 결과만 OFF로 바꾼다. 트립 동작은 095와 같다.
- 095 2절의 경계는 남는다. `on_timeout`은 `TimedRanker`의 트립 잠금 안에서 불리므로, `release`(= 격리 순위기 `close()`, 최대 3g)가 끝날 때까지 다른 호출자의 트립 확인이 기다린다. 이 대기도 3g로 제한된다.
- `RuntimeReport`에는 필드를 더하지 않는다. 격리 쪽 실패는 095 규칙대로 `failure`에 클래스 이름(`RecognitionTimeout`·`IsolatedRankerError`)으로만 남는다. `memory_bytes`는 부모 프로세스를 잰 값이라 자식 메모리를 포함하지 않는다.

### 경로별 결과

| 상황 | 격리 순위기 | 095 런타임 상태 | 093 집계 |
|---|---|---|---|
| OFF·사용권·번들 없음·번들 무효 | 시작 안 함 | 095 그대로 | OFF |
| 자식 로드 실패·로드 상한 초과·시작 실패 | 자식 종료, 닫힘 | `load_failed`, `failure`=`IsolatedRankerError` 또는 `RecognitionTimeout` | OFF |
| 창 하나 순위 예외(자식 안) | 자식 유지 | `ready` | 그 후보 FAILED |
| 추론 상한 초과 | 자식 종료, 닫힘 | `timed_out`(트립, `release`) | 그 후보 FAILED, 이후 OFF |
| 호출자 대기 상한 먼저 초과 | `release`로 `close()`, 자식 종료 | `timed_out` | 그 후보 FAILED, 이후 OFF |
| 자식 사망·규약 위반 | 자식 종료, 닫힘 | `ready` 유지 | 그 후보와 이후 후보 FAILED(즉시) |

마지막 줄의 상태는 `ready`로 남는다. 상태 값을 늘리지 않기 위한 선택이며, A 기록에서는 093 `skipped.failed`로 드러난다.

## 3. 테스트 고정 사항 (T1~T3)

- unit(T1·T2): 실제 서브프로세스를 만들지 않는다. `start_child`에 가짜를 주입해 `child_main`을 같은 프로세스의 스레드에서 실제 `Pipe()`로 돌린다. 가짜 프로세스는 `terminate`·`kill` 때 막힌 가짜 순위기를 풀어 주는 `Event`와 스크립트된 `is_alive`로 단계별 종료를 흉내 낸다. `spawn_child`는 `multiprocessing.get_context`를 가짜 컨텍스트로 바꿔 인자(`"spawn"`, target, args, name, daemon, `start()` 1회)만 확인한다. `child_main`은 `parent`·`exit_process`를 주입한다.
- e2e(T3): 실제 spawn 자식. 로더는 테스트 모듈 최상위 함수(자식이 이름으로 import)이고 작은 가짜 순위기를 돌려준다. 번들은 `tmp_path`의 빈 디렉터리다. 상한은 추론 0.5초·유예 0.5초·로드 30초(막힌 로드 테스트만 5초)다. 각 테스트 뒤 `close()`하고 `multiprocessing.active_children() == []`를 확인한다.
- 커버리지: isolation.py의 모든 줄·분기는 unit에서 지난다. 자식 안에서만 도는 코드에 기대지 않는다. `# pragma: no cover`는 Protocol 스텁에만 쓴다.

## 4. 다음 연결 계약 — 이 스펙에서 구현하지 않음

| 대상 | 소유 | 요청 |
|---|---|---|
| 구성 | 총괄 | `isolated = IsolatedSongRanker(load_suggest_ranker, limits)`, `RecognitionRuntime(config, verify=verify_bundle, load=isolated.start, release=isolated.close)`. 격리를 쓸지는 설정으로 고르며 기본은 쓰지 않는다(그리고 추천 자체가 기본 OFF). |
| 앱 종료 | 총괄 | 앱 종료 시 `runtime.close()`를 부른다. 최대 3g가 걸린다. |
| 로더 import | 총괄, E | `load_suggest_ranker`(scripts/local_recognition.py)는 `from recognition_bundle import ...`를 쓴다. spawn 자식은 부모의 `sys.path`를 물려받으므로 부모에서 `scripts/`가 경로에 있어야 한다. 서버 시작 모듈은 import해도 부작용이 없어야 한다(spawn이 `__mp_main__`으로 다시 import한다). |
| 상한 관계 | 총괄 | 권장: `inference_timeout_seconds + shutdown_grace_seconds < window_timeout_seconds`(기본 20+5<30). 그러면 보통 자식 마감이 먼저 와서 자식이 끝난 뒤 트립한다. 이 관계가 어긋나도 호출자 트립의 `release`가 자식을 끝내므로 정확성은 유지된다. |
| 실측 | E(관문 2번, 승인 뒤) | Dev에서 spawn·로드 초, 첫 창·이후 창 초, 자식 최대 메모리, PANNs 워커 2개와 겹칠 때 최대치, terminate/kill 회수 시간을 잰다. 그 값으로 `IsolationLimits` 기본값을 고치는 별도 스펙을 연다. 자식 메모리 측정에 pid가 필요하면 그때 진단 속성을 더한다. |
| 기록·연결 | A | 095 contract 4절 그대로. 100은 `pipeline.py`와 기록 포트를 건드리지 않는다. |
