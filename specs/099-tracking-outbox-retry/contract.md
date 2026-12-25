# 099 계약

1~7절은 **확정**이며 T1~T8의 기준이다. 8·9절은 후속 연동(spec.md Z1~Z6)을 위한 기록으로 이 스펙의 완료 조건이 아니다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox.py` | outbox 엔진·스키마, 사건 넣기·검증, 리스·펜싱 쓰기, 실패·백오프·멈춤 | T1~T4 |
| `src/setlister/tracking/sender.py` | 리스를 잡은 행 하나의 Run 식별·사건 전송·실패 기록, `drain` | T5, T6, T8 |
| `src/setlister/tracking/recorder.py` | 앱이 부를 유일한 입구(예외 없음·네트워크 없음), `open_recorder` | T7 |

- 세 모듈은 `setlister.api`·`setlister.ingest`·`setlister.db`·numpy·torch·mlflow를 import하지 않는다(`tests/test_architecture.py`는 이미 `tracking`을 덮는다).
- 쓰는 의존성: SQLAlchemy Core(`sqlalchemy`), pydantic, 표준 라이브러리, 같은 패키지의 `keys`·`batch`·`rest`·`config`. **새 의존성·락파일 변경 없음.**
- `recorder.py`는 `httpx`·`setlister.tracking.rest`·`setlister.tracking.sender`를 import하지 않는다(T7 테스트가 `ast`로 확인).
- `outbox.py`는 `rest`에서 `FailureKind`·`MlflowRun`만 import한다. HTTP를 부르지 않는다.
- 094 파일(`keys.py`·`rest.py`·`batch.py`)과 089-T1 파일(`config.py`)은 **수정하지 않는다**. 필요한 것은 공개 이름으로 import한다.
  `batch._validate_key_value` 같은 밑줄 이름은 import하지 않는다.
- 시간은 모두 **UTC epoch 밀리초 정수**(`*_ms`)로 저장·비교한다. 시계는 호출자가 넘긴다(`now_ms` 인자, 전송자는 `clock_ms` 함수). 구현이 하나뿐인 Clock Protocol은 만들지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 로그는 `logging.getLogger("setlister.tracking")`.

## 2. outbox 파일·엔진·스키마 — `outbox.py` (T1)

```python
OUTBOX_SCHEMA_VERSION = 1
OUTBOX_BUSY_TIMEOUT_SECONDS = 2.0
OUTBOX_METADATA = MetaData()  # 앱 db.Base와 별개


class OutboxError(Exception): ...


class OutboxPayloadError(OutboxError): ...  # 3절


class LeaseLostError(OutboxError): ...  # 4절


def make_outbox_engine(
    path: Path, *, busy_timeout_seconds: float = OUTBOX_BUSY_TIMEOUT_SECONDS
) -> Engine: ...
def ensure_outbox_schema(engine: Engine) -> None: ...
```

**`make_outbox_engine`** — 규칙을 순서대로 검사하고 처음 어긴 규칙의 문구로 `OutboxError`(경로 원문을 넣지 않는다).

| 조건 | 문구 |
|---|---|
| `path`가 절대 경로가 아니거나 이름이 `:memory:` | `tracking outbox path must be an absolute file path` |
| `path.parent.is_dir()`가 아님(디렉터리를 만들지 않는다) | `tracking outbox directory does not exist` |
| `busy_timeout_seconds`가 유한하지 않거나 `0 < t <= 30` 밖 | `tracking outbox busy timeout must be within (0, 30] seconds` |

- `create_engine(URL.create("sqlite", database=str(path)), connect_args={"timeout": busy_timeout_seconds, "check_same_thread": False})`.
- SQLAlchemy 공식 pysqlite 직렬화 레시피를 쓴다:
  - `@event.listens_for(engine, "connect")`: `dbapi_connection.isolation_level = None` 뒤 커서로
    `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=FULL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=<ms 정수>`.
  - `@event.listens_for(engine, "begin")`: `conn.exec_driver_sql("BEGIN IMMEDIATE")`.
  - 그래서 outbox의 **모든 트랜잭션은 시작부터 쓰기 잠금**을 잡는다. 읽고 나서 쓰기로 올리다 `SQLITE_BUSY`가 나는 경우가 없고, 기다림은 busy timeout 안이다.
- 엔진을 만드는 것만으로 파일을 만들지 않는다(첫 연결에서 생긴다).

**`ensure_outbox_schema`** — 한 트랜잭션에서: `PRAGMA user_version`을 읽어 0·1이 아니면 `OutboxError("unsupported tracking outbox schema version")`.
`OUTBOX_METADATA.create_all(conn)`(있으면 건너뜀), `PRAGMA user_version=1`. 몇 번 불러도 같다.

**테이블** (SQLAlchemy Core `Table`, `OUTBOX_METADATA`)

`tracking_outbox_runs` — 분석 하나당 한 행

| 열 | 타입 | 규칙 |
|---|---|---|
| `analysis_key` | `String(32)` PK | 094 익명 키 |
| `run_kind` | `String(16)` not null | `RunKind` 값 |
| `run_name` | `String(64)` not null | `analysis-<key 앞 8자>` |
| `start_time_ms` | `BigInteger` not null | Run 생성 `start_time` |
| `opening_tags` | `Text` not null | 생성 태그 JSON(`sort_keys=True`, `separators=(",", ":")`) |
| `state` | `String(16)` not null | `RowState`: `pending` \| `finalized` \| `stopped` |
| `stop_reason` | `String(32)` null | `StopReason` 값 |
| `identity` | `String(24)` not null | `RunIdentity`: `unresolved` \| `create_unconfirmed` \| `resolved` |
| `create_attempts` | `Integer` not null 0 | 보낸(또는 보내려던) `runs/create` 수 |
| `create_since_ms` | `BigInteger` null | 마지막 생성 의도 시각 |
| `run_id` | `String(64)` null | 한 번 정해지면 바뀌지 않는다 |
| `artifact_uri` | `Text` null | `MlflowRun.artifact_uri` |
| `duplicate_count` | `Integer` not null 0 | 같은 키 다른 Run 수(하한) |
| `attempts` | `Integer` not null 0 | **연속** 실패 수 |
| `next_attempt_ms` | `BigInteger` null | 다음 시도 시각. `NULL` = 할 일 없음 |
| `lease_owner` | `String(32)` null | 소유자 토큰 |
| `lease_until_ms` | `BigInteger` null | 리스 만료 |
| `last_error` | `String(200)` null | 5절 정리 규칙 |
| `created_ms`, `updated_ms` | `BigInteger` not null | |

`tracking_outbox_events` — 분석별 사건

| 열 | 타입 | 규칙 |
|---|---|---|
| `analysis_key` | `String(32)` FK → runs, PK 1 | |
| `seq` | `Integer` PK 2 | 분석별 1부터 1씩 증가 |
| `event_id` | `String(32)` not null, `UniqueConstraint(analysis_key, event_id)` | `progress:<n>` \| `terminal` |
| `kind` | `String(16)` not null | `EventKind`: `progress` \| `terminal` |
| `body` | `Text` not null | 진행 `{"chunks_done":n}`, 종료 `TerminalEvent` 정규 JSON |
| `state` | `String(16)` not null | `EventState`: `pending` \| `sent` \| `superseded` |
| `created_ms` | `BigInteger` not null | |
| `sent_ms` | `BigInteger` null | |

**분석 id·생성 시각 원문·salt·URL을 담는 열은 없다.**

## 3. 사건 넣기와 검증 — `outbox.py` (T2)

```python
class RunKind(StrEnum): LIVE = "live"; BACKFILL = "backfill"
class Outcome(StrEnum): DONE = "done"; PARTIAL = "partial"; FAILED = "failed"
class RowState(StrEnum): PENDING = "pending"; FINALIZED = "finalized"; STOPPED = "stopped"
class RunIdentity(StrEnum): UNRESOLVED = "unresolved"; CREATE_UNCONFIRMED = "create_unconfirmed"; RESOLVED = "resolved"
class EventKind(StrEnum): PROGRESS = "progress"; TERMINAL = "terminal"
class EventState(StrEnum): PENDING = "pending"; SENT = "sent"; SUPERSEDED = "superseded"


class EnqueueResult(StrEnum):
    ADDED = "added"
    DUPLICATE = "duplicate"          # 같은 내용이 이미 있음(아무것도 바꾸지 않음)
    STALE = "stale"                  # 진행 값이 이미 있는 값 이하
    AFTER_TERMINAL = "after_terminal"  # 종료 사건 뒤 또는 finalized 행에 진행
    CONFLICT = "conflict"            # 다른 내용의 두 번째 종료(첫 종료 유지)
    NOT_REGISTERED = "not_registered"  # 등록 안 된 키에 진행


class RecordMetric(BaseModel):  # frozen, extra forbid
    key: str
    value: float
    step: int = 0


class RunOpening(BaseModel):  # frozen, extra forbid
    analysis_key: str
    run_kind: RunKind
    run_name: str
    start_time_ms: int
    tags: dict[str, str]


class RunRecord(BaseModel):  # frozen, extra forbid — split_batch 전의 원래 기록
    params: dict[str, str]
    tags: dict[str, str]
    metrics: list[RecordMetric]


class TerminalEvent(BaseModel):  # frozen, extra forbid
    outcome: Outcome
    end_time_ms: int
    record: RunRecord


class OutboxEvent(BaseModel):  # frozen — 읽기 모델
    seq: int
    event_id: str
    kind: EventKind
    state: EventState
    created_ms: int
    sent_ms: int | None
    chunks_done: int | None        # progress만
    terminal: TerminalEvent | None # terminal만


class OutboxRow(BaseModel):  # frozen — 읽기 모델, 2절 runs 열 전부(opening은 RunOpening으로)


class TrackingOutbox:
    def __init__(self, engine: Engine) -> None: ...
    def register(self, opening: RunOpening, *, now_ms: int) -> EnqueueResult: ...
    def add_progress(self, analysis_key: str, chunks_done: int, *, now_ms: int) -> EnqueueResult: ...
    def add_terminal(self, opening: RunOpening, terminal: TerminalEvent, *, now_ms: int) -> EnqueueResult: ...
    def snapshot(self, analysis_key: str) -> OutboxRow | None: ...
    def events(self, analysis_key: str) -> list[OutboxEvent]: ...  # seq 오름차순, 모든 상태
```

각 메서드는 **트랜잭션 하나**(`engine.begin()`)다. 검증은 쓰기 전에 하며, 실패하면 아무것도 쓰지 않는다.

**`register`** — 키가 없으면 행 추가(`state=pending`, `identity=unresolved`, `next_attempt_ms=now_ms`, 나머지 기본값) → `ADDED`.
키가 있으면 내용이 달라도 아무것도 바꾸지 않고 `DUPLICATE`(첫 등록이 이긴다).

**`add_progress`** — 순서대로:
1. 키가 없으면 `NOT_REGISTERED`.
2. 행이 `finalized`이거나 `terminal` 사건이 있으면 `AFTER_TERMINAL`.
3. `progress:<n>` 사건이 있으면 `DUPLICATE`.
4. 기존 진행 사건의 최대 n 이상이 아니면(`n <= max`) `STALE`.
5. 그 키의 `pending` 진행 사건을 모두 `superseded`로 바꾸고, `seq = max(seq)+1`로 새 사건(`pending`)을 넣는다 → `ADDED`.
6. 행이 `pending`이면 `next_attempt_ms = COALESCE(next_attempt_ms, now_ms)`(백오프 중이면 앞당기지 않는다). `stopped`면 예약하지 않는다.

**`add_terminal`** — 키가 없으면 `opening`으로 먼저 등록한다(같은 트랜잭션). 이미 `terminal` 사건이 있으면 본문 정규 JSON이 같으면 `DUPLICATE`, 다르면 `CONFLICT`.
없으면 `pending` 진행 사건을 `superseded`로 바꾸고 종료 사건을 `seq = max+1`로 넣는다 → `ADDED`. 예약 규칙은 `add_progress` 6과 같다.
정규 JSON: `json.dumps(model.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))`.

**검증** — 하나라도 어기면 `OutboxPayloadError`. 문구는 고정이며 키·값 원문을 넣지 않는다. `register`는 `opening`, `add_progress`는 키와 n, `add_terminal`은 `opening`과 `terminal` 전체를 검사한다.

| 조건 | 문구 |
|---|---|
| 분석 키가 `^[0-9a-f]{32}$` 아님 | `analysis key must be 32 lowercase hex characters` |
| `run_name != f"analysis-{key[:8]}"` | `run name must match the analysis key` |
| `start_time_ms`·`end_time_ms`·`now_ms`가 0 미만 | `times must be non-negative` |
| `chunks_done`가 `bool`이거나 0 미만 | `progress chunks_done must be a non-negative integer` |
| 태그·파라미터·지표 키가 `^[a-z0-9][a-z0-9_.\-/]{0,249}$` 아님 | `<kind> key has an invalid format` |
| 키를 `[._\-/]`로 나눈 토큰 중 하나가 금지 토큰이거나 키에 `user_id`·`source_id`가 들어 있음 | `<kind> key is not allowed for privacy` |
| 태그(생성·종료)에 예약 키 `tracksync.analysis_key`·`tracksync.outcome`·`tracksync.finalized` | `tags must not set reserved tracksync keys` |
| 태그·파라미터 값에 `://`가 있거나 `[^\s@]+@[^\s@]+\.[^\s@]+`에 맞는 부분이 있음 | `<kind> value looks like a URL or email` |
| 지표 값이 유한하지 않음 | `metric value must be finite` |
| 지표 `step`이 `bool`이거나 0 미만 | `metric step must be a non-negative integer` |

`<kind>`는 `tag`·`param`·`metric`. **금지 토큰** `FORBIDDEN_KEY_TOKENS = frozenset({"url", "uri", "email", "title", "channel", "note", "notes", "memo",
"token", "secret", "salt", "password", "cookie", "thumbnail", "artist"})`. 089 계약 3·9절의 키(`tracks.auto_titled`, `tracksync.terminal_at_source` 등)는 통과한다.
값 길이(250자)·묶음 한도는 여기서 검사하지 않는다 — 전송 직전 `split_batch`가 하고 위반은 `payload_invalid`로 멈춘다(6절). 이 검증은 Y5 허용 목록을 대신하지 않는 **방어선**이다.

## 4. 리스와 펜싱 — `outbox.py` (T3)

```python
LEASE_SECONDS = 120


class Claim(BaseModel):  # frozen, extra forbid
    analysis_key: str
    owner: str
    lease_until_ms: int
    opening: RunOpening
    identity: RunIdentity
    run_id: str | None
    artifact_uri: str | None
    create_attempts: int
    create_since_ms: int | None
    attempts: int


def new_owner_token() -> str: ...  # secrets.token_hex(16)


class TrackingOutbox:
    def claim_next(self, owner: str, *, now_ms: int) -> Claim | None: ...
    def renew(self, claim: Claim, *, now_ms: int) -> Claim: ...
    def pending_events(self, claim: Claim) -> list[OutboxEvent]: ...  # state=pending, seq 오름차순
    def set_run_id(self, claim: Claim, run: MlflowRun, *, duplicate_count: int, now_ms: int) -> Claim: ...
    def mark_create_intent(self, claim: Claim, *, now_ms: int) -> Claim: ...
    def clear_create_intent(self, claim: Claim, *, now_ms: int) -> Claim: ...
    def mark_event_sent(self, claim: Claim, seq: int, *, now_ms: int) -> None: ...
    def finalize(self, claim: Claim, seq: int, *, now_ms: int) -> None: ...
    def release(self, claim: Claim, *, now_ms: int) -> None: ...
```

- `owner`가 `^[0-9a-f]{32}$`가 아니면 `OutboxError("lease owner must be 32 lowercase hex characters")`.
- **`claim_next`**: 한 트랜잭션에서 `state='pending' AND next_attempt_ms IS NOT NULL AND next_attempt_ms <= now AND (lease_until_ms IS NULL OR lease_until_ms < now)`인
  행 중 `(next_attempt_ms, created_ms, analysis_key)` 오름차순 첫 행을 골라 `lease_owner=owner, lease_until_ms=now+120000`으로 바꾸고 `Claim`을 돌려준다. 없으면 `None`.
  `BEGIN IMMEDIATE`라 두 프로세스·스레드가 같은 행을 함께 얻지 못한다.
- **펜스** = `analysis_key=:k AND lease_owner=:owner AND lease_until_ms >= :now AND state='pending'`. 아래 쓰기는 모두 이 조건을 붙인 `UPDATE`이며,
  영향 행이 0이면 `LeaseLostError("tracking outbox lease was lost")`를 내고 아무것도 바꾸지 않는다. 경계: `lease_until_ms == now`이면 보유자는 유효하고 다른 소유자는 못 얻는다.
- `renew`: `lease_until_ms = now+120000`. 돌려준 `Claim`의 `lease_until_ms`가 새 값이다.
- `set_run_id`: `identity=resolved`, `run_id`, `artifact_uri`, `duplicate_count`. 조건에 `(run_id IS NULL OR run_id = :run_id)`를 더한다.
  펜스는 통과하지만 다른 `run_id`가 이미 있으면 `OutboxError("run id is already fixed")`(Run ID는 바뀌지 않는다).
- `mark_create_intent`: `identity=create_unconfirmed`, `create_attempts += 1`, `create_since_ms = now`. **생성 요청 전에 커밋한다.**
- `clear_create_intent`: `identity=unresolved`(생성 요청이 서버에 닿지 않은 `TRANSIENT`일 때만 부른다). `create_attempts`는 줄이지 않는다.
- `mark_event_sent`: 그 사건(`pending`)을 `sent`, `sent_ms=now`. 펜스 + 사건이 `pending`이어야 한다(아니면 `LeaseLostError`와 같은 규칙으로 아무것도 안 바꾸고 `OutboxError("event is not pending")`).
- `finalize`: 같은 트랜잭션에서 종료 사건 `sent` + 행 `state=finalized, attempts=0, next_attempt_ms=NULL, lease_owner=NULL, lease_until_ms=NULL, last_error=NULL`.
- `release`(성공 패스 끝): `attempts=0`, `last_error=NULL`, 리스 해제. `pending` 사건이 남아 있으면 `next_attempt_ms=now`, 없으면 `NULL`.
- 반환하는 `Claim`은 DB에서 다시 읽은 값이다. 호출자는 이전 `Claim`을 버리고 새 값을 쓴다.

## 5. 실패·백오프·멈춤 — `outbox.py` (T4)

```python
BACKOFF_BASE_SECONDS = 30
BACKOFF_CAP_SECONDS = 3600
MAX_ATTEMPTS = 48


class StopReason(StrEnum):
    PERMANENT = "permanent"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"
    PAYLOAD_INVALID = "payload_invalid"
    CREATE_UNCONFIRMED_LIMIT = "create_unconfirmed_limit"


def backoff_seconds(attempts: int) -> int: ...


class TrackingOutbox:
    def record_failure(self, claim: Claim, kind: FailureKind, error: str, *, now_ms: int) -> RowState: ...
    def stop(self, claim: Claim, reason: StopReason, error: str, *, now_ms: int) -> None: ...
    def requeue(self, analysis_key: str, *, now_ms: int) -> bool: ...
```

- `backoff_seconds(n) = min(30 * 2 ** (n - 1), 3600)`. `n`이 `bool`이거나 1 미만이면 `ValueError("attempts must be a positive integer")`. 예: 1→30, 2→60, 7→1920, 8→3600, 48→3600. 지터 없음(프로세스당 전송자 하나).
- `record_failure`(펜스): `attempts' = attempts + 1`(DB 값 기준). `kind == PERMANENT`면 `stop(PERMANENT)`과 같게. `attempts' >= 48`이면 `stopped/attempts_exhausted`.
  그 밖에는 `state=pending`, `next_attempt_ms = now + backoff_seconds(attempts') * 1000`. 모든 경우 `last_error` 갱신, 리스 해제, 새 `RowState`를 돌려준다.
- `stop`(펜스): `state=stopped`, `stop_reason`, `next_attempt_ms=NULL`, `last_error`, 리스 해제. `attempts`는 바꾸지 않는다.
- `requeue`(운영자용, 펜스 없음): `state='stopped'`인 행만 `pending`, `stop_reason=NULL`, `attempts=0`, `create_attempts=0`, `last_error=NULL`, `next_attempt_ms=now`, 리스 해제 → `True`.
  다른 상태·없는 키 → `False`. `run_id`·`identity`·사건은 그대로 둔다.
- **`last_error` 정리**: 앞 200자로 자른다. 자르기 전 문자열에 `://`·`@`·제어 문자(`ord < 0x20` 또는 `0x7f`)가 있으면 대신 `error_redacted`. 빈 문자열이면 `error_redacted`.

## 6. 전송자 — `sender.py` (T5 식별, T6 전달, T8 drain)

```python
SETTLE_SECONDS = 600
MAX_CREATE_ATTEMPTS = 3
PROGRESS_METRIC = "progress.chunks_done"
OUTCOME_TAG = "tracksync.outcome"
FINALIZED_TAG = "tracksync.finalized"
UNCONFIRMED_ERROR = "run creation unconfirmed"

ArtifactUpload = Callable[[str, MlflowRun], None]  # (analysis_key, run) — 094 Y1 자리. None이면 건너뜀


class PassResult(StrEnum):
    IDLE = "idle"  # 할 일 없음
    DELIVERED = "delivered"  # 식별·진행 전송 완료, 종료 아님
    FINALIZED = "finalized"
    RETRY_SCHEDULED = "retry_scheduled"
    STOPPED = "stopped"
    LEASE_LOST = "lease_lost"
    STORE_ERROR = "store_error"  # outbox 쓰기 자체 실패(SQLAlchemyError). 리스는 만료로 풀린다


class OutboxSender:
    def __init__(
        self,
        outbox: TrackingOutbox,
        client: MlflowRestClient,
        *,
        experiment: str,
        clock_ms: Callable[[], int],
        owner: str | None = None,  # None이면 new_owner_token()
        upload_artifacts: ArtifactUpload | None = None,
    ) -> None: ...
    def run_once(self) -> PassResult: ...
    def drain(self, *, limit: int) -> list[PassResult]: ...  # T8
```

**공통**: outbox 쓰기·`renew` 직전마다 `clock_ms()`를 새로 읽는다. **HTTP 호출 하나 직전마다 `renew`** 한다(호출 하나는 `timeout_seconds <= 30` 안에 끝나므로 리스 120초가 충분하다).
실험 id는 전송자 인스턴스에 한 번만 얻어 둔다(`get_or_create_experiment(experiment)`, 실패하면 다음 패스에 다시).

**`run_once`** — `claim_next(owner)`가 `None`이면 `IDLE`. 아니면 식별 → 전달 → `release`(→ `DELIVERED`) 또는 `finalize`(→ `FINALIZED`).
예외 처리(`run_once`는 **예외를 던지지 않는다**):

| 잡은 예외 | 처리 | 결과 |
|---|---|---|
| `LeaseLostError` | 더 쓰지 않음 | `LEASE_LOST` |
| `TrackingTransportError` | `record_failure(err.kind, str(err))` | `RETRY_SCHEDULED` 또는 `STOPPED` |
| `BatchLimitError` | `stop(PAYLOAD_INVALID, "BatchLimitError")` | `STOPPED` |
| `SQLAlchemyError`, `OutboxError`(위 둘 제외) | 경고 로그(클래스 이름만) | `STORE_ERROR` |
| 그 밖의 `Exception` | `record_failure(TRANSIENT, f"unexpected {type(exc).__name__}")`, 경고 로그 | `RETRY_SCHEDULED` 또는 `STOPPED` |

실패 기록 자체가 `LeaseLostError`면 `LEASE_LOST`, `SQLAlchemyError`면 `STORE_ERROR`. `claim_next`가 `SQLAlchemyError`면 `STORE_ERROR`(잡은 행 없음).

**식별 (T5)** — `claim.run_id`가 있으면 건너뛴다. `key = claim.analysis_key`.

| `identity` | 순서 |
|---|---|
| `unresolved` | `runs = find_runs(exp, key)`. 1개 이상이면 `set_run_id(runs[0], duplicate_count=len−1)`. 0개면 **생성 절차** |
| `create_unconfirmed` | `runs = find_runs(exp, key)`. 1개 이상이면 `set_run_id(runs[0], len−1)`. 0개이고 `now − create_since_ms < SETTLE_SECONDS*1000`이면 `record_failure(UNKNOWN_OUTCOME, UNCONFIRMED_ERROR)`(생성하지 않음). 0개이고 정착 시간이 지났으면 `create_attempts >= 3`일 때 `stop(CREATE_UNCONFIRMED_LIMIT, UNCONFIRMED_ERROR)`, 아니면 **생성 절차** |

**생성 절차**: `mark_create_intent`(커밋) → `renew` → `create_run(exp, key, run_name=opening.run_name, start_time_ms=opening.start_time_ms, tags=opening.tags)` →
성공이면 `set_run_id(run, duplicate_count=0)`. 오류면: `TRANSIENT` → `clear_create_intent` 뒤 `record_failure(TRANSIENT, …)`; `UNKNOWN_OUTCOME` → 의도를 남긴 채 `record_failure`;
`PERMANENT` → `record_failure`(즉 `stopped/permanent`). 094 `resolve_run`은 쓰지 않는다(spec.md 결정 기록). `find_runs` 결과는 094가 `(start_time, run_id)`로 정렬해 준다.

**전달 (T6)** — `pending_events(claim)`을 순번대로:

- **진행 n**: `metrics=[Metric(key=PROGRESS_METRIC, value=float(n), timestamp=event.created_ms, step=n)]` →
  `for batch in split_batch({}, {}, metrics, run_id=run_id)`: `renew`, `log_batch(run_id, batch)` → `mark_event_sent(seq)`.
- **종료**: `tags = {**record.tags, OUTCOME_TAG: outcome.value}`, `metrics = [Metric(key=m.key, value=m.value, timestamp=end_time_ms, step=m.step) for m in record.metrics]` →
  `for batch in split_batch(record.params, tags, metrics, run_id=run_id)`: `renew`, `log_batch` →
  `upload_artifacts`가 있으면 `renew`, `upload_artifacts(key, MlflowRun(run_id=run_id, start_time=opening.start_time_ms, artifact_uri=artifact_uri))` →
  `renew`, `update_run(run_id, FINISHED if outcome in (DONE, PARTIAL) else FAILED, end_time_ms)` → `renew`, `set_tag(run_id, FINALIZED_TAG, "true")` → `finalize(seq)`.
- **`split_batch`는 `log_batch` 바로 앞에서만 부른다.** outbox에는 `RunRecord`(나누기 전)만 있고 `BatchRequest`는 저장하지 않는다. 나누기 결과를 캐시하지 않는다.
- **보낼 사건의 모양**: 3절 넣기 규칙(새 진행·종료가 `pending` 진행을 모두 `superseded`로 바꿈, 종료 뒤 진행 거절) 때문에 `pending_events`는 언제나
  `[]`, `[진행 1건]`, `[종료 1건]` 중 하나다. 진행과 종료를 한 패스에 함께 보내는 경우는 없다. 여러 진행을 모두 보내려면 각 진행을 넣은 뒤 다음 사건을 넣기 전에 패스를 돌려야 한다
  (`release`가 `next_attempt_ms=NULL`로 둔 행도 다음 넣기가 `COALESCE(…, now)`로 같은 시각에 다시 잡을 수 있게 만든다).
- 종료 사건 중간에 실패하면 그 사건은 `pending`으로 남고, 다음 패스는 **종료 사건 처음부터** 다시 보낸다(파라미터 같은 값 멱등, 지표는 같은 (키·값·timestamp·step)이 이력에 한 번 더 쌓일 수 있음 — 094 6절).
  이미 `sent`인 진행 사건은 다시 보내지 않는다. `superseded` 사건은 보내지 않는다.
- **재전송 횟수**(실패는 그 단계 첫 시도 한 번, 응답 전 예외라 서버에 반영되지 않음. 묶음 2개·훅 있음 기준. "성공"은 서버에 반영된 요청 수):

  | 실패 지점 | 종료 `log-batch` 묶음 1 / 묶음 2 성공 | 훅 호출(성공) | `update` 요청(성공) | `set-tag finalized` 요청(성공) |
  |---|---|---|---|---|
  | 묶음 2 | 2 / 1 (묶음 2 요청 2) | 1 (1) | 1 (1) | 1 (1) |
  | artifact 훅 | 2 / 2 | 2 (1) | 1 (1) | 1 (1) |
  | `update_run` | 2 / 2 | 2 (2) | 2 (1) | 1 (1) |
  | `set_tag` | 2 / 2 | 2 (2) | 2 (2) | 2 (1) |

  같은 값의 반복 성공은 멱등이라 **논리 최종 상태**(Run 상태·`end_time`·파라미터·태그, 지표의 서로 다른 (키·값·timestamp·step) 집합)는 실패 없는 전송과 같다.
  지표 **이력**에는 종료 지표가 묶음 2 성공 수만큼(1 또는 2번) 쌓인다.
- 종료가 없으면 마지막에 `release` → `DELIVERED`(행만 등록돼 있으면 Run 생성까지가 한 패스다).

**`drain` (T8)** — `limit`이 `bool`이거나 1 미만이면 `ValueError("limit must be a positive integer")`. `run_once`를 최대 `limit`번 부르고 `IDLE`이 나오면 멈춘다. 결과 목록을 돌려준다.
주기 호출(스레드·간격)은 Z1이다.

## 7. 기록기 — `recorder.py` (T7)

```python
class OutboxRecorder:
    def __init__(self, outbox: TrackingOutbox, *, salt: bytes) -> None: ...
    def analysis_started(
        self,
        source_id: int,
        created_at: datetime,
        *,
        started_at: datetime,
        tags: Mapping[str, str],
        run_kind: RunKind = RunKind.LIVE,
    ) -> bool: ...
    def analysis_progress(
        self, source_id: int, created_at: datetime, *, chunks_done: int, at: datetime
    ) -> bool: ...
    def analysis_finished(
        self,
        source_id: int,
        created_at: datetime,
        *,
        started_at: datetime,
        tags: Mapping[str, str],
        outcome: Outcome,
        ended_at: datetime,
        record: RunRecord,
        run_kind: RunKind = RunKind.LIVE,
    ) -> bool: ...


def open_recorder(config: TrackingConfig | None, path: Path) -> OutboxRecorder | None: ...
```

- 키 `analysis_key(salt, source_id, created_at)`(094 `keys.py`), `run_name = f"analysis-{key[:8]}"`. 시각 → ms: tz 없는 값은 UTC로 간주(`replace(tzinfo=UTC)`), 있으면 `astimezone(UTC)` 뒤
  `(dt - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)`(정수 나눗셈, 부동소수 `timestamp()`를 쓰지 않는다).
  `now_ms`는 started(`started_at`)·progress(`at`)·finished(`ended_at`)의 ms다.
- `analysis_started` → `register(RunOpening(key, run_kind, run_name, started_ms, dict(tags)))`. `analysis_progress` → `add_progress(key, chunks_done)`.
  `analysis_finished` → `add_terminal(opening, TerminalEvent(outcome, ended_ms, record))`(등록이 빠졌어도 종료로 등록된다 — 시작 시 재조정에 쓰인다).
- 반환: 결과가 `ADDED`·`DUPLICATE`이면 `True`, 그 밖의 결과는 `False`.
- **예외를 던지지 않는다**: 모든 `Exception`(`AnalysisKeyError`, `OutboxPayloadError`, `SQLAlchemyError`, 잠금 시간 초과 등)을 잡아 `False`를 돌려주고
  경고 로그 `"tracking recorder <메서드 이름> skipped: <예외 클래스 이름>"` 한 줄만 남긴다. 예외 메시지·키·id·시각을 로그에 넣지 않는다. (분석 경로를 지키기 위한 의도된 넓은 catch.)
- 네트워크를 부르지 않는다(1절 import 금지). 잠금 대기는 엔진의 busy timeout(기본 2초) 이하다.
- **`open_recorder`**: `config is None`이면 `None`이고 아무 파일도 만들지 않는다(추적 꺼짐 = 기록기 없음). 아니면 `make_outbox_engine(path)` → `ensure_outbox_schema` →
  `OutboxRecorder(TrackingOutbox(engine), salt=config.salt)`. `OutboxError`·`SQLAlchemyError`·`OSError`면 경고 로그(클래스 이름만) 뒤 `None` — 앱 시작을 막지 않는다.

**보장과 남는 위험**

| 상황 | 099가 하는 일 | 남는 위험 / 넘기는 곳 |
|---|---|---|
| MLflow 장애·재시작 | outbox에 남기고 백오프 재시도, 새 프로세스가 이어받음 | 48번 연속 실패 뒤 멈춤 → `requeue`(Z6) |
| 생성 응답 미수신·생성 직후 종료 | 의도 지속 → 검색만, 정착 600초 뒤에만 재생성(최대 3번) | 정착 시간 뒤에도 검색에 안 보이던 Run이 나중에 보이면 중복 Run → 다음 검색부터 `duplicate_count`로 알 수 있으나 이미 정한 `run_id`는 바꾸지 않는다 |
| 두 전송자 동시 | `BEGIN IMMEDIATE` 리스 + 펜싱 | 한 HTTP 호출이 리스(120초)보다 오래 걸리면 이론상 겹침 — 타임아웃 ≤30초라 닿지 않음 |
| 종료 재전송 | 종료 사건 전체 재전송(멱등) | 지표 이력 중복 가능(094 6절) |
| 분석 종료 커밋과 outbox 기록 사이 프로세스 종료 | — (별도 파일이라 원자적이지 않음) | Z2 시작 시 재조정이 `analysis_finished`를 다시 불러 메운다(멱등) |
| outbox 파일 손상·잠금 | 기록기는 `False`, 전송자는 `STORE_ERROR` | 그 사이 기록 유실 가능. 분석·오디오 삭제는 영향 없음 |

## 8. 후속 인터페이스 (이 스펙 밖, 이름만 예약)

| 후속 | 쓰는 099 인터페이스 | 메모 |
|---|---|---|
| Z1-Lifecycle | `open_recorder(config, path)`, `make_outbox_engine`, `TrackingOutbox`, `OutboxSender(..., clock_ms=…)`, `drain(limit=…)`, 094 `build_http_client`·`MlflowRestClient` | 데몬 스레드 1개가 10초마다 `drain(limit=20)`, 종료 시 `http.close()`·`engine.dispose()`. 경로 기본값 후보 `$SETLISTER_DATA_ROOT/../tracking/outbox.db`(오디오 디렉터리 밖) |
| Z2-Pipeline | `OutboxRecorder.analysis_started/progress/finished` | 9절 |
| Z3-AppDB | `OUTBOX_METADATA`, `TrackingOutbox(engine)` | 앱 DB 안으로 옮기면 같은 Core 테이블을 앱 엔진에 만들고, 종료 커밋과 같은 트랜잭션용 `Connection` 인자 변형을 추가한다 |
| Z4-Payload | `RunOpening.tags`, `RunRecord`, `RecordMetric` | 089 3절 키. 값 길이·한도는 `split_batch`가 전송 직전에 검사 |
| Z5-Artifact | `ArtifactUpload`(`(analysis_key, MlflowRun) -> None`) | 실패는 `TrackingTransportError`로 던져 같은 재시도 규칙을 탄다 |
| Z6-Ops | `TrackingOutbox.requeue`, `snapshot`, `events` | 멈춘 행 목록 조회 CLI는 후속 |

## 9. 파이프라인 연결 규칙 (Z2 기록, 이 스펙 밖)

총괄이 `pipeline.py`·`resume.py` 편집을 배정할 때의 기준이다. 099 구현에서는 이 파일들을 열지 않는다.

1. 기록기 호출은 **앱 커밋 뒤**에 한다. 종료는 `session.commit()` → `remove_source_dir(source_id)` → `recorder.analysis_finished(...)` 순서여서 오디오 삭제가 추적을 기다리지 않는다.
2. `recorder is None`(추적 꺼짐)이면 호출 자체를 건너뛴다. 기록기 반환값으로 분석 흐름을 바꾸지 않는다.
3. 시작은 첫 단계 커밋 뒤 `analysis_started`, 진행은 청크 결과 커밋 뒤 `analysis_progress(chunks_done=완료 청크 수)`.
4. 시작 시 재조정: `recover_on_startup` 뒤, 최근 종료 분석(기간은 Z2에서 결정)에 대해 `analysis_finished`를 다시 부른다. 이미 있으면 `DUPLICATE`라 비용은 SQLite 조회 1번이다.
5. `RunRecord`는 종료 시점 앱 DB에서 만든다(Z4). 사용자 수정 뒤 다시 부르면 `CONFLICT`로 무시된다 — 첫 종료 기록이 Run 값이다.
