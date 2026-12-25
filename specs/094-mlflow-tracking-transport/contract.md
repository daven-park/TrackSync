# 094 계약

1~6절은 **확정**이며 T1~T6의 기준이다. 7·8절은 후속 연동을 위한 기록으로 이 스펙의 완료 조건이 아니다.
모든 모듈은 `src/setlister/tracking/` 아래이며 `setlister.api`·`setlister.ingest`·`setlister.db`·numpy·torch·mlflow를 import하지 않는다.
HTTP는 기존 의존성 `httpx`만 쓴다. 새 의존성·락파일 변경 없음. `Any`·맨 컬렉션·`# type: ignore` 금지.

## 1. 익명 분석 키 — `src/setlister/tracking/keys.py` (T1)

```python
ANALYSIS_KEY_LENGTH = 32


class AnalysisKeyError(ValueError): ...


def analysis_key(salt: bytes, source_id: int, created_at: datetime) -> str: ...
```

- 메시지 바이트: `f"source:{source_id}:{instant}".encode("utf-8")`. `instant`는 created_at을 UTC로 맞춘 값의
  `isoformat(timespec="microseconds")`(`+00:00`로 끝남). tz 없는(naive) 값은 UTC로 간주한다(`replace(tzinfo=UTC)`), tz 있는 값은 `astimezone(UTC)`.
  - 예: naive `2026-12-22 00:00:00` → `2026-12-22T00:00:00.000000+00:00`. aware `2026-12-22 09:00:00+09:00`도 같은 문자열이다.
- 키: `hmac.new(salt, message, hashlib.sha256).hexdigest()[:32]`(소문자 hex 32자).
- 검증(하나라도 어기면 `AnalysisKeyError`, 문구 고정):

| 조건 | 문구 |
|---|---|
| `len(salt) < 32` | `analysis key salt must be at least 32 bytes` |
| `source_id`가 `bool`이거나 1 미만 | `analysis key source id must be a positive integer` |

타입(`bytes`·`int`·`datetime`)은 mypy strict가 정적으로 막으므로 런타임 타입 검사는 두지 않는다. `bool`은 `int`의 하위 타입이라 mypy를 통과하므로 따로 거절한다.

- 문구에 salt·id·시각 원문을 넣지 않는다. 예외를 다른 예외에서 바꿔 던지면 `from None`.
- 테스트 기준값: salt `b"x" * 32`, id `1`, naive `datetime(2026, 12, 22)`의 키는
  `hmac.new(b"x" * 32, b"source:1:2026-12-22T00:00:00.000000+00:00", hashlib.sha256).hexdigest()[:32]`와 같다. 테스트는 메시지 바이트를 **리터럴**로 적어 형식 오류를 잡는다.

## 2. 요청 기반 — `src/setlister/tracking/rest.py` (T2)

```python
class Operation(StrEnum):
    GET_EXPERIMENT = "get_experiment"
    CREATE_EXPERIMENT = "create_experiment"
    SEARCH_RUNS = "search_runs"
    CREATE_RUN = "create_run"
    LOG_BATCH = "log_batch"
    UPDATE_RUN = "update_run"
    SET_TAG = "set_tag"


class FailureKind(StrEnum):
    TRANSIENT = "transient"  # 처리되지 않았거나 다시 보내도 결과가 같다
    PERMANENT = "permanent"  # 같은 요청은 다시 보내도 실패한다
    UNKNOWN_OUTCOME = "unknown_outcome"  # 생성 요청이 서버에 반영됐는지 알 수 없다


class TrackingTransportError(Exception):
    def __init__(
        self,
        operation: Operation,
        kind: FailureKind,
        status: int | None = None,
        error_code: str | None = None,
    ) -> None: ...

    operation: Operation
    kind: FailureKind
    status: int | None
    error_code: str | None


CREATE_OPERATIONS = frozenset({Operation.CREATE_EXPERIMENT, Operation.CREATE_RUN})


class MlflowRestClient:
    def __init__(self, base_uri: str, http: httpx.Client) -> None: ...


def build_http_client(
    timeout_seconds: float, transport: httpx.BaseTransport | None = None
) -> httpx.Client: ...
```

- `build_http_client`: `httpx.Client(timeout=httpx.Timeout(timeout_seconds), follow_redirects=False, transport=transport)`.
  `base_uri`는 089 `TrackingConfig.uri`(끝 `/` 없음, 인증정보·경로 없음)를 그대로 받는다.
- 경로: `<base_uri>/api/2.0/mlflow/<endpoint>`. GET은 query 파라미터, POST는 JSON 본문(`Content-Type: application/json`).
- 오류 메시지(고정 형식): `f"MLflow {operation.value} failed: {kind.value}"` 뒤에 상태가 있으면 `f" (HTTP {status})"`,
  오류 코드가 있으면 `f" {error_code}"`. 예: `MLflow create_run failed: unknown_outcome (HTTP 503) TEMPORARILY_UNAVAILABLE`.
  URI·요청 본문·응답 본문·`message` 필드를 넣지 않는다. httpx 예외를 바꿀 때 `from None`.
- `error_code`: 응답 본문이 JSON 객체이고 `error_code`가 `^[A-Z_]{1,64}$`에 맞는 문자열일 때만 채운다. 아니면 `None`.
- 응답 모델은 pydantic `BaseModel(model_config=ConfigDict(frozen=True, extra="ignore"))`. 우리가 쓰는 필드만 선언한다.

## 3. 결과 분류 (T2)

멱등 작업 = `GET_EXPERIMENT`, `SEARCH_RUNS`, `LOG_BATCH`, `UPDATE_RUN`, `SET_TAG`. 생성 작업 = `CREATE_OPERATIONS`.

| 결과 | 멱등 작업 | 생성 작업 | 근거 |
|---|---|---|---|
| `httpx.ConnectError`, `httpx.ConnectTimeout`, `httpx.PoolTimeout` | TRANSIENT | TRANSIENT | 요청이 서버에 닿지 않았다 |
| 그 밖의 `httpx.TimeoutException`(ReadTimeout·WriteTimeout), `httpx.ReadError`, `httpx.WriteError`, `httpx.RemoteProtocolError` | TRANSIENT | **UNKNOWN_OUTCOME** | 보냈지만 응답을 못 받았다 |
| HTTP 408, 429 | TRANSIENT | TRANSIENT | 처리 전 거절(MLflow 클라이언트도 생성에서 이 둘만 재시도) |
| HTTP 500~599 | TRANSIENT | **UNKNOWN_OUTCOME** | 서버가 쓰기 뒤 503을 줄 수 있다(MLflow 소스 주석) |
| HTTP 300~399 | PERMANENT | PERMANENT | 리다이렉트를 따르지 않는다(설정 오류) |
| HTTP 400~499(408·429 제외) | PERMANENT | PERMANENT | 아래 예외 2개는 오류가 아니다 |
| HTTP 2xx인데 본문이 JSON이 아니거나 모델 검증 실패 | PERMANENT | **UNKNOWN_OUTCOME** | 생성은 반영됐을 수 있다 |
| 그 밖의 `httpx.HTTPError` | TRANSIENT | UNKNOWN_OUTCOME | 보수적 처리 |

**오류가 아닌 응답**(4절에서 처리): `GET_EXPERIMENT`의 404 + `RESOURCE_DOES_NOT_EXIST` → "없음",
`CREATE_EXPERIMENT`의 400 + `RESOURCE_ALREADY_EXISTS` → "이미 있음". 같은 상태라도 오류 코드가 다르면 표대로 PERMANENT다.

## 4. 실험과 Run 얻기 (T3, T4)

```python
SERVICE_EXPERIMENT_PREFIX = "TrackSync/service-"
ANALYSIS_KEY_TAG = "tracksync.analysis_key"


class MlflowRun(BaseModel):  # frozen, extra ignore
    run_id: str
    start_time: int  # ms
    artifact_uri: str


class ResolvedRun(BaseModel):  # frozen, extra forbid
    run: MlflowRun
    origin: Literal["found", "created", "found_after_unknown"]
    duplicate_count: int  # 같은 키의 다른 Run 수(검색 한도 10 기준 하한)


class MlflowRestClient:
    def get_or_create_experiment(self, name: str) -> str: ...  # experiment_id
    def find_runs(self, experiment_id: str, key: str) -> list[MlflowRun]: ...
    def create_run(
        self, experiment_id: str, key: str, *, run_name: str, start_time_ms: int, tags: Mapping[str, str]
    ) -> MlflowRun: ...
    def resolve_run(
        self, experiment_id: str, key: str, *, run_name: str, start_time_ms: int, tags: Mapping[str, str]
    ) -> ResolvedRun: ...
```

**실험** (T3)
1. `name`이 `SERVICE_EXPERIMENT_PREFIX`로 시작하지 않거나 접두사뿐이면 요청 없이 `TrackingTransportError(GET_EXPERIMENT, PERMANENT)`.
2. `GET experiments/get-by-name?experiment_name=<name>` → 200이면 `experiment.experiment_id`, `experiment.lifecycle_stage`.
   `lifecycle_stage != "active"`면 `PERMANENT`(삭제된 실험을 복원하거나 새로 만들지 않는다 — 공식 문서: 이 엔드포인트는 삭제된 실험도 돌려준다).
3. 404 + `RESOURCE_DOES_NOT_EXIST`면 `POST experiments/create {"name": name}` → `experiment_id`.
4. 생성이 400 + `RESOURCE_ALREADY_EXISTS`면 2를 **한 번만** 다시 한다. 그래도 없으면 `PERMANENT`(`GET_EXPERIMENT`).
5. 생성이 `UNKNOWN_OUTCOME`이면 2를 한 번 다시 해 있으면 그 id, 없으면 원래 `UNKNOWN_OUTCOME` 오류를 다시 던진다.

**Run 검색** (T4) — `POST runs/search`
```json
{"experiment_ids": ["<id>"], "filter": "tags.\"tracksync.analysis_key\" = '<key>'", "run_view_type": "ACTIVE_ONLY",
 "max_results": 10, "order_by": ["attributes.start_time ASC"]}
```
- `key`는 `^[0-9a-f]{32}$`가 아니면 요청 없이 `ValueError("analysis key must be 32 lowercase hex characters")`(필터에 따옴표 주입 방지).
- 응답 `runs[].info.run_id`, `.start_time`, `.artifact_uri`. `runs`가 없으면 빈 목록. 결과는 `(start_time, run_id)` 오름차순으로 다시 정렬한다.

**Run 생성** (T4) — `POST runs/create`
```json
{"experiment_id": "<id>", "run_name": "<run_name>", "start_time": 1766361600000,
 "tags": [{"key": "tracksync.analysis_key", "value": "<key>"}, {"key": "...", "value": "..."}]}
```
- 키 태그는 항상 첫 번째로 넣고, 호출자 `tags`에 같은 키가 있으면 요청 없이 `ValueError("tags must not override tracksync.analysis_key")`.
- 응답 `run.info`를 `MlflowRun`으로 읽는다.

**resolve_run** (T4)
1. `find_runs` → 1개 이상이면 `ResolvedRun(run=첫째, origin="found", duplicate_count=개수−1)`.
2. 없으면 `create_run` 한 번 → `origin="created", duplicate_count=0`.
3. 생성이 `UNKNOWN_OUTCOME`이면 **생성을 다시 보내지 않고** `find_runs`를 한 번 → 있으면 `origin="found_after_unknown"`(첫째, 개수−1), 없으면 원래 오류를 다시 던진다.
4. 생성이 `TRANSIENT`·`PERMANENT`면 그대로 던진다(TRANSIENT는 요청이 처리되지 않았으므로 호출자가 나중에 1부터 다시 하면 안전하다).

## 5. 기록 묶음·상태·태그 (T5, T6)

`src/setlister/tracking/batch.py` (T5, 순수 함수)

```python
MAX_PARAMS = 100
MAX_TAGS = 100
MAX_METRICS = 1000
MAX_ENTRIES = 1000
MAX_KEY_LENGTH = 250
MAX_VALUE_LENGTH = 250
MAX_BODY_BYTES = 1_000_000


class BatchLimitError(ValueError): ...


class Metric(BaseModel):  # frozen, extra forbid
    key: str
    value: float
    timestamp: int  # ms
    step: int = 0


class BatchRequest(BaseModel):  # frozen, extra forbid
    params: dict[str, str]
    tags: dict[str, str]
    metrics: list[Metric]


def split_batch(
    params: Mapping[str, str], tags: Mapping[str, str], metrics: Sequence[Metric], *, run_id: str
) -> list[BatchRequest]: ...
```

- 검증(보내기 전, 하나라도 어기면 `BatchLimitError`): 키가 비었거나 250자 초과 → `"<kind> key must be 1 to 250 characters"`,
  파라미터·태그 값 250자 초과 → `"<kind> value must be at most 250 characters: <key>"`, 지표 값 비유한 → `"metric value must be finite: <key>"`,
  지표 `step < 0` 또는 `timestamp < 0` → `"metric step and timestamp must be non-negative: <key>"`. `<kind>`는 `param`·`tag`·`metric`.
  값 원문은 넣지 않는다(키는 우리 코드의 상수 이름이라 넣는다).
- 같은 파라미터 키에 다른 값은 `Mapping` 입력이라 생기지 않는다. 대신 호출 사이 일관성은 MLflow가 400으로 거절한다(공식 문서: 같은 (키, 값)은 멱등, 다른 값은 오류) → 3절 PERMANENT.
- 나누기: 파라미터 → 태그 → 지표 순서로, 입력 순서를 유지하며 앞 요청부터 채운다. 요청마다 파라미터 ≤100, 태그 ≤100, 지표 ≤1000, 합 ≤1000,
  `{"run_id": run_id, "params": [...], "tags": [...], "metrics": [...]}`를 `json.dumps(separators=(",", ":"))`한 UTF-8 길이 ≤ `MAX_BODY_BYTES`.
  모든 항목은 정확히 한 요청에 한 번 들어간다. 입력이 모두 비면 빈 목록.
- 예: 파라미터 150·태그 20·지표 1200 → `[p100]`, `[p50, t20, m930]`, `[m270]` (세 요청).

`rest.py` (T6)

| 메서드 | 요청 | 응답 |
|---|---|---|
| `log_batch(run_id, batch)` | `POST runs/log-batch {"run_id", "params":[{"key","value"}], "tags":[{"key","value"}], "metrics":[{"key","value","timestamp","step"}]}` | `{}` 무시 |
| `update_run(run_id, status, end_time_ms)` | `POST runs/update {"run_id", "status", "end_time"}` | `run_info` 무시 |
| `set_tag(run_id, key, value)` | `POST runs/set-tag {"run_id", "key", "value"}` | 무시 |

- `status`는 `RunStatus(StrEnum)`: `RUNNING`, `FINISHED`, `FAILED`, `KILLED`(공식 RunStatus 중 `SCHEDULED`는 쓰지 않는다).
- `set_tag`의 key·value 길이는 5절 검증 함수를 재사용한다(`BatchLimitError`).
- 세 메서드는 멱등 작업으로 분류한다(3절). 같은 요청을 다시 보내도 결과가 같다는 것은 MLflow 문서·클라이언트 기준이며 지표는 이력에 한 번 더 쌓일 수 있다(아래 6절).

## 6. 보장하는 것과 보장하지 못하는 것

| 상황 | 094가 하는 일 | 남는 위험 | 줄이는 곳 |
|---|---|---|---|
| 연결 실패·408·429 | TRANSIENT로 돌려줌 | 없음(처리 안 됨) | — |
| 생성 응답 미수신·5xx | 생성 재전송 없이 검색 1회 | 검색에도 없으면 생성됐는지 모른다 → 호출자가 나중에 **검색부터** 다시 해야 한다 | Y3-State(시도 기록), 호출 규칙 |
| 두 프로세스가 동시에 같은 키 검색→생성 | 막지 못함 | 같은 키 Run 2개 이상 → 다음 `resolve_run`부터 가장 이른 Run을 고르고 `duplicate_count`로 알림 | Y3-State 리스 |
| 생성 성공 뒤 `run_id`를 저장하기 전에 프로세스 종료 | 저장하지 않음(지속 상태 없음) | 다음 시도는 검색으로 같은 Run을 찾는다(키 태그가 생성 요청에 함께 들어가므로) | — |
| 지표 재전송 | 막지 않음 | 같은 (키, 값, timestamp, step)이 지표 이력에 두 번 남을 수 있다(최신 값은 같다) | Y3-State의 완료 표시 |
| 파라미터 재전송 | 같은 값이면 멱등 | 다른 값이면 PERMANENT | 결정적 값만 보내는 호출 규칙 |

**정확히 한 번은 보장하지 않는다.** MLflow REST에 생성 멱등 키가 없고 094에는 지속 상태가 없기 때문이다.
094가 보장하는 것은 "한 번의 `resolve_run` 호출은 생성 요청을 최대 1번 보낸다"와 "결과를 모르는 생성 뒤에 생성을 다시 보내지 않는다"까지다.

## 7. Artifact 프록시 — 후속 연동 Y1 (이 스펙 밖)

- 공식 문서로 확인한 것: 업로드 `PUT /api/2.0/mlflow-artifacts/artifacts/<path:artifact_path>`, 다운로드는 같은 경로의 GET,
  `--artifacts-destination` 프록시 모드에서 Run의 `artifact_uri`는 `mlflow-artifacts:/…`이고 클라이언트는 서버를 통해 올린다.
- 확인하지 못한 것: `artifact_uri`의 `mlflow-artifacts:/` 뒤 경로를 그대로 `<path>`로 쓰는지(후보: `mlflow-artifacts:/<exp>/<run>/artifacts` →
  `…/mlflow-artifacts/artifacts/<exp>/<run>/artifacts/<file>`), 필요한 헤더, 응답 본문. 로컬 MLflow나 Dev에서 확인하기 전에는 구현하지 않는다.
- 분류는 3절의 멱등 작업과 같게 둘 예정이다(같은 경로 PUT은 덮어쓰기).

## 8. 후속 인터페이스 (이 스펙 밖, 이름만 예약)

| 후속 | 쓰는 094 인터페이스 | 메모 |
|---|---|---|
| Y2-Retry | `TrackingTransportError.kind` | TRANSIENT·UNKNOWN_OUTCOME은 대기 뒤 다시(UNKNOWN은 반드시 `resolve_run`부터), PERMANENT는 멈추고 기록 |
| Y3-State | `ResolvedRun.run.run_id`, `.duplicate_count` | 생성 직후 `run_id` 커밋, 중복은 상태에 남김 |
| Y4-Lifecycle | `build_http_client(config.timeout_seconds)`, `MlflowRestClient(config.uri, http)` | 프로세스당 클라이언트 하나, 종료 시 `close()` |
| Y5-Payload | `split_batch`, `log_batch`, `update_run`, `set_tag` | 지표 timestamp는 종료 시각 고정(결정적) |
| Y1-Artifact | `MlflowRun.artifact_uri` | 7절 확인 뒤 `upload_artifact(run, path, data, content_type)` |
