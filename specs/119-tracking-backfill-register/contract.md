# 119 계약

1~5절은 T1·T2·T3의 기준이다. **확정**(2026-12-24 총괄: D1~D8 + C2 경로 분리, D9 = 지정 키만 전송). 바뀌면 이 문서를 먼저 고친다. 값·이름·문구·시그니처는 구현에서 그대로 복사한다.
여기 적지 않은 089·094·099·102·104·105·106·110·113·114·115·116 계약은 **바뀌지 않는다.** 113 계약은 아래 두 곳만 넓힌다: 3.1절 `BackfillRefusal`(이유 넷 추가), 1절 `backfill.py` import 집합(4절). 099 계약은 2.0절의 선택 키워드 하나만 넓힌다(기본 동작 무변경).

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox.py` (기존 099) | `claim_next`에 선택 키워드 `analysis_key`(2.0절)만 | T1 |
| `src/setlister/tracking/sender.py` (기존 099) | `run_once`·`drain`에 선택 키워드 `analysis_key`(2.0절)만 | T1 |
| `tests/test_tracking_sender.py` (기존 099) | 2.0절 테스트 하나 덧붙임(기존 테스트 무수정) | T1 |
| `src/setlister/pipeline/backfill_plan.py` (기존 113) | `BackfillRefusal`에 이유 넷 추가(2.1절)만 | T2 |
| `src/setlister/pipeline/backfill_register.py` (새) | 2.1~2.3절 | T2 |
| `src/setlister/pipeline/backfill.py` (기존 113) | 4절 — 인자·분기·종료 코드·`transport` | T3 |
| `tests/backfill_fixtures.py` (기존 113 도우미) | 5.1절 덧붙임만(기존 이름 무수정). T3는 상수 `REGISTER_IMPORTERS` 값 하나만 | T2·T3 |
| `tests/test_backfill_register.py` (새, `pytest.mark.integration` — 임시 outbox 파일·가짜 MLflow) | 2.1~2.3·3절, 5.2절 | T2 |
| `tests/test_backfill_register_cli.py` (새, `pytest.mark.integration` — 임시 파일 DB) | 4절, 5.3절 | T3 |
| `tests/test_backfill_cli.py` (기존 113) | `test_cli_module_imports_and_dependency_direction`의 기대 집합에 4절 새 import 여섯 이름만 | T3 |

- `backfill_register.py`가 import하는 것(정확히 이 집합):
  `enum`(`StrEnum`), `sqlite3`, `collections.abc`(`Callable`), `pathlib`(`Path`), `pydantic`(`BaseModel`·`ConfigDict`), `sqlalchemy.exc`(`SQLAlchemyError`),
  `setlister.pipeline.analysis_snapshot`(`AnalysisSnapshot`), `setlister.pipeline.backfill_plan`(`ArtifactStatus`·`BackfillRefusal`·`BackfillRefused`·`RunPlan`·`backfill_plan`),
  `setlister.tracking.artifacts`(`canonical_json`), `setlister.tracking.outbox`(`EnqueueResult`·`OutboxError`·`OutboxPayloadError`·`RowState`·`StopReason`·`TrackingOutbox`·`ensure_outbox_schema`·`make_outbox_engine`),
  `setlister.tracking.outbox_inspect`(`OutboxUnavailableError`·`open_outbox_read_only`), `setlister.tracking.rest`(`MlflowRestClient`·`TrackingTransportError`),
  `setlister.tracking.sender`(`OutboxSender`), `setlister.tracking.spool`(`ArtifactSpoolError`·`encode_artifact_facts`), `setlister.tracking.uploader`(`SpoolArtifactUploader`).
- **그 밖은 import하지 않는다.** 특히 `httpx`·`socket`·`logging`·`os`·`time`·`setlister.api`·`setlister.ingest`·`setlister.db.database`, `setlister.tracking`의 `recorder`·`lifecycle`·`outbox_requeue`, `setlister.pipeline.live_facts`·`live_tracking`.
- **부르지 않는 것**(T2 `ast` 테스트): 속성 호출 `finalize`·`stop`·`requeue`·`record_failure`·`release`·`claim_next`·`update_run`·`set_tag` — 이 모듈에서 0건(행 상태 변경은 `OutboxSender` 안에서만).
- **의존 방향**: `src/setlister/{api,ingest,db,tracking,segmentation,recognition}/**`은 `backfill_register`를 import하지 않는다. `src/`에서 `backfill_register`를 import하는 곳은 `pipeline/backfill.py` 하나다.
- 시계·환경 변수·로그를 직접 쓰지 않는다(시계는 인자 `now_ms`·`clock_ms`). 파일 쓰기는 소급 outbox(099 엔진)뿐이고 앱 outbox는 114로 읽기만 한다. `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `pragma: no cover` 금지. 새 의존성·락파일 변경 없음.

## 2. 등록 (T1·T2)

### 2.0 099 선택 키 필터 (T1, D9)

`tracking/outbox.py`·`tracking/sender.py`에서 바뀌는 것은 아래 시그니처의 키워드 하나뿐이다. 다른 메서드·SQL·상수·예외·로그는 그대로다.

```python
# TrackingOutbox
def claim_next(self, owner: str, *, now_ms: int, analysis_key: str | None = None) -> Claim | None: ...


# OutboxSender
def run_once(self, *, analysis_key: str | None = None) -> PassResult: ...
def drain(self, *, limit: int, analysis_key: str | None = None) -> list[PassResult]: ...
```

- `claim_next`: 기존 선택 조건 넷(`state == PENDING`, `next_attempt_ms` 있음·`<= now_ms`, 임대 없음 또는 만료)과 정렬·`limit(1)`·임대 갱신이 그대로다. `analysis_key is not None`이면 조건에 `_RUNS.c.analysis_key == analysis_key` **하나만** 더한다. 키 형식 검사·새 예외 없음(없는 키는 `None`).
- `run_once`: `claim_next(self._owner, now_ms=self._clock_ms(), analysis_key=analysis_key)`. 그 밖은 그대로.
- `drain`: `limit` 검사·`IDLE`에서 멈춤 그대로, 매 회 `self.run_once(analysis_key=analysis_key)`.
- 기본값 `None`은 지금과 같은 SQL·순서다 — 기존 호출(`lifecycle` 스레드 `run_once()`, 099·106·116 테스트)은 무수정 통과한다. 재시도 일정·백오프·멈춤·임대(`LEASE_SECONDS`·`renew`·`LeaseLostError`) 의미는 키를 줘도 같다.

### 2.1 거절 이유 추가 (`backfill_plan.py`, T2)

`BackfillRefusal`의 기존 멤버 뒤에 순서대로 덧붙인다(기존 값 무수정):

```python
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    ARTIFACTS_UNAVAILABLE = "artifacts_unavailable"
    LIVE_RUN_EXISTS = "live_run_exists"
    TRACKING_UNREACHABLE = "tracking_unreachable"
```

`render_refusal`은 그대로 쓴다(키 셋 `{report_schema, status, reason}`).

### 2.2 이름

```python
BACKFILL_OUTBOX_FILENAME = "backfill-outbox.db"
REGISTER_DRAIN_LIMIT = 20
REGISTER_REPORT_SCHEMA = "1"
_LIVE_ROW_SQL = "SELECT count(*) FROM tracking_outbox_runs WHERE analysis_key = ?"


class RegisterStatus(StrEnum):
    REGISTERED = "registered"  # 행 finalized: Run·종료 기록·artifact 업로드 완료
    EXISTS = "exists"  # 첫 등록 전 MLflow에 같은 키 Run이 있음 -- outbox에 쓰지 않음
    QUEUED = "queued"  # 행 pending: 099 재시도 일정 -- 재실행이 이어 보냄
    STOPPED = "stopped"  # 행 stopped: 보존(C2) -- 114 조회, 115 requeue 뒤 재실행


class RegisterReport(BaseModel):
    """What one --register run did to one analysis -- no ids, paths, salts or error text."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    status: RegisterStatus
    analysis_key: str
    enqueue: EnqueueResult | None  # added | duplicate | conflict; EXISTS면 None
    run_id: str | None
    stop_reason: StopReason | None
    timestamps: dict[str, str]


def register_backfill(
    snapshot: AnalysisSnapshot,
    *,
    analysis_key: str,
    now_ms: int,
    live_outbox: Path,
    source_database: Path,
    client: MlflowRestClient,
    experiment: str,
    clock_ms: Callable[[], int],
) -> RegisterReport: ...


def render_registration(report: RegisterReport) -> bytes: ...
```

### 2.3 `register_backfill` 규칙 (순서대로)

1. **경로·분리(C2).** 쓰기로 여는 어떤 일(3의 `make_outbox_engine`)보다 먼저, 파일을 만들거나 바꾸지 않고:
   1. `resolved = live_outbox.resolve(strict=True)`, `source = source_database.resolve(strict=True)` — `OSError`·`ValueError` → `OUTBOX_UNAVAILABLE`.
   2. `backfill_path = resolved.parent / BACKFILL_OUTBOX_FILENAME`.
   3. 아래 중 하나면 `OUTBOX_UNAVAILABLE`:
      `backfill_path.is_symlink()`(대상이 무엇이든, 끊긴 링크 포함) ·
      `backfill_path in (resolved, source)` ·
      `backfill_path.exists() and any(backfill_path.samefile(p) for p in (resolved, source))`(하드 링크).
   1~3은 한 `try`(`OSError`·`ValueError` → `OUTBOX_UNAVAILABLE`)에 두고 3은 한 `if` 식으로 둔다(새 분기 최소). 검사와 열기 사이 경합은 운영자 단독 CLI라 따로 막지 않는다.
2. **실시간 행(D2 로컬).** `db = open_outbox_read_only(resolved)`(114; `OutboxUnavailableError` → `OUTBOX_UNAVAILABLE`). `db.execute(_LIVE_ROW_SQL, (analysis_key,)).fetchone()[0]`; `sqlite3.Error` → `OUTBOX_UNAVAILABLE`. `db`는 `finally`에서 닫는다. 개수 > 0 → `LIVE_RUN_EXISTS`.
   — 여기까지 소급 outbox 파일을 만들지 않고 네트워크를 쓰지 않는다.
3. **소급 outbox(D1).** `engine = make_outbox_engine(backfill_path)`, `ensure_outbox_schema(engine)`, `outbox = TrackingOutbox(engine)`. `OutboxError`·`SQLAlchemyError`·`OSError` → `engine`이 있으면 `dispose` 뒤 `OUTBOX_UNAVAILABLE`. 4~8은 `try/finally: engine.dispose()`.
   4~8의 outbox 호출(`snapshot`·`add_terminal`)에서 난 `OutboxPayloadError`는 그대로 낸다(코드 결함 — 113 AC-1이 유효성을 보장). 그 밖의 `OutboxError`·`SQLAlchemyError` → `OUTBOX_UNAVAILABLE`.
4. **등록 시각(D3).** `stored = outbox.snapshot(analysis_key)`. `registered_ms = stored.created_ms if stored is not None else now_ms`.
5. **계획(113 그대로).** `plan = backfill_plan(snapshot, analysis_key=analysis_key, registered_ms=registered_ms)`. `BackfillRefused`는 그대로 낸다.
6. **첫 등록(`stored is None`).**
   1. `plan.artifact_status is not ArtifactStatus.READY` 또는 `plan.artifacts is None` → `ARTIFACTS_UNAVAILABLE`(D4).
   2. `spool = encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)`. `ArtifactSpoolError` → `ARTIFACTS_UNAVAILABLE`.
   3. 사전 검색(D2 원격·D5): `experiment_id = client.get_or_create_experiment(experiment)`, `runs = client.find_runs(experiment_id, analysis_key)`. `TrackingTransportError` → `TRACKING_UNREACHABLE`.
      `runs`가 비어 있지 않으면 `RegisterReport(status=EXISTS, analysis_key=…, enqueue=None, run_id=runs[0].run_id, stop_reason=None, timestamps=_timestamps(plan))`를 반환한다 — outbox에 행을 쓰지 않는다.
   4. `enqueue = outbox.add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=spool)` (여는 행·종료 사건·스풀 한 트랜잭션, 105).
7. **재실행(`stored is not None`).** `enqueue = outbox.add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=None)` — 종료 사건이 이미 있으므로 `DUPLICATE`(같은 본문) 또는 `CONFLICT`(첫 기록 유지)이고 아무것도 쓰지 않는다. 사전 검색·artifact 검사를 하지 않는다.
8. **전송(099·106, D9).** `row = outbox.snapshot(analysis_key)`. `row.state == RowState.PENDING`이면
   `OutboxSender(outbox, client, experiment=experiment, clock_ms=clock_ms, upload_artifacts=SpoolArtifactUploader(outbox, client)).drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=analysis_key)` 뒤 `row = outbox.snapshot(analysis_key)`.
   `finalized`·`stopped` 행은 보내지 않는다(네트워크 0, D6). 소급 outbox의 다른 키 행은 기한이 됐어도 잡지 않는다(2.0절, D9).
9. **보고.** `status` = `{FINALIZED: REGISTERED, PENDING: QUEUED, STOPPED: STOPPED}[row.state]`, `run_id = row.run_id`, `stop_reason = StopReason(row.stop_reason) if row.stop_reason is not None else None`, `enqueue`, `timestamps = _timestamps(plan)`.

`_timestamps(plan)` = 113 3.3절과 같은 네 값:
`{"analysis_created_at": plan.opening.tags["tracksync.analysis_created_at"], "analysis_terminal_at": plan.terminal.record.tags["tracksync.analysis_terminal_at"], "as_of": plan.terminal.record.tags["tracks.as_of"], "registered_at": plan.opening.tags["tracksync.registered_at"]}`.

- 보장: 소급 outbox의 모든 행은 `run_kind=backfill`이고 업로더 단 송신기만 비우며, 한 실행은 지정한 키 행만 잡는다. 새 모듈은 행을 지우거나 끝내거나 되살리지 않는다(C2).
- 동시 실행(같은 키 둘): 099 `BEGIN IMMEDIATE`가 `add_terminal`을 직렬화한다 — 둘째는 `DUPLICATE`/`CONFLICT`, 전송은 임대(lease)로 한 번. 따로 막지 않는다.
- 사전 검색과 송신기 검색 사이에 다른 쪽이 같은 키 Run을 만들 수 있는 짧은 경합은 099 동작(가장 이른 Run에 붙음)으로 남는다. 로컬 실시간 행은 2에서 막힌다.

## 3. 출력 (T2)

### 3.1 등록 보고

`render_registration(report)` = `canonical_json(값)`(104, 정렬 키·들여쓰기 2·ASCII·끝 줄바꿈). 키는 **정확히**:

```text
{
  "analysis_key": "<32 hex>",
  "dry_run": false,
  "enqueue": "added" | "duplicate" | "conflict" | null,
  "report_schema": "1",
  "run_id": "<MLflow run id>" | null,
  "status": "registered" | "exists" | "queued" | "stopped",
  "stop_reason": "<099 StopReason 값>" | null,
  "timestamps": {"analysis_created_at", "analysis_terminal_at", "as_of", "registered_at"}
}
```

- 넣지 않는 것: `source_id`, 앱 DB·outbox 경로, salt, 추적 URI, 실험 이름·id, `artifact_uri`, `last_error`, 예외 문구, 태그·기록 본문, artifact 내용.
- 거절은 113 `render_refusal(reason)` 그대로(새 이유 넷 포함).

## 4. CLI (T3, `backfill.py`)

```text
python -m setlister.pipeline.backfill --source-id 1 --database /srv/tracksync/setlister.db --register --outbox /srv/tracksync/tracking/outbox.db
```

- import 추가(정확히 여섯 이름): `httpx`, `setlister.tracking.rest`(`MlflowRestClient`·`build_http_client`), `setlister.pipeline.backfill_register`(`RegisterStatus`·`register_backfill`·`render_registration`).
  (113 계약 1절의 `httpx`·`setlister.tracking.rest` 금지를 이 여섯 이름만큼 푼다. 그 밖의 113 금지는 그대로.)
- `main` 시그니처에 키워드 하나: `transport: httpx.BaseTransport | None = None`(시험용 이음매, 기본은 실제 전송).
- 인자 추가: `--register`(플래그), `--outbox`(문자열, 기본 `None`). `add_help=False`·`allow_abbrev=False` 그대로.

```python
EXIT_CODES 추가:
    BackfillRefusal.OUTBOX_UNAVAILABLE: 6,
    BackfillRefusal.ARTIFACTS_UNAVAILABLE: 9,
    BackfillRefusal.LIVE_RUN_EXISTS: 11,
    BackfillRefusal.TRACKING_UNREACHABLE: 14,

REGISTER_EXIT_CODES: dict[RegisterStatus, int] = {
    RegisterStatus.REGISTERED: 0,
    RegisterStatus.EXISTS: 0,
    RegisterStatus.QUEUED: 12,
    RegisterStatus.STOPPED: 13,
}
```

`main` 규칙(113 5절의 단계 번호에 맞춤, 바뀐 곳만):

1. 113 1단계 검사에 더해, 아래는 모두 `USAGE`(64)이고 환경·설정·DB·시계를 건드리지 않는다:
   `--register`와 `--dry-run`을 함께 줌 · `--outbox`가 있는데 `--register`가 없음 · `--register`가 있는데 `--outbox`가 없음 · `--outbox`가 `sqlite:`·`file:`로 시작하거나 `://`를 담음.
2. `--dry-run`도 `--register`도 없으면 113 그대로 `REGISTRATION_NOT_ENABLED`(10).
3~7. 113 그대로(설정 → 읽기 전용 열기 → `registered_ms` 한 번 → 스냅샷·세션 닫기 → 키). 시계 함수는 `clock = now_ms if now_ms is not None else (기본: time.time_ns() // 1_000_000)` 하나로 정하고 `registered_ms = clock()`.
8. `--dry-run`: 113 8·9단계 그대로(바이트 같음). HTTP 클라이언트를 만들지 않는다.
   `--register`: `http = build_http_client(config.timeout_seconds, transport)`, `try:` `report = register_backfill(snapshot, analysis_key=key, now_ms=registered_ms, live_outbox=Path(outbox), source_database=Path(database), client=MlflowRestClient(config.uri, http), experiment=config.experiment, clock_ms=clock)` `finally: http.close()`.
   `stdout.write(render_registration(report).decode("ascii"))`, `REGISTER_EXIT_CODES[report.status]` 반환. `BackfillRefused`는 113처럼 `render_refusal`·`EXIT_CODES`.

- 4~8은 113대로 `try/finally: engine.dispose()`(앱 DB 엔진). 출력은 stdout JSON 하나, stderr 없음.

## 5. 테스트 입력과 기대값

합성 값만. 실제 DB·outbox·`data/`·`.env`·네트워크·포트·서브프로세스·`time.sleep` 없음. 송신기 스레드 없음(`drain`만, 2.3절 8).

### 5.0 099 키 필터 (T1, `tests/test_tracking_sender.py`)

| 테스트 | 입력 | 기대 |
|---|---|---|
| `test_drain_for_one_key_leaves_other_due_rows` | 이 파일의 기존 `setup`(임시 outbox·가짜 MLflow)에 종료 사건까지 있는 행 둘 A·B, A가 더 이른 `next_attempt_ms`. ① `drain(limit=20, analysis_key=B)` ② 다시 키 없이 `drain(limit=20)` | ① B만 `finalized`, A의 행(`state`·`attempts`·`next_attempt_ms`·`lease_owner`·`run_id`)·사건이 ① 전과 같고 MLflow 요청에 A 키·A Run이 없음, 없는 키(`"f" * 32`)로 `drain`하면 `[IDLE]`. ② A가 `finalized`(기본 경로 그대로) |

가짜 MLflow는 `tracking_upload_fixtures.ArtifactMlflow`(`handler`·`labels`·`requests`·`store`·`fail_next`)와 `recording_client`, 시계는 `FakeClock`(`now` 직접 조정). 테스트 파일 사이 import 금지 — 도우미는 `backfill_fixtures`를 거친다.

### 5.1 도우미 덧붙임 (`tests/backfill_fixtures.py`, T2)

- 재수출: `ArtifactMlflow`·`FakeClock`·`EXPERIMENT`·`recording_client`(`tracking_upload_fixtures`), `outbox_at`(`tracking_spool_fixtures`).
- `app_outbox(tmp_path) -> Path`: `tmp_path / "tracking" / "outbox.db"`를 `outbox_at`으로 만들고(폴더 생성 포함) 엔진 `dispose`. 빈 앱 outbox.
- `add_live_row(path, key)`: 그 앱 outbox에 `RunOpening(analysis_key=key, run_kind=RunKind.LIVE, run_name=f"analysis-{key[:8]}", start_time_ms=T0, tags={})`를 `register(now_ms=T0)` 뒤 `dispose`.
- `backfill_rows(path) -> dict[str, list[tuple[object, ...]]]`: 소급 outbox 파일의 세 표 행(없는 파일이면 `{}`), 읽기 전용 `sqlite3`.
- `s1_key(sid) -> str`: `analysis_key(SALT.encode(), sid, CREATED)`. `OTHER = "0" * 31 + "1"`(D9 테스트의 다른 분석 키).
- `source_db(tmp_path) -> Path`: `tmp_path / "app" / "setlister.db"`에 아무 바이트(합성)를 쓴 파일 — `register_backfill`의 `source_database` 인자용(T2는 내용 읽지 않음; 스냅샷은 in-memory).

### 5.2 등록 (T2, `tests/test_backfill_register.py`)

`fail_next["X"] = [N]`은 `fail_next["X"] = [lambda r: httpx.Response(N)]`(본문이 있으면 `json=`)의 줄임이다. 표 밖 상수: `REGISTER_IMPORTERS`(도우미, T2 `set()`, T3 `{"src/setlister/pipeline/backfill.py"}`).

공통: in-memory 110 `seed_s1` 스냅샷(`read_analysis_snapshot`), `key = s1_key(sid)`, `clock.now = REGISTERED_MS`, `register_backfill(s, analysis_key=key, now_ms=REGISTERED_MS, live_outbox=app_outbox(tmp_path), source_database=source_db(tmp_path), client=…, experiment=EXPERIMENT, clock_ms=clock.ms)`, `plan = backfill_plan(s, analysis_key=key, registered_ms=REGISTERED_MS)`.

| 테스트 | 입력 | 기대 |
|---|---|---|
| `test_register_uploads_the_backfill_run_once` | S1 | `status == REGISTERED`, `enqueue == ADDED`, 가짜 MLflow Run 1개 `start_time == T0`, `runs/create` 태그 == `plan.opening.tags` + `tracksync.analysis_key`, `log-batch` 본문의 파라미터·태그·지표 == `plan.terminal.record`(+ `tracksync.outcome`), PUT 11개 경로 순서 `manifest.json` 마지막·`store` 바이트 == `plan.bundle.files`, `runs/update` `end_time == T0+270000`·`FINISHED`, 소급 outbox 행 `finalized`·스풀 0행, `timestamps == {"analysis_created_at": "2026-01-01T00:00:00.000+00:00", "analysis_terminal_at": "2026-01-01T00:04:30.000+00:00", "as_of": "2026-01-31T00:00:00.000+00:00", "registered_at": "2026-01-31T00:00:00.000+00:00"}`, `tracksync.git_sha == "unknown"` |
| `test_register_sends_only_the_named_analysis` | 다른 분석 행을 먼저 남김: 같은 S1 스냅샷을 `analysis_key=OTHER`(`"0" * 31 + "1"`, 도우미 상수)로 등록하며 `fail_next["runs/log-batch"] = [503]` → `QUEUED`. 그 뒤 `clock.now`를 OTHER 행 `next_attempt_ms`보다 뒤로(기한 됨, S1 행보다 앞섬), `labels` 비움, `key`로 등록 | `key` 등록 `REGISTERED`. OTHER 행 `backfill_rows` 값(상태·`attempts`·`next_attempt_ms`·임대·사건·스풀)이 등록 전과 같음, 그 등록 중 요청 경로·본문에 OTHER·OTHER `run_id`가 없음(D9) |
| `test_second_registration_is_a_duplicate_without_network` | 위 뒤 `now_ms`·`clock.now`를 하루 뒤로 다시 | `enqueue == DUPLICATE`, `REGISTERED`, 같은 `run_id`, `timestamps` 첫 실행과 같음, 새 요청 0, 소급 outbox 바이트 표(`backfill_rows`) 같음 |
| `test_changed_facts_keep_the_first_record` | 첫 실행: `fail_next["runs/log-batch"] = [503]` → 다시: `clock.now += 60_000`, 스냅샷 `s.model_copy(update={"tracks": s.tracks[:-1]})` | 첫 `QUEUED`·`enqueue == ADDED`·`run_id` 있음. 둘째 `enqueue == CONFLICT`, 종료 사건 본문 == 첫 `plan.terminal`, `REGISTERED`, 마지막 `log-batch` 지표 == 첫 `plan.terminal.record`, `timestamps.registered_at` 첫 실행 값 |
| `test_stopped_rows_are_kept_and_retried_only_by_requeue` | `fail_next["runs/log-batch"] = [400 {"error_code": "INVALID_PARAMETER_VALUE"}]` → 재실행 → 115 `requeue_one(소급 outbox, key, now_ms=clock.now + 1)` → `clock.now += 2` 재실행 | 첫 `STOPPED`·`stop_reason == PERMANENT`. 재실행 `STOPPED`·`enqueue == DUPLICATE`·새 요청 0·스풀 1행·종료 사건 그대로. requeue 뒤 `REGISTERED`·PUT 11개 |
| `test_live_row_refuses_without_writing` | `add_live_row(app, key)` | `BackfillRefused(LIVE_RUN_EXISTS)`, `tmp_path/"tracking"/"backfill-outbox.db"` 없음, 요청 0, 앱 outbox 바이트 같음 |
| `test_existing_remote_run_is_reported_not_joined` | 가짜 MLflow에 `client.create_run(…, key, …)`로 Run 하나 미리, `labels` 비움 | `status == EXISTS`, `enqueue is None`, `run_id ==` 그 Run, `labels == ["experiments/get-by-name", "runs/search"]`, 소급 outbox 행 0 |
| `test_unready_artifacts_are_refused_before_writing` | (a) `s.model_copy(update={"loudness": (50, 101)})` (b) `encode_artifact_facts`를 `ArtifactSpoolError`로 monkeypatch | 둘 다 `ARTIFACTS_UNAVAILABLE`, 행 0, 요청 0 |
| `test_unreachable_tracking_writes_nothing` | `fail_next["experiments/get-by-name"] = [503]` | `TRACKING_UNREACHABLE`, 행 0, `runs/create` 없음 |
| `test_unusable_outbox_paths_are_refused` | 앱 outbox 경로: 없음 · 폴더 · 아무 바이트 파일 · 이름이 `backfill-outbox.db`인 정상 outbox · 없는 `source_database` | 모두 `OUTBOX_UNAVAILABLE`, 없는 경로·`backfill-outbox.db`가 새로 생기지 않음(넷째 경우 파일 바이트 같음), 요청 0 |
| `test_backfill_outbox_aliases_are_refused_before_writing` | `<앱 outbox 폴더>/backfill-outbox.db`를 (a) 앱 outbox의 하드 링크 (b) 원본 DB(`source_db`)의 하드 링크(같은 볼륨, `os.link`) (c) 앱 outbox로 가는 심볼릭 링크 (d) 원본 DB로 가는 심볼릭 링크 (e) 끊긴 심볼릭 링크; (f) 원본 DB 자체가 `<앱 outbox 폴더>/backfill-outbox.db`(정상 SQLite 파일) | 모두 `OUTBOX_UNAVAILABLE`, 앱 outbox·원본 DB 바이트 같음, 링크 대상 쪽 새 파일 없음, 요청 0. (c)~(e)는 링크를 만들 권한이 없으면(Windows `OSError`) 그 경우만 `pytest.skip` — (a)(b)(f)가 같은 줄을 덮어 커버리지는 그대로 |
| `test_registration_report_carries_no_private_values` | S1 등록 보고 | `json.loads(render_registration(r))` 키 셋 == 3.1절 8개, `json` 왕복 같은 바이트. 보고·소급 outbox 바이트·모든 요청 URL·본문에 `SECRET`·`SALT`·`PATH_TOKEN`·`str(tmp_path)`·`EXPERIMENT`(보고만)·`"source_id"` 없음 |
| `test_refusal_reasons_render_like_113` | 새 이유 넷 | `render_refusal(r)` == `{"reason": r.value, "report_schema": "1", "status": "refused"}` |
| `test_register_module_imports_and_dependency_direction` | `ast` | import 집합 == 1절, 금지 속성 호출 0, `drain` 호출에 `analysis_key` 키워드 있음, `src/` 역방향 importer는 `pipeline/backfill.py`만(T2 시점은 0 — 상수 `REGISTER_IMPORTERS`를 도우미에 두고 T3가 값만 바꿈) |

### 5.3 CLI (T3, `tests/test_backfill_register_cli.py`)

공통: 113 `file_db(tmp_path)`(S1·S2, `SPECIAL_NAME`), `app_outbox(tmp_path)`, `fake = ArtifactMlflow()`, `main([...], environ=TRACKING_ENV, now_ms=clock.ms, stdout=buf, transport=httpx.MockTransport(fake.handler))`, `block_network`, `monkeypatch.chdir(tmp_path / "cwd")`, `capsys` stderr 빔.

| 테스트 | 입력 | 기대 |
|---|---|---|
| `test_register_cli_prints_the_registration_and_keeps_the_app_db` | S1 `--register --outbox <앱 outbox>` | 0, 출력 == `render_registration(...)`의 `REGISTERED` 보고(같은 DB·같은 시계로 직접 부른 값과 바이트 같음), 앱 DB `fingerprint` 같음, `cwd/data` 없음, 출력에 `SECRET`·`SALT`·`PATH_TOKEN`·`"source_id"` 없음 |
| `test_register_cli_exit_codes` | `register_backfill`을 monkeypatch해 상태 넷을 돌려주거나 새 이유 넷을 냄, S2(3) | `REGISTERED`·`EXISTS` 0, `QUEUED` 12, `STOPPED` 13, `OUTBOX_UNAVAILABLE` 6, `ARTIFACTS_UNAVAILABLE` 9, `LIVE_RUN_EXISTS` 11, `TRACKING_UNREACHABLE` 14, S2 `classifier_undetermined` 3 — 출력 JSON 하나 |
| `test_register_usage_errors_touch_nothing` | `--register --dry-run --outbox X` · `--register`(outbox 없음) · `--dry-run --outbox X` · `--register --outbox sqlite:///x` · `file:x` · `http://x` — `environ=RaisingEnviron()`, `now_ms`가 부르면 실패, 없는 DB 경로 | 64, `usage`, 경로 생기지 않음 |
| `test_dry_run_is_unchanged_and_builds_no_client` | S1 `--dry-run`, `transport`가 부르면 `AssertionError` | 0, 출력 == 113 `render_dry_run(backfill_plan(...))`, transport 호출 0 |
| `test_register_default_transport_is_never_used_before_refusal` | `transport` 생략, 앱 outbox에 S1 키 실시간 행 | 11, `live_run_exists`, 네트워크 시도 0(`block_network`) — 기본 클라이언트 분기 커버 |
| (113) `test_backfill_cli.py::test_cli_module_imports_and_dependency_direction` | 기대 집합에 4절 여섯 이름 추가 | 통과 |

## 6. 선행 계약과의 관계

| 계약 | 119가 쓰는 것 | 변경 |
|---|---|---|
| 089 7절 | `--register`·`exists` 출력 | 총괄 문서 정리(113 C1·C2 + `--outbox`) |
| 094 `analysis_key` | 실시간과 같은 키 — D2 충돌 판정의 전제 | 없음 |
| 099 outbox·송신기 | `add_terminal`(멱등·충돌·한 트랜잭션), `snapshot`, `OutboxSender.drain`(검색 후 생성·재시도·멈춤) | `claim_next`·`run_once`·`drain` 선택 키워드 `analysis_key`(2.0절, 기본 동작 무변경) |
| 105 `encode_artifact_facts` | 스풀 | 없음 |
| 106 업로더·C2 | `SpoolArtifactUploader` 항상, 보존·수동 재시도만 | 없음 |
| 113 | `backfill_plan`·`render_refusal`·`open_read_only`·CLI | `BackfillRefusal` +4, `backfill.py` import +6·인자·종료 코드(4절). dry-run 바이트 무변경 |
| 114 | `open_outbox_read_only` | 없음 |
| 115 | `requeue_one`(소급 outbox 경로로 관리자가 실행) | 없음 |
| 116 | 앱 outbox = 실시간 행만, 업로더는 훅과 함께 | 없음 |
