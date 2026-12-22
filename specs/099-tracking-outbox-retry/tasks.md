# 099 태스크

이 스펙의 태스크는 T1~T8이다. `src/setlister/tracking/`의 새 모듈 3개(`outbox.py`, `sender.py`, `recorder.py`)와 새 테스트 파일 3개만 바꾸며,
`tmp_path`의 실제 SQLite 파일과 `httpx.MockTransport` 가짜 MLflow만으로 검증한다. 파이프라인·앱 DB·수명주기·artifact·기록 내용은 spec.md "후속 연동" Z1~Z6이다.
구현 위임은 총괄이 따로 배정한다.

## 공통

- **구현은 Codex**(codex-relay). 값·이름·문구·시그니처는 [contract.md](contract.md) 1~7절에서 **그대로 복사**한다. 8·9절은 범위가 아니다.
- 기준: `8b15dbd`(094 T1~T6). 094 공개 이름(`analysis_key`, `MlflowRestClient`, `MlflowRun`, `TrackingTransportError`, `FailureKind`, `RunStatus`,
  `build_http_client`, `Metric`, `split_batch`, `BatchLimitError`)을 import만 한다. `keys.py`·`rest.py`·`batch.py`·`config.py`와 그 테스트는 **수정 파일이 아니다**.
  094 최종 spec-verify에서 이 이름이 바뀌면 진행 중인 태스크를 멈추고 보고한다.
- 백엔드 VERIFY: `uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 커버리지 100%).
  `PYTHONUTF8=1`. 설치·`uv sync`·락파일 변경 금지.
- 세 테스트 파일 맨 위 `pytestmark = pytest.mark.integration`(파일 기반 SQLite — CONTRIBUTING 5.2). 실제 네트워크·MLflow·`data/`·`.env`·환경변수·고정 포트를 쓰지 않는다.
  outbox 파일은 언제나 `tmp_path / "outbox.db"`. 앱 DB(`setlister.db`)를 import하지 않는다.
- 시계는 테스트가 정수 ms를 직접 넘기거나, 전송자에는 `clock = FakeClock(start_ms)`처럼 리스트·속성으로 값을 바꾸는 작은 테스트용 객체의 메서드를 넘긴다(`time.sleep` 금지).
- 스레드 테스트는 `threading.Barrier`로 출발을 맞추고 `join(timeout=10)` 뒤 살아 있는 스레드가 없음을 단언한다. 각 스레드는 **자기 엔진**을 쓴다(프로세스 2개를 흉내).
- 가짜 MLflow(T5에서 `tests/test_tracking_sender.py` 안에 정의, T6·T8이 재사용): `FakeMlflow` 클래스가 `runs: dict[str, dict]`, `requests: list[httpx.Request]`,
  실패 주입 큐(`fail_next: dict[str, list[Callable[[httpx.Request], httpx.Response]]]`, 키는 엔드포인트 이름)를 갖고 `handler(request) -> httpx.Response`가
  `experiments/get-by-name`(항상 `{"experiment": {"experiment_id": "1", "name": ..., "lifecycle_stage": "active"}}`), `runs/search`(태그 필터의 키로 `runs`에서 찾아 `start_time`·`run_id`순),
  `runs/create`(새 `run_id = f"r{n}"`, `artifact_uri = f"mlflow-artifacts:/1/{run_id}/artifacts"`, 저장), `runs/log-batch`·`runs/update`·`runs/set-tag`(Run에 반영)를 흉내 낸다.
  "서버에는 생성됐지만 응답은 503"은 실패 주입 함수가 Run을 저장한 뒤 503을 돌려주게 한다. 클라이언트는
  `MlflowRestClient("http://mlflow:5000", build_http_client(5.0, transport=httpx.MockTransport(fake.handler)))`.
- `Any`·맨 컬렉션·`# type: ignore`·`cast` 남용 금지. 가짜의 JSON 값 타입은 pydantic `JsonValue` 또는 구체 `TypedDict`/모델로 좁힌다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2, AC-3 | T2 |
| AC-4, AC-5 | T3 |
| AC-6 | T4 |
| AC-7, AC-8 | T5 |
| AC-9, AC-10 | T6 |
| AC-11, AC-12 | T7 |
| AC-13 | T8 |

## 태스크

### T1 추적 전용 SQLite outbox 파일과 스키마를 준비한다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_tracking_outbox.py::test_outbox_engine_uses_durable_serialized_sqlite, tests/test_tracking_outbox.py::test_outbox_engine_rejects_unsafe_locations_and_versions
- 수정 파일: src/setlister/tracking/outbox.py
- 메모:
  - contract.md 2절 그대로: `OUTBOX_SCHEMA_VERSION`, `OUTBOX_BUSY_TIMEOUT_SECONDS`, `OUTBOX_METADATA`, 테이블 2개, `OutboxError`·`OutboxPayloadError`·`LeaseLostError`,
    `make_outbox_engine`, `ensure_outbox_schema`. 3절 이후 메서드는 만들지 않는다(StrEnum 중 2절 열 기본값에 필요한 것은 만들어도 된다).
  - `test_outbox_engine_uses_durable_serialized_sqlite`: `make_outbox_engine(tmp_path / "outbox.db")` 직후 파일이 없음. `ensure_outbox_schema`를 두 번 부른 뒤
    연결에서 `PRAGMA journal_mode`=`wal`, `PRAGMA synchronous`=`2`, `PRAGMA foreign_keys`=`1`, `PRAGMA user_version`=`1`, `PRAGMA busy_timeout`=`2000`,
    `sqlite_master`의 테이블이 `tracking_outbox_runs`·`tracking_outbox_events` 두 개. 트랜잭션 시작이 `BEGIN IMMEDIATE`인지는
    엔진 A가 `engine.begin()` 안에서 아무 쓰기도 안 한 채 열려 있을 때, `busy_timeout_seconds=0.1`인 엔진 B의 `begin()`이 `OperationalError`(database is locked)로 끝나는 것으로 확인한다.
  - `test_outbox_engine_rejects_unsafe_locations_and_versions`(parametrize): 상대 경로 `Path("outbox.db")`, `Path(":memory:")`, 없는 디렉터리 `tmp_path / "missing" / "outbox.db"`,
    timeout `0`, `31`, `nan`, `inf` → `OutboxError`이고 문구가 계약 표와 정확히 같으며 `str(tmp_path)`가 메시지에 없다. 없는 디렉터리를 만들지 않았음을 확인.
    `user_version`을 `sqlite3`로 7로 바꾼 파일 → `ensure_outbox_schema`가 `OutboxError("unsupported tracking outbox schema version")`.
- 커밋: feat(tracking): prepare the durable tracking outbox database
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9f23b0c`; Codex 전체 1345 passed·100%, Claude 독립 검토 통과: `tests/test_tracking_outbox.py` 10 passed·outbox.py 라인·브랜치 100%(42문·14분기), 변경 파일 outbox.py·test_tracking_outbox.py 2개, 트레일러 `Task: 099-T1`·`Co-Authored-By: Codex`, agent_scope `353fd7c..9f23b0c` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 상수·예외 3개·두 함수 시그니처와 검사 순서·문구가 계약 2절과 같고, 오류에 경로 원문이 없다. 3절 이후 이름은 없다. import는 SQLAlchemy Core·표준 라이브러리뿐이다.
    connect 리스너가 `isolation_level=None` 뒤 WAL·FULL·FK·busy_timeout(ms 정수)을 걸고, begin 리스너가 `BEGIN IMMEDIATE`를 연다(두 번째 엔진 0.1초 대기 후 locked로 확인). 엔진 생성만으로 파일이 생기지 않는다.
    `ensure_outbox_schema`는 한 트랜잭션에서 버전 0·1만 받고 `create_all`(checkfirst) 뒤 `user_version=1`. 버전 7은 거절 후 버전과 빈 스키마가 그대로다.
    tmp 탐침 추가 확인: 두 테이블의 열 이름·타입·null·PK 순서가 계약 표와 같고, events→runs FK가 실제로 강제되며 `(analysis_key, event_id)` 유일 인덱스가 있다. 버전 1 파일을 새 엔진으로 다시 준비해도 그대로 1이다.
  - 남는 위험(수용): 카운터 기본값은 SQLite 텍스트 리터럴 `'0'`이지만 INTEGER 친화성으로 0으로 저장된다. 1 ms 미만 timeout(예: 0.0004초)은 `busy_timeout=0`으로 내려가 대기 없이 locked가 되나 계약의 "ms 정수" 그대로이고 실제 설정값은 기본 2초라 수용한다.

### T2 분석 사건을 멱등·순서대로 넣고 개인정보를 미리 거절한다
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: integration — tests/test_tracking_outbox.py::test_events_are_idempotent_ordered_and_terminal_wins, tests/test_tracking_outbox.py::test_private_or_reserved_payload_is_rejected_before_writing
- 수정 파일: src/setlister/tracking/outbox.py
- 메모:
  - contract.md 3절 그대로: StrEnum 6개, `EnqueueResult`, `RecordMetric`·`RunOpening`·`RunRecord`·`TerminalEvent`·`OutboxEvent`·`OutboxRow`,
    `TrackingOutbox.__init__/register/add_progress/add_terminal/snapshot/events`, `FORBIDDEN_KEY_TOKENS`, 검증 문구.
  - 테스트 키 `"0" * 32`, `run_name="analysis-00000000"`. 등록 기본값(`pending`, `unresolved`, `next_attempt_ms=now`)을 `snapshot`으로 확인.
  - `test_events_are_idempotent_ordered_and_terminal_wins`(한 함수 안 시나리오): 같은 등록 2번 → `ADDED`·`DUPLICATE`(다른 `start_time_ms`로 다시 등록해도 첫 값 유지).
    미등록 키 진행 → `NOT_REGISTERED`. 진행 3 → `ADDED`, 3 다시 → `DUPLICATE`, 5 → `ADDED`(3은 `superseded`), 4 → `STALE`. 순번은 1, 2(빈칸 없이 증가).
    종료 `done` → `ADDED`(5가 `superseded`, 종료 순번 3), 같은 종료 → `DUPLICATE`, `failed` 종료 → `CONFLICT`(첫 종료 본문 유지), 진행 6 → `AFTER_TERMINAL`.
    미등록 키에 바로 종료 → 행과 종료 사건이 함께 생김. `next_attempt_ms`가 이미 미래 값(백오프 흉내로 테이블에 직접 UPDATE)이면 진행을 넣어도 그대로이고, `stopped` 행이면 `NULL` 그대로.
  - `test_private_or_reserved_payload_is_rejected_before_writing`(parametrize): 키 `"ABC"`, run_name 불일치, `start_time_ms=-1`, `chunks_done=True`·`-1`,
    태그 키 `source_url`·`user.email`·`note`·`Bad Key`, 파라미터 키 `channel_name`, 지표 키 `track.title`, 키에 `source_id` 포함, 예약 태그 `tracksync.outcome`(생성·종료 태그 각각),
    태그 값 `https://example.invalid/x`, 파라미터 값 `a@b.co`, 지표 값 `nan`·`inf`, `step=-1`. 각 경우 `OutboxPayloadError`, 문구가 계약 표와 정확히 같고 값 원문(`example.invalid`, `a@b.co`)이 없으며,
    전후 두 테이블 행 수가 같다. 통과 확인: 키 `tracks.auto_titled`·`tracksync.terminal_at_source`·`classifier.checkpoint_sha256`은 `ADDED`.
- 커밋: feat(tracking): queue analysis events idempotently in the outbox
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`994a3b3`; Codex 보고: RED는 `TrackingOutbox` 부재 1 failed, 전체 1369 passed·100%(4907문·1004분기). Claude 독립 검토 통과: `tests/test_tracking_outbox.py` 34 passed·outbox.py 라인·브랜치 100%(222문·52분기), 변경 파일 outbox.py·test_tracking_outbox.py 2개, 트레일러 `Task: 099-T2`·`Co-Authored-By: Codex`, agent_scope `5f9c76e..994a3b3` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: StrEnum 6개·`EnqueueResult`·모델 6개·`TrackingOutbox` 5개 메서드·`FORBIDDEN_KEY_TOKENS`·검증 문구가 계약 3절과 같고 4절 이후 이름은 없다. 모든 검증이 `engine.begin()` 전에 끝나 실패 시 두 테이블 행 수가 그대로다.
    `add_progress` 판정 순서(미등록→종료 뒤→같은 n→`n <= max`→추가)가 계약 그대로이고, 진행은 늘어나는 순서로만 들어가 마지막 순번 본문을 최댓값으로 쓴다(superseded 포함). 순번은 `max(seq)+1`로 빈칸이 없다.
    종료는 정규 JSON 비교로 `DUPLICATE`/`CONFLICT`를 가르고 첫 종료를 유지하며, 새 진행·종료는 `pending` 진행만 `superseded`로 바꾼다(`sent`는 그대로). 예약은 `pending` 행에만 `COALESCE`라 백오프 값을 앞당기지 않는다.
    tmp 탐침 추가 확인: `stopped` 행에 진행·종료는 `ADDED`이되 `next_attempt_ms`는 `NULL` 그대로, 백오프 중(999) 행에 종료를 넣어도 999 유지, 기존 키에 다른 opening으로 종료하면 첫 등록 값 유지,
    `progress:0`도 정상 추가·중복, 지표만 다른 두 번째 종료는 `CONFLICT`, `tracksync.finalized`·`mailto:x@y.zz`·`user_id`·`artist.name`·`a/url`은 모두 거절되고 행이 생기지 않는다.
  - 남는 위험(수용): 계약 3절은 검증 순서를 정하지 않아 구현은 시각 검사를 `run_name` 검사보다 먼저 한다(둘 다 어긴 입력의 문구만 달라진다). `RecordMetric.step`은 `InstanceOf[int]`라 문자열은 pydantic이 먼저 거절한다.
  - T3 준비: T2가 `pending`·`next_attempt_ms` 예약과 사건 상태를 계약대로 남겨 T3의 `claim_next`·펜스 쓰기가 그대로 이어받을 수 있다. 막는 것은 없다.

### T3 리스로 행 하나를 한 전송자만 잡고 리스를 잃으면 쓰지 않는다
- 담당: Codex
- AC: AC-4, AC-5
- 테스트: integration — tests/test_tracking_outbox.py::test_only_one_owner_claims_a_due_row, tests/test_tracking_outbox.py::test_writes_without_the_lease_are_fenced
- 수정 파일: src/setlister/tracking/outbox.py
- 메모:
  - contract.md 4절 그대로: `LEASE_SECONDS`, `Claim`, `new_owner_token`, `claim_next`, `renew`, `pending_events`, `set_run_id`, `mark_create_intent`, `clear_create_intent`,
    `mark_event_sent`, `finalize`, `release`. `MlflowRun`은 `setlister.tracking.rest`에서 import.
  - `test_only_one_owner_claims_a_due_row`: 등록 1건. 엔진 2개·스레드 2개가 `Barrier` 뒤 같은 `now_ms`로 `claim_next` → 정확히 하나만 `Claim`, 다른 하나는 `None`.
    다른 소유자가 `now+120000`에는 `None`, `now+120001`에는 얻는다(만료 이어받기). `next_attempt_ms`가 미래·`NULL`이거나 `finalized`·`stopped`면 `None`.
    여러 행이면 `(next_attempt_ms, created_ms, analysis_key)` 순. 잘못된 소유자 토큰(`"X"`)은 `OutboxError`. `new_owner_token()`은 32자 소문자 hex이고 두 번 부르면 다르다.
  - `test_writes_without_the_lease_are_fenced`(parametrize로 7개 쓰기 메서드): A가 잡고 리스 만료 뒤 B가 잡은 상태에서 A의 `renew`·`set_run_id`·`mark_create_intent`·`clear_create_intent`·
    `mark_event_sent`·`finalize`·`release` → `LeaseLostError`, 행·사건이 호출 전과 같다(`snapshot`·`events` 비교). 같은 소유자 정상 경로도 같은 테스트에서 확인:
    `mark_create_intent` 두 번 → `create_attempts=2`, `create_since_ms`=마지막 now. `set_run_id("r1")` 뒤 `set_run_id("r1")`은 통과, `"r2"`는 `OutboxError("run id is already fixed")`.
    `mark_event_sent`를 이미 `sent`인 순번에 → `OutboxError("event is not pending")`. `release`는 남은 `pending` 사건이 있으면 `next_attempt_ms=now`, 없으면 `NULL`, `attempts=0`.
    `finalize` 뒤 행은 `finalized`, 리스·`next_attempt_ms`가 `NULL`, 종료 사건 `sent`.
- 커밋: feat(tracking): lease outbox rows to a single sender
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7117860`; Codex 보고: RED는 `new_owner_token`·`claim_next` 부재로 8 failed, 전체 1377 passed·100%(4986문·1016분기). Claude 독립 검토 통과: `tests/test_tracking_outbox.py` 42 passed·outbox.py 라인·브랜치 100%(301문·64분기), 경합 테스트 5회 반복 모두 통과, 변경 파일 outbox.py·test_tracking_outbox.py 2개, 트레일러 `Task: 099-T3`·`Co-Authored-By: Codex`, agent_scope `a27c8d8..7117860` rc=0. `.agent-reports/099-T3.md`는 `.gitignore`(`.agent-reports/`)로 무시된다. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: `LEASE_SECONDS`·`Claim`(frozen·forbid, 필드 10개)·`new_owner_token`·9개 메서드 이름과 시그니처가 계약 4절과 같다. `claim_next`는 엔진의 `BEGIN IMMEDIATE` 트랜잭션 안에서 고르고 바꿔 두 엔진·두 스레드 경합에도 하나만 얻는다.
    고르는 조건(`pending`·`next_attempt_ms` 비NULL·`<= now`·리스 없음 또는 `< now`)과 `(next_attempt_ms, created_ms, analysis_key)` 순서가 계약 그대로다. 펜스는 키·소유자·`lease_until_ms >= now`·`pending`이라 `lease_until_ms == now`에 보유자는 쓰고 다른 소유자는 못 얻는다.
    7개 쓰기가 모두 펜스 `UPDATE`이고 영향 0이면 `LeaseLostError`, `engine.begin()` 롤백으로 행·사건이 그대로다. `set_run_id`는 펜스 실패를 먼저 가려 리스를 잃은 경우 `LeaseLostError`, 펜스 통과·다른 Run ID면 `OutboxError("run id is already fixed")`.
    `mark_event_sent`·`finalize`는 행 펜스 → 사건 `pending` 순으로 확인하고, `finalize`는 사건 `sent`와 행 `finalized`·리스·예약·오류 해제를 한 트랜잭션에서 한다. `release`는 남은 `pending` 사건 유무로 `next_attempt_ms`를 `now`/`NULL`로 정한다.
    tmp 탐침 추가 확인: 이미 `sent`인 종료 순번으로 `finalize`하면 `OutboxError`이고 행·사건이 그대로(롤백), 없는 순번 `mark_event_sent`도 같다. 만료 뒤 다른 Run ID로 `set_run_id`하면 `LeaseLostError`이고 Run ID 유지. 리스 중 `stopped`로 바뀐 행의 `renew`는 `LeaseLostError`.
  - 문서 정정: 계약 1절이 "`outbox.py`는 `rest`에서 `FailureKind`만 import"라 4절 시그니처(`MlflowRun`)·이 태스크 메모와 어긋나 `FailureKind`·`MlflowRun`으로 고쳤다.
  - 남는 위험(수용): `finalize`는 순번이 종료 사건인지 따로 확인하지 않는다(계약이 요구하지 않고, 전송자(T6)가 종료 사건 순번만 넘긴다). 펜스는 소유자 기준이라 같은 소유자의 이전 `Claim`으로도 쓸 수 있고, `now`가 되돌아가면 `renew`가 리스를 줄일 수 있다(호출자 시계는 단조 증가로 가정).
    `outbox.py`가 `rest`를 import하므로 `recorder.py`는 간접으로 `httpx`를 적재한다. 계약 1절 금지는 직접 import(`ast`)만 본다.
  - T4 준비: `_update_owned`·`_fence`가 `record_failure`·`stop`의 펜스 쓰기에 그대로 쓰이고, `release`가 `attempts=0`으로 성공 패스 초기화를 이미 한다. `FailureKind` import와 `StopReason`·백오프 상수만 더하면 된다. 막는 것은 없다.

### T4 실패를 제한된 백오프로 다시 예약하고 고칠 수 없으면 멈춘다
- 담당: Codex
- AC: AC-6
- 테스트: integration — tests/test_tracking_outbox.py::test_failures_back_off_until_bounded_stop, tests/test_tracking_outbox.py::test_stopped_rows_can_be_requeued_and_errors_are_sanitized
- 수정 파일: src/setlister/tracking/outbox.py
- 메모:
  - contract.md 5절 그대로: 상수 3개, `StopReason`, `backoff_seconds`, `record_failure`, `stop`, `requeue`, `last_error` 정리.
  - `test_failures_back_off_until_bounded_stop`: `backoff_seconds` 1→30, 2→60, 7→1920, 8→3600, 48→3600, 0·`True` → `ValueError`(문구).
    반복(claim → `record_failure(TRANSIENT, …)` → 시계를 `next_attempt_ms`로)으로 `next_attempt_ms − now`가 30000, 60000, …(상한 3600000)이고 47번째까지 `pending`, 48번째에
    `RowState.STOPPED`·`stop_reason="attempts_exhausted"`·`next_attempt_ms is None`. `UNKNOWN_OUTCOME`도 같은 백오프. `PERMANENT` 첫 번에 `stopped/permanent`.
    중간에 성공 패스(`release`)가 있으면 `attempts`가 0으로 돌아가 다음 실패 대기가 다시 30초. `stop(PAYLOAD_INVALID, …)`는 `attempts`를 바꾸지 않는다. 리스 없는 `record_failure`·`stop` → `LeaseLostError`.
  - `test_stopped_rows_can_be_requeued_and_errors_are_sanitized`: `requeue`는 `stopped` 행만 `True`(`attempts=0`, `create_attempts=0`, `next_attempt_ms=now`, `stop_reason`·`last_error` `None`, `run_id` 유지),
    `pending`·`finalized`·없는 키는 `False`. `last_error`: 300자 오류 → 200자, `"MLflow create_run failed: unknown_outcome (HTTP 503) TEMPORARILY_UNAVAILABLE"` 그대로,
    `"http://mlflow:5000 down"`·`"x@y.z"`·`"a\nb"`·`""` → `"error_redacted"`.
- 커밋: feat(tracking): back off failed outbox deliveries with a bounded stop
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1556de0`; Codex 보고: RED는 `backoff_seconds`·`requeue` 부재로 2 failed, 전체 1379 passed·100%(5023문·1026분기). Claude 독립 검토 통과: `tests/test_tracking_outbox.py` 44 passed(3회 반복)·outbox.py 라인·브랜치 100%(338문·74분기), 변경 파일 outbox.py·test_tracking_outbox.py 2개, 트레일러 `Task: 099-T4`·`Co-Authored-By: Codex`, agent_scope `caa87ce..1556de0` rc=0. `.agent-reports/099-T4.md`는 `.gitignore`로 무시된다. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 상수 3개(30·3600·48)·`StopReason` 4값·`backoff_seconds`·`record_failure`·`stop`·`requeue` 이름과 시그니처가 계약 5절과 같다. `backoff_seconds`는 `bool`·1 미만을 같은 문구로 거절하고, 시프트를 `MAX_ATTEMPTS`로 묶어 큰 입력도 3600이다.
    `record_failure`는 한 `BEGIN IMMEDIATE` 트랜잭션에서 펜스 조건으로 DB `attempts`를 읽고 `+1`, `PERMANENT`가 소진보다 먼저 `stopped/permanent`, `>= 48`이면 `attempts_exhausted`, 그 밖은 `pending`·`now + backoff*1000`. `TRANSIENT`·`UNKNOWN_OUTCOME`은 같은 백오프. 모든 경우 `last_error` 정리·리스 해제.
    `stop`은 `attempts`를 건드리지 않고 펜스 쓰기. `requeue`는 `state='stopped'` 조건 `UPDATE`라 `pending`(리스 중 포함)·`finalized`·없는 키는 `False`, `run_id`·`identity`·사건 유지. 오류 정리는 자르기 전 전체 문자열에서 `://`·`@`·제어 문자·빈 값을 가린 뒤 200자로 자른다.
    tmp 탐침 추가 확인: 만료 리스(`lease_until+1`)의 `record_failure`·`stop`은 `LeaseLostError`이고 행 그대로, `lease_until == now`는 쓴다. `attempts=47`에서 `PERMANENT`는 `permanent`(소진보다 우선), 46→47은 `pending`·3600초. `stopped` 행은 먼 미래에도 `claim_next`가 고르지 않고 이전 `Claim`으로 쓰지 못한다.
    `requeue` 두 번째는 `False`, `stop(CREATE_UNCONFIRMED_LIMIT)`는 `attempts` 유지, 200자 뒤의 `@`도 `error_redacted`, 탭도 가린다, 비ASCII 문자는 그대로 둔다.
  - 남는 위험(수용): `requeue`는 `create_attempts`를 0으로 돌리지만 `identity`(`create_unconfirmed`)·`create_since_ms`는 계약대로 남기므로, 재개 뒤 정착·검색 판단은 T5 전송자가 그 값으로 한다. 지터 없음은 계약이 정한 대로(프로세스당 전송자 하나).
  - T5 준비: `record_failure(err.kind, str(err))`·`stop(PAYLOAD_INVALID / CREATE_UNCONFIRMED_LIMIT / PERMANENT, …)`가 계약 6절 예외 처리 표가 부르는 모양 그대로 있고, `mark_create_intent`·`set_run_id`·`release`(T3)와 함께 식별·생성 절차에 필요한 outbox 쓰기가 모두 있다. 막는 것은 없다.

### T5 생성 의도를 먼저 남기고 결과를 모르는 생성은 검색으로 해소한다
- 담당: Codex
- AC: AC-7, AC-8
- 테스트: integration — tests/test_tracking_sender.py::test_run_identity_is_found_or_created_once, tests/test_tracking_sender.py::test_unconfirmed_creation_is_settled_by_search_before_recreating
- 수정 파일: src/setlister/tracking/sender.py
- 메모:
  - contract.md 6절의 상수·`ArtifactUpload`·`PassResult`·`OutboxSender.__init__`·`run_once`, "공통", "예외 처리" 표, "식별"과 "생성 절차". 전달은 이 태스크에서
    "pending 사건이 없으면 `release` → `DELIVERED`"까지만 한다(진행·종료 전송은 T6). `drain`은 T8.
  - 이 파일 안에 공통 메모의 `FakeMlflow`와 `FakeClock`을 정의한다(T6·T8 재사용).
  - `test_run_identity_is_found_or_created_once`(parametrize): 같은 키 Run 0개 → 생성 요청 1개, 생성 요청 **직전에** outbox가 `create_unconfirmed`·`create_attempts=1`이었음
    (가짜의 create 처리기 안에서 별도 엔진으로 `snapshot`을 읽어 기록), 결과 `DELIVERED`·`identity=resolved`·`run_id="r1"`·`artifact_uri` 저장. 1개 → 생성 0개. 2개(start_time 200·100) → 100인 Run, `duplicate_count=1`.
    다음 `run_once`는 `IDLE`(할 일 없음, `next_attempt_ms` `NULL`). 실험 조회는 인스턴스당 1번. 생성 태그 첫 항목이 분석 키 태그(094).
    `get-by-name` 429 → `RETRY_SCHEDULED`, `attempts=1`, `last_error`가 094 문구.
  - `test_unconfirmed_creation_is_settled_by_search_before_recreating`(시나리오 parametrize):
    (a) 생성 처리기가 Run을 저장하고 503 → `RETRY_SCHEDULED`·`create_unconfirmed`. 시계를 백오프 뒤로 → 검색이 찾아 `resolved`, 생성 요청 총 1개.
    (b) 생성이 `ReadTimeout`이고 서버에 없음 → 정착 600초 안의 시도는 검색만 하고 `RETRY_SCHEDULED`(`last_error="run creation unconfirmed"`), 생성 요청 1개 그대로.
        시계를 `create_since_ms + 600000` 이후로 → 생성 1번 더(`create_attempts=2`). 이를 반복해 3번째 생성까지 결과 모름이면, 정착 뒤 4번째 대신 `STOPPED`·`create_unconfirmed_limit`, 생성 요청 총 3개.
    (c) "생성 의도 커밋 뒤 프로세스 종료": outbox에 직접 `mark_create_intent`만 해 둔 행(가짜에는 그 키 Run이 이미 있음)을 새 전송자가 처리 → 생성 0개, `resolved`.
    (d) 생성 `ConnectError`(미도달) → `clear_create_intent`로 `unresolved`, `RETRY_SCHEDULED`. 생성 400 → `STOPPED`·`permanent`.
    (e) 예외 처리 표(`monkeypatch.setattr`로 해당 `TrackingOutbox` 인스턴스 메서드 하나만 바꾼다): `set_run_id`가 `RuntimeError` → `RETRY_SCHEDULED`·`last_error="unexpected RuntimeError"`;
        `set_run_id`가 `LeaseLostError` → `LEASE_LOST`이고 그 뒤 쓰기 없음; `claim_next`가 `sqlalchemy.exc.OperationalError` → `STORE_ERROR`; `set_run_id`가 `OperationalError`이고 이어지는 `record_failure`도
        `OperationalError` → `STORE_ERROR`. 모든 경우 `run_once`가 예외를 던지지 않고, 경고 로그에 예외 클래스 이름만 있다.
- 커밋: feat(tracking): settle run identity without unsafe recreation
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`d661ea6`; Codex 보고: RED는 `setlister.tracking.sender` 부재로 ModuleNotFoundError, 전체 1397 passed·100%. Claude 독립 검토 통과: `tests/test_tracking_sender.py` 18 passed·sender.py 라인·브랜치 100%(92문·18분기), 변경 파일 sender.py·test_tracking_sender.py 2개, 트레일러 `Task: 099-T5`·`Co-Authored-By: Codex`, agent_scope `d103f02..d661ea6` rc=0. `.agent-reports/099-T5.md`는 `.gitignore`로 무시된다. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 상수 6개·`ArtifactUpload`·`PassResult` 7값·`OutboxSender.__init__` 시그니처가 계약 6절과 같다. 실험 id는 인스턴스에 한 번 저장하고 실패하면 다음 패스에 다시 얻는다. HTTP 호출마다 직전에 `renew`, outbox 쓰기·`renew`마다 `clock_ms()`를 새로 읽는다.
    식별은 `run_id`가 있으면 건너뛰고, 검색 결과가 있으면 `runs[0]`·`len−1`로 정한다(094 정렬). `create_unconfirmed`는 검색이 비면 600초 안에서 `record_failure(UNKNOWN_OUTCOME, UNCONFIRMED_ERROR)`, 정착 뒤 `create_attempts >= 3`이면 `stop(CREATE_UNCONFIRMED_LIMIT)`, 아니면 생성 절차.
    생성 절차는 `mark_create_intent`(별도 커밋) → `renew` → `create_run`이고, `TRANSIENT`만 `clear_create_intent` 뒤 실패 기록, `UNKNOWN_OUTCOME`은 의도 유지, `PERMANENT`는 `stopped/permanent`. 094 `resolve_run`은 쓰지 않는다.
    예외 표: `LeaseLostError` → 쓰기 없이 `LEASE_LOST`, `TrackingTransportError` → `record_failure`, `BatchLimitError` → `stop(PAYLOAD_INVALID)`, `SQLAlchemyError`·`OutboxError` → 클래스 이름 경고·`STORE_ERROR`, 그 밖 → `unexpected <Class>`. 경고 로그에 예외 메시지가 없다.
    tmp 탐침 추가 확인: `set_run_id` `RuntimeError` 뒤 `record_failure`가 `OperationalError`면 `STORE_ERROR`(테스트의 `failure-store`는 `set_run_id`에서 바로 `STORE_ERROR`라 이 경로를 따로 밟지 않는다). 생성 중 리스가 만료된 소유자 A는 `LEASE_LOST`·`create_unconfirmed`·`create_attempts=1`로 남고, 새 소유자 B가 검색만으로 `r1`을 정해 생성 요청이 1개 그대로이며, A의 다음 패스는 `IDLE`.
    `drain`·`pending_events`·진행·종료 전송은 없다(T6·T8 미구현 확인).
  - 남는 위험(수용): `run_once`의 바깥 `except Exception`은 `claim_next`나 실패 기록에서 난 비저장 예외도 `STORE_ERROR`로 돌린다(잡은 행이 없거나 기록이 불가능한 경우라 계약 표와 충돌하지 않는다). `create_since_ms` 확인은 `assert`라 `-O`에서 빠지지만 `create_unconfirmed` 행은 언제나 값이 있다. `clear_create_intent`는 계약대로 `create_attempts`를 줄이지 않아 미도달 생성도 3회 한도에 센다.
  - T6 준비: `_process`가 식별 뒤 `release`로 끝나는 자리에 계약 6절 "전달"(pending 사건 순회·`split_batch`·`finalize`)을 넣으면 되고, `FakeMlflow`가 `log-batch`·`update`·`set-tag`를 이미 흉내 낸다. 막는 것은 없다.

### T6 진행과 종료 기록을 순서대로 보내고 실패하면 종료를 처음부터 다시 보낸다
- 담당: Codex
- AC: AC-9, AC-10
- 테스트: integration — tests/test_tracking_sender.py::test_events_are_delivered_in_order_and_finalized, tests/test_tracking_sender.py::test_interrupted_terminal_delivery_is_replayed_idempotently
- 수정 파일: src/setlister/tracking/sender.py
- 메모:
  - contract.md 6절 "전달" 그대로. `split_batch`는 `log_batch` 바로 앞에서만 부른다(다른 곳에서 부르거나 결과를 저장하지 않는다).
  - **사건 넣기 순서(설계 정정)**: T2 `_append`는 새 진행·종료가 들어올 때마다 `pending` 진행을 모두 `superseded`로 바꾼다(계약 6절 "보낼 사건의 모양").
    그래서 진행을 보내는 것을 보려면 **사건 하나를 넣고 → `run_once` → 다음 사건을 넣는** 순서로만 쓴다. 테스트는 공개 API(`add_progress`·`add_terminal`·`run_once`·`snapshot`·`events`)만 쓰고
    테이블을 SQL로 직접 고치지 않는다. 넣기 전에 `clock.now += 1000`처럼 시각을 올려 사건마다 `created_ms`가 다르게 해도 된다(넣은 시각 = `next_attempt_ms`라 같은 시각에 바로 잡힌다).
  - T5의 `FakeMlflow.handler`를 "요청 기록 + 실패 주입"과 정상 처리 `apply(request)`로 나눠, 주입 큐에 `fake.apply`(통과)를 앞에 넣어 **두 번째** 요청만 실패시킬 수 있게 한다
    (예: `fake.fail_next["runs/log-batch"] = [fake.apply, connect_error]`, `connect_error`는 `httpx.ConnectError("down", request=request)`를 던진다 → 094가 `TRANSIENT`로 분류). 기존 T5 테스트 동작은 그대로.
  - `test_events_are_delivered_in_order_and_finalized`(parametrize `case`, 이름·ID 고정):
    - `done`·`partial`·`failed`(훅 있음): 픽스처 등록 뒤 ① `add_progress(1)` → `run_once` `DELIVERED`(행 `pending`·`run_id="r1"`·`next_attempt_ms is None`·`attempts=0`, 진행 1 `sent`)
      ② `add_progress(2)` → `run_once` `DELIVERED`(진행 2 `sent`) ③ 종료(파라미터 150개·태그 2개·지표 3개, end_time 1766361600000) → `run_once` `FINALIZED`.
      `fake.endpoints` 전체가 `[experiments/get-by-name, runs/search, runs/create, runs/log-batch(진행1), runs/log-batch(진행2), runs/log-batch(종료 1/2), runs/log-batch(종료 2/2), runs/update, runs/set-tag]`이고
      (파라미터 150 → `split_batch`가 묶음 1 = 파라미터 100, 묶음 2 = 파라미터 50·태그 3·지표 3), 훅은 종료 묶음 2 뒤·`update` 앞에 1번 불린다(요청 인덱스로 위치 확인).
      진행 지표 `{"key": "progress.chunks_done", "value": n.0, "step": n, "timestamp": 진행 n의 created_ms}`, 종료 지표 timestamp가 모두 end_time, 태그에 `tracksync.outcome=<outcome>`,
      상태 `FINISHED`/`FINISHED`/`FAILED`, 마지막 `set-tag {"key": "tracksync.finalized", "value": "true"}`. 훅 인자는 `(key, MlflowRun(run_id="r1", start_time=123, artifact_uri="mlflow-artifacts:/1/r1/artifacts"))`.
      행 `finalized`·`attempts=0`·`next_attempt_ms`·리스 `None`, 사건 3개 모두 `sent`. 이어 `run_once` → `IDLE`.
    - `no-hook`: `done`과 같은 순서이되 `upload_artifacts=None`, 훅 단계 없이 같은 요청 순서.
    - `coalesced`(대체 단언): 패스 전에 `add_progress(1)`·`add_progress(3)` → `run_once` `DELIVERED`, 진행 `log-batch` 1개(value 3.0, step 3), 진행 1 `superseded`·3 `sent`.
      이어 `add_progress(5)`·종료를 패스 없이 넣고 → `run_once` `FINALIZED`, 이 패스의 `log-batch`는 종료 묶음 2개뿐(진행 5는 `superseded`로 남고 보내지 않음).
    - `payload-invalid`: 파라미터 값 251자 종료만 넣고 → `run_once` `STOPPED`, `stop_reason="payload_invalid"`·`last_error="BatchLimitError"`, 요청은 `get-by-name, search, create`뿐(`log-batch`·`update`·`set-tag` 0개), 종료 `pending`.
  - `test_interrupted_terminal_delivery_is_replayed_idempotently`(parametrize 실패 지점 `log-batch-2`·`artifact`·`update`·`set-tag`, 모두 기록 훅 있음, outcome `done`):
    준비 `add_progress(1)` → `run_once` `DELIVERED`. 실패 주입(`log-batch-2`는 `[fake.apply, connect_error]`, `update`·`set-tag`는 `[connect_error]`, `artifact`는 훅이 첫 호출에 `RuntimeError`).
    종료 넣기 → 첫 `run_once` `RETRY_SCHEDULED`: 종료 `pending`, 진행 `sent`, `attempts=1`, `next_attempt_ms − now == 30000`, `last_error`는 HTTP 실패면 `str(TrackingTransportError(<해당 Operation>, TRANSIENT))`, 훅이면 `"unexpected RuntimeError"`.
    `setup.advance()`(시계 = `next_attempt_ms`) → `run_once` `FINALIZED`, `attempts=0`, 사건 모두 `sent`.
    횟수는 계약 6절 "재전송 횟수" 표 그대로 단언한다(요청 수와 성공 수를 나눠: 실패 주입 요청 1개는 서버에 반영되지 않음). 공통: 가짜 Run 1개, `create` 1번, `search` 1번, 진행 `log-batch` 1번.
    논리 최종 상태: Run `FINISHED`·`end_time=1766361600000`·파라미터 150개·태그 `tracksync.outcome=done`·`tracksync.finalized=true`, 지표의 서로 다른 (key·value·timestamp·step) 집합이
    실패 없는 전송과 같다. 지표 이력의 종료 지표 개수는 `log-batch-2`면 1번, 나머지는 2번이다(094 6절 이력 중복 허용).
- 커밋: feat(tracking): deliver outbox events in order and replay interrupted terminals
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7f6d40d`; Codex 보고: RED 10 failed(전송자가 사건을 보내지 않고 `DELIVERED`), GREEN 10 passed, 전체 1407 passed·100%. Claude 독립 검토 통과: `tests/test_tracking_sender.py` 28 passed·sender.py 라인·브랜치 100%(125문·28분기), 변경 파일 sender.py·test_tracking_sender.py 2개, 트레일러 `Task: 099-T6`·`Co-Authored-By: Codex`, agent_scope `88e9e7a..7f6d40d` rc=0. `.agent-reports/099-T6.md`는 `.gitignore`로 무시된다. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 테스트는 공개 API(`add_progress`·`add_terminal`·`run_once`·`snapshot`·`events`)만 쓰고 SQL로 행을 고치지 않는다. `done`·`partial`·`failed`·`no-hook`은 진행 1 → 패스 → 진행 2 → 패스 → 종료 → 패스이고, 패스마다 `DELIVERED`·`pending`·`run_id=r1`·`next_attempt_ms=None`·`attempts=0`과 진행 지표(value·step·timestamp=created_ms)를 본다. 전체 요청이 `get-by-name, search, create, log-batch×2, log-batch(100)/(50·태그3·지표3), update, set-tag`이고 훅은 요청 인덱스로 종료 묶음 2 뒤·`update` 앞 1번, 인자 `(key, MlflowRun(r1, 123, mlflow-artifacts:/1/r1/artifacts))`. 상태 `FINISHED`/`FINISHED`/`FAILED`, 종료 지표 timestamp=end_time, 행 `finalized`·리스 해제, 뒤 패스 `IDLE`.
    `coalesced`는 진행 1·3 → 패스에서 진행 `log-batch` 1개(3)·`[superseded, sent]`, 진행 5·종료 → 패스에서 종료 묶음 2개뿐·진행 5 `superseded`. `payload-invalid`는 `STOPPED`·`payload_invalid`·`BatchLimitError`, 요청은 식별 3개뿐, 종료 `pending`.
    재전송: 가짜가 `handler`(기록+주입)와 `apply`(반영, `applied` 기록)로 나뉘어 요청 수와 성공 수를 따로 센다. 실패 지점 4개 모두 첫 패스 `RETRY_SCHEDULED`·`attempts=1`·`+30000ms`·`last_error`(HTTP는 `str(TrackingTransportError(op, TRANSIENT))`, 훅은 `unexpected RuntimeError`), `advance` 뒤 `FINALIZED`·`attempts=0`. 묶음 2 성공·훅·`update`·`set-tag` 요청/성공 수가 계약 표와 같다(`set-tag` 실패면 `update` 2/2, `set-tag` 2/1). Run 1개·`create`·`search` 1번·진행 `log-batch` 1번, 최종 상태·end_time·파라미터 150개·태그 전체가 같고 지표 이력은 `[진행] + 종료 지표 × 묶음 2 성공 수`(이력 일치라 서로 다른 지표 집합도 같다).
  - 남는 위험(수용): 패스별 `renew` 호출 수는 단언하지 않는다(코드 확인으로 대신함). `_deliver`의 진행 경로는 `pending_events`가 진행 1건뿐인 모양이라 루프가 여러 진행을 도는 경우는 생기지 않는다. `assert run_id`·`artifact_uri`는 `-O`에서 빠지지만 식별 뒤 언제나 값이 있다.
  - T7 준비: `recorder.py`는 outbox만 쓰고 `sender`·`rest`에 의존하지 않으므로 T6 결과와 독립이다. 막는 것은 없다.

### T7 앱 입구 기록기는 꺼짐·고장에서 예외 없이 물러나고 원문을 남기지 않는다
- 담당: Codex
- AC: AC-11, AC-12
- 테스트: integration — tests/test_tracking_recorder.py::test_recorder_is_absent_when_disabled_and_never_raises, tests/test_tracking_recorder.py::test_recorder_keeps_only_anonymous_values
- 수정 파일: src/setlister/tracking/recorder.py
- 메모:
  - contract.md 7절 그대로: `OutboxRecorder` 세 메서드, `open_recorder`, 시각 → ms 변환, 로그 문구. `recorder.py`는 `httpx`·`rest`·`sender`를 import하지 않는다.
  - `TrackingConfig`는 089 `TrackingConfig(uri="http://mlflow:5000", experiment="TrackSync/service-analysis-dev", salt=b"s" * 32, timeout_seconds=5.0, git_sha=None)`로 직접 만든다(환경변수 읽기 없음).
  - `test_recorder_is_absent_when_disabled_and_never_raises`: `open_recorder(None, path)` → `None`이고 `path`·`-wal`·`-shm`이 없다. 없는 디렉터리 경로 → `None`과 경고 로그 1줄(`OutboxError`).
    정상 → 시작 `True`, 진행 2 `True`, 진행 2 다시 `True`(DUPLICATE), 진행 1 `False`(STALE), 종료 `True`, 다른 결과 종료 `False`(CONFLICT), 미등록 분석 종료 `True`(재조정 경로).
    잠금: 다른 `sqlite3` 연결이 `BEGIN IMMEDIATE`로 쓰기 잠금을 쥔 동안 `busy_timeout_seconds=0.2` 엔진의 기록기 세 메서드가 모두 `False`, 각각 `time.monotonic()` 1.5초 안,
    예외 없음, 로그 `"tracking recorder analysis_started skipped: OperationalError"` 형식. salt 31바이트 기록기 → `False`(`AnalysisKeyError`). 금지 태그 → `False`(`OutboxPayloadError`).
    `recorder.py`의 `ast` import 목록에 `httpx`·`setlister.tracking.rest`·`setlister.tracking.sender`가 없다.
  - `test_recorder_keeps_only_anonymous_values`: id `987654321`, `created_at=datetime(2031, 7, 9, 8, 7, 6, 543210)`, salt `b"q" * 32`로 시작·진행·종료를 기록하고,
    outbox로 행을 잡아 `record_failure(TRANSIENT, str(TrackingTransportError(Operation.CREATE_RUN, FailureKind.UNKNOWN_OUTCOME, 503)))`까지 남긴다.
    `sqlite3`로 두 테이블의 모든 행을 문자열로 이어 붙인 값과 `caplog.text`에 `"987654321"`, `"2031-07-09"`, `"qqqq"`, `"mlflow:5000"`이 없고, 분석 키(`analysis_key(...)` 계산값)와 `"analysis-"`는 있다.
    naive와 같은 순간의 `+09:00` aware `created_at`은 같은 키, `started_at` 변환은 `(dt - epoch) // 1ms` 값과 같다.
- 커밋: feat(tracking): record analysis events without blocking the analysis
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`ce1044d`; Codex 보고: RED 2 failed(기록기 모듈 없음), GREEN 2 passed, 전체 1409 passed·100%. Claude 독립 검토 통과: `tests/test_tracking_recorder.py` 2 passed·recorder.py 라인·브랜치 100%(55문·2분기), 변경 파일 recorder.py·test_tracking_recorder.py 2개, 트레일러 `Task: 099-T7`·`Co-Authored-By: Codex`, agent_scope `8a1acd4..ce1044d` rc=0. `.agent-reports/099-T7.md`는 `.gitignore`로 무시된다. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 세 메서드·`open_recorder` 시그니처가 계약 7절과 같다. 키는 `analysis_key(salt, source_id, created_at)`, `run_name=analysis-{key[:8]}`, 시각 → ms는 naive면 `replace(tzinfo=UTC)`·aware면 `astimezone(UTC)` 뒤 epoch 차의 정수 나눗셈(`timestamp()` 없음),
    `now_ms`는 started·progress·finished 각각 `started_at`·`at`·`ended_at`. `ADDED`·`DUPLICATE`만 `True`. 세 메서드가 키 계산·모델 생성·outbox 호출 전체를 `except Exception`으로 감싸 `False`와
    경고 1줄 `tracking recorder <메서드> skipped: <클래스 이름>`만 남긴다(메시지·키·id·시각 없음, `exc_info` 없음). `open_recorder(None)`은 파일을 만들지 않고, 엔진·스키마 실패는 `OutboxError`·`SQLAlchemyError`·`OSError`만 잡아 `None`.
    import는 표준 라이브러리·SQLAlchemy 예외·`config`·`keys`·`outbox`뿐이고 `httpx`·`rest`·`sender`가 없다(테스트 `ast` 확인). 잠금 시 세 메서드가 `busy_timeout=0.2` 안에서 `OperationalError`로 `False`(각 1.5초 안).
    개인정보: 두 테이블 전체 행·로그에 id·`2031-07-09`·salt·URI가 없고 키·`analysis-`·`last_error` 고정 문구만 있다. 금지 태그 거절 경고에도 원문이 없다. aware `+09:00` `created_at`이 naive와 같은 키를 만든다.
  - 남는 위험(수용): AC-11의 "outbox가 망가짐"은 잠금·잘못된 salt·금지 태그로만 확인하고 손상 파일은 따로 만들지 않았다(같은 `except Exception` 경로). `open_recorder`가 `ensure_outbox_schema` 실패 때 만든 엔진을 `dispose()`하지 않는다(풀 연결 정리는 GC에 맡김, 계약이 정하지 않음).
    없는 디렉터리 경로 뒤에 그 디렉터리가 생기지 않았음은 다시 단언하지 않지만 T1 `make_outbox_engine`이 이미 확인한다.
  - T8 준비: 기록기 공개 API가 계약대로여서 T8 재시작 테스트가 기록기로 사건을 넣을 수 있다. 막는 것은 없다.

### T8 재시작·장애·동시 전송 뒤에도 Run 하나로 끝난다
- 담당: Codex
- AC: AC-13
- 테스트: integration — tests/test_tracking_sender.py::test_drain_recovers_after_restart_with_a_single_run, tests/test_tracking_sender.py::test_concurrent_senders_create_one_run
- 수정 파일: src/setlister/tracking/sender.py
- 메모:
  - contract.md 6절 `drain` 그대로. 재시작은 **같은 파일에 새 엔진·새 `TrackingOutbox`·새 `OutboxSender`(새 소유자 토큰)** 를 만드는 것으로 흉내 낸다. 이전 엔진은 `dispose()`.
  - `test_drain_recovers_after_restart_with_a_single_run`: 기록기(T7)로 시작·진행·종료를 넣는다. 가짜가 모든 요청에 `ConnectError` → `drain(limit=5)`이 `[RETRY_SCHEDULED, IDLE]`.
    재시작 + 가짜 정상 + 시계를 백오프 뒤로 → `drain` 결과에 `FINALIZED`, 가짜 Run 1개·`FINISHED`·`finalized` 태그 1개.
    죽은 소유자: 이전 전송자가 `claim_next`만 하고 사라진 행을 새 전송자가 `drain` → 리스 만료 전 `[IDLE]`·요청 0개, 만료 뒤(`+120001ms`) 처리.
    `drain(limit=0)`·`drain(limit=True)` → `ValueError`(문구). 행 3개면 `drain(limit=2)`는 결과 2개로 멈춘다.
  - `test_concurrent_senders_create_one_run`: 등록 1건, 엔진·전송자 2개(같은 가짜, 같은 시계 값)를 스레드 2개로 `Barrier` 뒤 동시에 `run_once` → 결과 집합 `{DELIVERED, IDLE}`, 가짜의 생성 요청 1개.
    종료까지 넣은 뒤 두 전송자가 번갈아 `drain` → Run 1개, `update` 성공 1번.
- 커밋: feat(tracking): drain the outbox across restarts with a single run
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`202f755`; Codex 보고: RED 2 failed(`drain` 없음 AttributeError), GREEN 2 passed, 전체 1411 passed·100%. Claude 독립 검토 통과: `tests/test_tracking_sender.py` 30 passed·sender.py 라인·브랜치 100%(135문·34분기), T8 테스트 2개 15회 반복 모두 통과, 변경 파일 sender.py·test_tracking_sender.py 2개, 트레일러 `Task: 099-T8`·`Co-Authored-By: Codex`, agent_scope `fb155e6..202f755` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: `drain(*, limit)`이 계약 6절과 같다(`bool`·1 미만 → `ValueError("limit must be a positive integer")`, `run_once` 최대 `limit`번, `IDLE`에서만 멈춤, 결과 목록 반환). 재시작은 같은 파일에 새 엔진·새 `TrackingOutbox`·`owner=None`(새 토큰) 새 전송자이고 이전 엔진은 `_open_box` 종료 때 `dispose()`.
    오프라인(모든 요청 `ConnectError`)에서 기록기로 넣은 시작·진행·종료가 `[RETRY_SCHEDULED, IDLE]`, `backoff_seconds(1)` 뒤 재시작 → `[FINALIZED, IDLE]`·Run 1개 `FINISHED`·`update`·`set-tag` 성공 각 1번.
    죽은 소유자(`claim_next`만 하고 엔진 폐기)는 만료 전 `[IDLE]`·요청 0개, `+120001ms` 뒤 `DELIVERED`. 행 3개에 `drain(limit=2)` → 결과 2개, 다음 `[DELIVERED, IDLE]`.
    동시성은 엔진 2개·같은 가짜·같은 시계로 `Barrier` 뒤 `run_once` → `{DELIVERED, IDLE}`·생성 요청 1번, `join(timeout=10)` 뒤 살아 있는 스레드 없음. 종료 뒤 번갈아 `drain(limit=1)` → `FINALIZED`·`IDLE`, Run 1개·`update` 성공 1번.
  - 남는 위험(수용): 음수 `limit`은 따로 단언하지 않는다(`< 1` 같은 분기). 동시성 결과는 리스트 길이 대신 집합으로 비교하지만 결과가 둘 다 `DELIVERED`면 집합이 달라 실패하므로 이중 생성을 놓치지 않는다. 실제 프로세스 2개는 흉내만 낸다(스레드·엔진 2개, 계약 공통 규칙대로).

## 최종 검증

- 2026-12-23 spec-verify(`353fd7c..9a27c49`): T1~T8 모두 체크됨. 백엔드 고정 게이트 통과 — ruff·format·mypy, unit 1019 passed, integration 399 passed, 기본 1411 passed·100%,
  격리 E2E 7 passed·1 skipped(PANNs 체크포인트 없음). AC-1~13의 16개 테스트 함수(파라미터 포함 72건)가 모두 PASSED. 결과 표는 spec.md "검증 기록".
