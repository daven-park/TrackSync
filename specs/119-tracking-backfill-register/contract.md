# 119 계약

1~5절은 T1·T2·T3의 기준이다. **확정**(2026-12-24 총괄: D1~D8 + C2 경로 분리, D9 = 지정 키만 전송). D10(소급 전용 명시 재시도, 2.4절)은 T2 STOPPED 뒤 Claude 설계. 바뀌면 이 문서를 먼저 고친다. 값·이름·문구·시그니처는 구현에서 그대로 복사한다.
여기 적지 않은 089·094·099·102·104·105·106·110·113·114·115·116 계약은 **바뀌지 않는다.** 113 계약은 아래 두 곳만 넓힌다: 3.1절 `BackfillRefusal`(이유 다섯 추가), 1절 `backfill.py` import 집합(4절). 099 계약은 2.0절의 선택 키워드 하나만 넓힌다(기본 동작 무변경).
115 계약은 2.4절만 넓힌다: 상수 `BACKFILL_OUTBOX_FILENAME`, 거절 이유 `spool_mismatch`(종료 코드 16), 선택 키워드 `spool_sha256: str | None = None`. 기본값이면 115 가드·백업·CLI 동작과 기존 거절·종료 코드, 115 함수 사이 호출 인자 형태가 글자 그대로다(2.4절 호출 형태).
114·115 테스트는 `src/` 전역 import 금지 루프 네 곳에 `backfill_register.py`의 1절 두 `from` 줄만 정확히 허용한다(2.5절, 2026-12-24 코디네이터 결정). 그 밖의 114·115 테스트·도우미는 무수정이다.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox.py` (기존 099) | `claim_next`에 선택 키워드 `analysis_key`(2.0절)만 | T1 |
| `src/setlister/tracking/sender.py` (기존 099) | `run_once`·`drain`에 선택 키워드 `analysis_key`(2.0절)만 | T1 |
| `tests/test_tracking_sender.py` (기존 099) | 2.0절 테스트 하나 덧붙임(기존 테스트 무수정) | T1 |
| `src/setlister/tracking/outbox_requeue.py` (기존 115) | 2.4절 소급 스풀 조건만(기본 경로 무변경) | T2 |
| `src/setlister/pipeline/backfill_plan.py` (기존 113) | `BackfillRefusal`에 이유 다섯 추가(2.1절)만 | T2 |
| `src/setlister/pipeline/backfill_register.py` (새) | 2.1~2.3절 | T2 |
| `src/setlister/pipeline/backfill.py` (기존 113) | 4절 — 인자·분기·종료 코드·`transport` | T3 |
| `tests/backfill_fixtures.py` (기존 113 도우미) | 5.1절 덧붙임만(기존 이름 무수정). T3는 상수 `REGISTER_IMPORTERS` 값 하나만 | T2·T3 |
| `tests/test_outbox_inspect_open.py`·`tests/test_outbox_inspect_cli.py`·`tests/test_outbox_requeue_open.py`·`tests/test_outbox_requeue_cli.py` (기존 114·115) | 2.5절 — 각 import 방향 테스트의 `src/` 전역 금지 루프 하나만(정확한 허용 + `seen == planned`) | T2 |
| `tests/test_backfill_register.py` (새, `pytest.mark.integration` — 임시 outbox 파일·가짜 MLflow) | 2.1~2.4·3절, 5.2절 | T2 |
| `tests/test_backfill_register_cli.py` (새, `pytest.mark.integration` — 임시 파일 DB) | 4절, 5.3절 | T3 |
| `tests/test_backfill_cli.py` (기존 113) | `test_cli_module_imports_and_dependency_direction`의 기대 집합에 4절 새 import 여섯 이름만 | T3 |

- `backfill_register.py`가 import하는 것(정확히 이 집합):
  `enum`(`StrEnum`), `sqlite3`, `collections.abc`(`Callable`), `pathlib`(`Path`), `pydantic`(`BaseModel`·`ConfigDict`), `sqlalchemy.exc`(`SQLAlchemyError`),
  `setlister.pipeline.analysis_snapshot`(`AnalysisSnapshot`), `setlister.pipeline.backfill_plan`(`ArtifactStatus`·`BackfillRefusal`·`BackfillRefused`·`RunPlan`·`backfill_plan`),
  `setlister.tracking.artifacts`(`canonical_json`), `setlister.tracking.outbox`(`EnqueueResult`·`OutboxError`·`OutboxPayloadError`·`RowState`·`StopReason`·`TrackingOutbox`·`ensure_outbox_schema`·`make_outbox_engine`),
  `setlister.tracking.outbox_inspect`(`OutboxUnavailableError`·`open_outbox_read_only`), `setlister.tracking.outbox_requeue`(`BACKFILL_OUTBOX_FILENAME`·`RequeueRefused`·`requeue_one`), `setlister.tracking.rest`(`MlflowRestClient`·`TrackingTransportError`),
  `setlister.tracking.sender`(`OutboxSender`), `setlister.tracking.spool`(`ArtifactSpoolError`·`encode_artifact_facts`), `setlister.tracking.uploader`(`SpoolArtifactUploader`).
- **그 밖은 import하지 않는다.** 특히 `httpx`·`socket`·`logging`·`os`·`time`·`setlister.api`·`setlister.ingest`·`setlister.db.database`, `setlister.tracking`의 `recorder`·`lifecycle`, `setlister.pipeline.live_facts`·`live_tracking`.
- **부르지 않는 것**(T2 `ast` 테스트): 속성 호출 `finalize`·`stop`·`requeue`·`record_failure`·`release`·`claim_next`·`update_run`·`set_tag` — 이 모듈에서 0건(행 상태 변경은 `OutboxSender` 안에서, 그리고 명시 재시도의 115 `requeue_one` 한 곳에서만).
- **`requeue_one`**(T2 `ast` 테스트): 호출은 `_retry_stopped` 안 1건이고 키워드 `spool_sha256`이 있다. `_retry_stopped` 호출은 `register_backfill` 안 1건이고 조건 `retry_stopped`를 담은 `if` 본문 안이다.
- **의존 방향**: `src/setlister/{api,ingest,db,tracking,segmentation,recognition}/**`은 `backfill_register`를 import하지 않는다. `src/`에서 `backfill_register`를 import하는 곳은 `pipeline/backfill.py` 하나다.
  `src/`에서 114 `outbox_inspect`·115 `outbox_requeue`를 import하는 곳은 `pipeline/backfill_register.py`의 위 두 `from` 줄(이름 정확히 2개·3개, 별칭 없음, 절대 import)뿐이다 — 그 밖의 파일·그 밖의 형태는 계속 금지(2.5절).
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
    REQUEUE_REFUSED = "requeue_refused"  # D10 -- 명시 재시도 조건 불충족(2.3절 7a, 2.4절)
```

`render_refusal`은 그대로 쓴다(키 셋 `{report_schema, status, reason}`).

### 2.2 이름

```python
# BACKFILL_OUTBOX_FILENAME은 115 outbox_requeue에서 import한다(2.4절, 이 모듈 이름으로도 그대로 보임)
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
    requeue_backup: str | None  # D10: 명시 재시도가 되살린 경우 115 백업 파일 이름(경로 아님), 아니면 None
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
    retry_stopped: bool = False,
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
5a. **명시 재시도 전제(D10).** `retry_stopped`이고 (`stored is None` 또는 `stored.state is not RowState.STOPPED`)이면 `REQUEUE_REFUSED` — 6·7에 들어가지 않으므로 행·사건·스풀을 쓰지 않고 네트워크 0(3에서 만든 빈 스키마 파일은 다른 거절과 같이 남을 수 있음). 한 `if` 식.
6. **첫 등록(`stored is None`).**
   1. `plan.artifact_status is not ArtifactStatus.READY` 또는 `plan.artifacts is None` → `ARTIFACTS_UNAVAILABLE`(D4).
   2. `spool = encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)`. `ArtifactSpoolError` → `ARTIFACTS_UNAVAILABLE`.
   3. 사전 검색(D2 원격·D5): `experiment_id = client.get_or_create_experiment(experiment)`, `runs = client.find_runs(experiment_id, analysis_key)`. `TrackingTransportError` → `TRACKING_UNREACHABLE`.
      `runs`가 비어 있지 않으면 `RegisterReport(status=EXISTS, analysis_key=…, enqueue=None, run_id=runs[0].run_id, stop_reason=None, requeue_backup=None, timestamps=_timestamps(plan))`를 반환한다 — outbox에 행을 쓰지 않는다.
   4. `enqueue = outbox.add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=spool)` (여는 행·종료 사건·스풀 한 트랜잭션, 105).
7. **재실행(`stored is not None`).** `enqueue = outbox.add_terminal(plan.opening, plan.terminal, now_ms=registered_ms, artifact_spool=None)` — 종료 사건이 이미 있으므로 `DUPLICATE`(같은 본문) 또는 `CONFLICT`(첫 기록 유지)이고 아무것도 쓰지 않는다. 사전 검색·artifact 검사를 하지 않는다.
7a. **명시 재시도(D10, `retry_stopped`일 때만).** `requeue_backup = _retry_stopped(outbox, backfill_path, plan, enqueue, analysis_key=analysis_key, now_ms=now_ms)`. 아니면 `requeue_backup = None`이고 7a는 아무것도 하지 않는다(기본 재실행은 멈춘 행을 그대로 둠).
   `_retry_stopped`(순서대로, 어느 하나라도 실패하면 `BackfillRefused(REQUEUE_REFUSED)`):
   1. `enqueue is EnqueueResult.DUPLICATE`(원래 사실과 같음 — `CONFLICT`면 거절)·`plan.artifact_status is ArtifactStatus.READY`·`plan.artifacts is not None` — 한 `if` 식.
   2. `spool = encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)`(`ArtifactSpoolError` → 거절), `stored_spool = outbox.artifact_spool(analysis_key)`.
      `stored_spool is None` 또는 `(stored_spool.artifact_schema_version, stored_spool.body) != (spool.artifact_schema_version, spool.body)`면 거절 — 한 `if` 식. 스풀은 읽기만 한다.
   3. `_, backup = requeue_one(backfill_path, analysis_key, now_ms=now_ms, spool_sha256=stored_spool.sha256)`(115, 2.4절). `RequeueRefused` → 거절(115가 이미 남긴 백업 파일은 115 규칙대로 남는다). `backup`을 돌려준다.
   115 `requeue_one`은 자기 `sqlite3` 연결로 같은 파일을 연다 — 소급 outbox 엔진은 열린 트랜잭션이 없으므로 그대로 둔다(`dispose`는 3의 `finally`).
8. **전송(099·106, D9).** `row = outbox.snapshot(analysis_key)`. `row.state == RowState.PENDING`이면
   `OutboxSender(outbox, client, experiment=experiment, clock_ms=clock_ms, upload_artifacts=SpoolArtifactUploader(outbox, client)).drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=analysis_key)` 뒤 `row = outbox.snapshot(analysis_key)`.
   `finalized`·`stopped` 행은 보내지 않는다(네트워크 0, D6). 소급 outbox의 다른 키 행은 기한이 됐어도 잡지 않는다(2.0절, D9).
9. **보고.** `status` = `{FINALIZED: REGISTERED, PENDING: QUEUED, STOPPED: STOPPED}[row.state]`, `run_id = row.run_id`, `stop_reason = StopReason(row.stop_reason) if row.stop_reason is not None else None`, `enqueue`, `requeue_backup`(7a, 6·`EXISTS`는 `None`), `timestamps = _timestamps(plan)`.

`_timestamps(plan)` = 113 3.3절과 같은 네 값:
`{"analysis_created_at": plan.opening.tags["tracksync.analysis_created_at"], "analysis_terminal_at": plan.terminal.record.tags["tracksync.analysis_terminal_at"], "as_of": plan.terminal.record.tags["tracks.as_of"], "registered_at": plan.opening.tags["tracksync.registered_at"]}`.

- 보장: 소급 outbox의 모든 행은 `run_kind=backfill`이고 업로더 단 송신기만 비우며, 한 실행은 지정한 키 행만 잡는다. 새 모듈은 행·스풀을 지우거나 끝내지 않는다(C2). 되살리기는 운영자가 준 `retry_stopped`의 7a 한 곳뿐이고 115 백업·자격·잠금 검사를 거친다(D10).
- 동시 실행(같은 키 둘): 099 `BEGIN IMMEDIATE`가 `add_terminal`을 직렬화한다 — 둘째는 `DUPLICATE`/`CONFLICT`, 전송은 임대(lease)로 한 번. 따로 막지 않는다.
- 사전 검색과 송신기 검색 사이에 다른 쪽이 같은 키 Run을 만들 수 있는 짧은 경합은 099 동작(가장 이른 Run에 붙음)으로 남는다. 로컬 실시간 행은 2에서 막힌다.

### 2.4 115 소급 스풀 조건 (`outbox_requeue.py`, T2, D10)

바뀌는 것은 아래뿐이다. 그 밖의 115 함수·SQL·상수·거절 순서·백업 규칙(D6·D9)·`apply_requeue`·`main`·`parse_requeue_args`·import는 그대로다(115 `REQUEUE_MODULE_IMPORTS` 무변경).

```python
BACKFILL_OUTBOX_FILENAME = "backfill-outbox.db"
_BACKFILL_SPOOL_SQL = (
    "SELECT (SELECT count(*) FROM tracking_outbox_artifacts WHERE analysis_key = :key AND sha256 = :sha256), "
    "(SELECT count(*) FROM tracking_outbox_runs WHERE run_kind != 'backfill')"
)


class RequeueRefusal(StrEnum):
    # ... 기존 13개 그대로, 끝에
    SPOOL_MISMATCH = "spool_mismatch"


# EXIT_CODES에 덧붙임(기존 값 무변경): RequeueRefusal.SPOOL_MISMATCH: 16


def read_requeue_guard(
    db: sqlite3.Connection, analysis_key: str, *, spool_sha256: str | None = None
) -> tuple[RowGuard, TableCounts]: ...
def _verify_backup(
    partial: Path, guard: RowGuard, counts: TableCounts, *, spool_sha256: str | None = None
) -> None: ...
def write_verified_backup(
    source: Path, guard: RowGuard, counts: TableCounts, *, now_ms: int, spool_sha256: str | None = None
) -> str: ...
def requeue_one(
    outbox: Path, analysis_key: str, *, now_ms: int, spool_sha256: str | None = None
) -> tuple[RowGuard, str]: ...
```

- `read_requeue_guard`: 지금의 `if spool_count > 0: raise SPOOL_PRESENT` **자리에서만** 갈린다(앞뒤 검사·순서 그대로):
  `spool_sha256 is None`이면 지금 그대로(`spool_count > 0` → `SPOOL_PRESENT`).
  아니면 `db.execute(_BACKFILL_SPOOL_SQL, {"key": analysis_key, "sha256": spool_sha256}).fetchone() != (1, 0)` → `SPOOL_MISMATCH` — 그 키 스풀이 넘긴 해시와 같은 행 하나이고, 파일 안에 `run_kind != 'backfill'` 행이 0일 때만 통과.
  (스풀 없음·해시 다름·실시간/다른 종류 행이 섞인 파일은 모두 거절.) 새 SQL은 이 분기에서만 실행된다.
- `_verify_backup`: `read_requeue_guard(db, guard.analysis_key, spool_sha256=spool_sha256)`. `write_verified_backup`은 받은 키워드를 `_verify_backup`에 넘기기만 한다.
- `requeue_one`: `resolved = check_outbox_path(outbox)` 바로 뒤 `if spool_sha256 is not None and resolved.name != BACKFILL_OUTBOX_FILENAME: raise RequeueRefused(RequeueRefusal.PATH_REFUSED)`(연결 열기 전, 백업 없음).
  그 뒤 첫 읽기·`write_verified_backup`·잠금 안 재읽기 셋 모두 해시를 넘기되, 아래 **호출 형태** 규칙을 따른다. 기존 `try`(`sqlite3.Error` 처리기)·`finally: db.close()` 구조 그대로(115 `test_commit_outcome_and_close_in_finally`).
- **호출 형태(2026-12-24 코디네이터 결정, T2 D10 재시작 회귀 9건).** `spool_sha256 is None`이면 115 함수 사이 호출 다섯 곳(`requeue_one` 안 `read_requeue_guard` 둘·`write_verified_backup` 하나, `write_verified_backup` 안 `_verify_backup` 하나, `_verify_backup` 안 `read_requeue_guard` 하나)은 **115와 글자 그대로 같은 인자**로 부르고 `spool_sha256` 키워드를 넘기지 않는다.
  해시가 있을 때만 `spool_sha256=spool_sha256`을 더한다. 각 호출 자리는 조건식 하나로 쓴다(새 `if` 문·새 도우미·`**kwargs` 사전 없음):

  ```python
  name = (
      write_verified_backup(resolved, guard, counts, now_ms=now_ms)
      if spool_sha256 is None
      else write_verified_backup(resolved, guard, counts, now_ms=now_ms, spool_sha256=spool_sha256)
  )
  ```

  이유: 115 `tests/outbox_requeue_fixtures.py::after_backup`이 `rq.write_verified_backup`을 키워드 `now_ms` 하나만 받는 함수로 바꿔 끼운다(`test_outbox_requeue_apply.py` 9건). 이 도우미와 115 테스트는 **무수정**이고, 기본 경로는 그 이음매를 115와 같은 형태로 부른다. 해시는 소급 명시 재시도(2.3절 7a)에서만 넘어간다.
- `apply_requeue`는 그대로다 — 스풀·사건을 건드리지 않고 행만 `pending`으로(115 D10 조건부 `UPDATE`).
- 115 CLI `main`은 `requeue_one(args.outbox, args.analysis_key, now_ms=now_ms)` 그대로 — 스풀 행은 계속 `spool_present`(13). 앱 outbox에서 스풀 행을 되살리는 길은 여전히 없다(115 D8 유지).
- 기존 115 테스트(`test_outbox_requeue_{policy,backup,apply}.py`)·`outbox_requeue_fixtures.py`는 무수정 통과한다. `test_outbox_requeue_{open,cli}.py`는 2.5절 루프 한 곳만 고친 채 나머지 단언 그대로 통과한다.

### 2.5 114·115 정적 import 검사 (T2, 2026-12-24 코디네이터 결정)

1절대로 `backfill_register.py`는 114 `outbox_inspect`·115 `outbox_requeue`에서 이름을 가져온다. 아래 네 테스트는 `src/` 전체에서 그 모듈 import를 금지하므로(T2 D10 재시작 회귀: 115 두 곳 실패, 114 두 곳 같은 금지 확인) **그 금지 루프 하나만** 바꾼다.
파일 통째 건너뛰기·단언 삭제·`ast` 우회·금지 집합 축소는 하지 않는다. 같은 함수의 다른 단언(모듈 import 집합 `==`·개수, 금지 이름·문자열, `pyproject.toml`, 대상 모듈 자신 건너뛰기)은 한 글자도 바꾸지 않는다.

| 테스트 | 금지 집합(그대로) | `register` 경로 | `planned`(정확히, 정렬) |
|---|---|---|---|
| `tests/test_outbox_inspect_open.py::test_open_module_imports_and_dependency_direction` | `"outbox_inspect"` | `root / "pipeline/backfill_register.py"`(`root` = `src/setlister`) | I |
| `tests/test_outbox_inspect_cli.py::test_cli_module_imports_and_dependency_direction` | `"outbox_inspect"` | `package / "pipeline/backfill_register.py"` | I |
| `tests/test_outbox_requeue_open.py::test_module_imports_and_dependency_direction` | `blocked = {"outbox_inspect", "outbox_requeue"}` | `root / "src/setlister/pipeline/backfill_register.py"` | I, R |
| `tests/test_outbox_requeue_cli.py::test_cli_module_imports_and_dependency_direction` | 같음 | 같음 | I, R |

I = `("setlister.tracking.outbox_inspect", ("OutboxUnavailableError", "open_outbox_read_only"))`, R = `("setlister.tracking.outbox_requeue", ("BACKFILL_OUTBOX_FILENAME", "RequeueRefused", "requeue_one"))`.

루프 모양(115 두 곳 기준 — 114 두 곳은 기존 루프 변수·건너뛰기 조건·`"outbox_inspect" not in ...` 단언을 그대로 두고 같은 허용 분기와 끝 단언만 더한다):

```python
    register = root / "src/setlister/pipeline/backfill_register.py"
    planned: list[tuple[str, tuple[str, ...]]] = [
        ("setlister.tracking.outbox_inspect", ("OutboxUnavailableError", "open_outbox_read_only")),
        ("setlister.tracking.outbox_requeue", ("BACKFILL_OUTBOX_FILENAME", "RequeueRefused", "requeue_one")),
    ]
    seen: list[tuple[str, tuple[str, ...]]] = []
    for file in (root / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and file == register and node.level == 0:
                entry = (node.module or "", tuple(sorted(alias.name for alias in node.names)))
                if entry in planned and all(alias.asname is None for alias in node.names):
                    seen.append(entry)
                    continue
            if isinstance(node, ast.ImportFrom):
                assert blocked.isdisjoint((node.module or "").split(".")), file
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                assert all(blocked.isdisjoint(alias.name.split(".")) for alias in node.names), file
    assert sorted(seen) == planned
```

- 허용은 그 한 파일의 그 두 `from` 노드(절대 import, 이름 집합 정확히 같음, 별칭 없음)뿐이다. 이름 하나 더하기·빼기, `import setlister.tracking.outbox_requeue`, 상대 import, 별칭, 다른 파일(`pipeline/backfill.py` 포함)의 import는 모두 기존 단언에 걸린다. `sorted(seen) == planned`가 정확히 한 번씩을 요구한다(114 두 곳은 `planned = [I]`).
- T3 정적 import 확인(2026-12-24): T3 `backfill.py`는 4절 여섯 이름(`httpx`·`setlister.tracking.rest`·`setlister.pipeline.backfill_register`)만 더하고 114·115 모듈을 import하지 않는다 → 이 네 테스트를 T3에서 다시 고치지 않는다. 그 밖의 `src/` 스캐너(`test_architecture.py`·`test_backfill_plan.py`·`test_analysis_snapshot.py`·`test_live_facts.py`·`test_live_tracking_open.py`·`test_tracking_lifespan.py`·`test_segment_facts.py`·`test_recognition_facts.py`·`test_analysis_hooks_isolation.py`)는 `pipeline → tracking` import나 `backfill_register`를 막지 않아 T2·T3에 영향 없음(코드 읽기로 확인, 실행 안 함). 113 `backfill.py` import 집합은 T3가 `test_backfill_cli.py` 한 곳에서 고친다(4절).

## 3. 출력 (T2)

### 3.1 등록 보고

`render_registration(report)` = `canonical_json(값)`(104, 정렬 키·들여쓰기 2·ASCII·끝 줄바꿈). 키는 **정확히**:

```text
{
  "analysis_key": "<32 hex>",
  "dry_run": false,
  "enqueue": "added" | "duplicate" | "conflict" | null,
  "report_schema": "1",
  "requeue_backup": "tracking-outbox-requeue-<32 hex>-<ms>.sqlite3" | null,
  "run_id": "<MLflow run id>" | null,
  "status": "registered" | "exists" | "queued" | "stopped",
  "stop_reason": "<099 StopReason 값>" | null,
  "timestamps": {"analysis_created_at", "analysis_terminal_at", "as_of", "registered_at"}
}
```

- 넣지 않는 것: `source_id`, 앱 DB·outbox 경로, salt, 추적 URI, 실험 이름·id, `artifact_uri`, `last_error`, 예외 문구, 태그·기록 본문, artifact 내용.
- 거절은 113 `render_refusal(reason)` 그대로(새 이유 다섯 포함). `requeue_refused`는 115 거절 이유·백업 이름을 싣지 않는다(114·폴더 목록으로 확인).

## 4. CLI (T3, `backfill.py`)

```text
python -m setlister.pipeline.backfill --source-id 1 --database /srv/tracksync/setlister.db --register --outbox /srv/tracksync/tracking/outbox.db
# 멈춘 소급 행을 운영자가 명시적으로 다시 보낼 때만(D10):
python -m setlister.pipeline.backfill --source-id 1 --database /srv/tracksync/setlister.db --register --outbox /srv/tracksync/tracking/outbox.db --retry-stopped
```

- import 추가(정확히 여섯 이름): `httpx`, `setlister.tracking.rest`(`MlflowRestClient`·`build_http_client`), `setlister.pipeline.backfill_register`(`RegisterStatus`·`register_backfill`·`render_registration`).
  (113 계약 1절의 `httpx`·`setlister.tracking.rest` 금지를 이 여섯 이름만큼 푼다. 그 밖의 113 금지는 그대로.)
- `main` 시그니처에 키워드 하나: `transport: httpx.BaseTransport | None = None`(시험용 이음매, 기본은 실제 전송).
- 인자 추가: `--register`(플래그), `--outbox`(문자열, 기본 `None`), `--retry-stopped`(플래그, 기본 꺼짐 — D10). `add_help=False`·`allow_abbrev=False` 그대로.

```python
EXIT_CODES 추가:
    BackfillRefusal.OUTBOX_UNAVAILABLE: 6,
    BackfillRefusal.ARTIFACTS_UNAVAILABLE: 9,
    BackfillRefusal.LIVE_RUN_EXISTS: 11,
    BackfillRefusal.TRACKING_UNREACHABLE: 14,
    BackfillRefusal.REQUEUE_REFUSED: 15,

REGISTER_EXIT_CODES: dict[RegisterStatus, int] = {
    RegisterStatus.REGISTERED: 0,
    RegisterStatus.EXISTS: 0,
    RegisterStatus.QUEUED: 12,
    RegisterStatus.STOPPED: 13,
}
```

`main` 규칙(113 5절의 단계 번호에 맞춤, 바뀐 곳만):

1. 113 1단계 검사에 더해, 아래는 모두 `USAGE`(64)이고 환경·설정·DB·시계를 건드리지 않는다:
   `--register`와 `--dry-run`을 함께 줌 · `--outbox`가 있는데 `--register`가 없음 · `--register`가 있는데 `--outbox`가 없음 · `--retry-stopped`가 있는데 `--register`가 없음 · `--outbox`가 `sqlite:`·`file:`로 시작하거나 `://`를 담음.
2. `--dry-run`도 `--register`도 없으면 113 그대로 `REGISTRATION_NOT_ENABLED`(10).
3~7. 113 그대로(설정 → 읽기 전용 열기 → `registered_ms` 한 번 → 스냅샷·세션 닫기 → 키). 시계 함수는 `clock = now_ms if now_ms is not None else (기본: time.time_ns() // 1_000_000)` 하나로 정하고 `registered_ms = clock()`.
8. `--dry-run`: 113 8·9단계 그대로(바이트 같음). HTTP 클라이언트를 만들지 않는다.
   `--register`: `http = build_http_client(config.timeout_seconds, transport)`, `try:` `report = register_backfill(snapshot, analysis_key=key, now_ms=registered_ms, live_outbox=Path(outbox), source_database=Path(database), client=MlflowRestClient(config.uri, http), experiment=config.experiment, clock_ms=clock, retry_stopped=args.retry_stopped)` `finally: http.close()`.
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
- `requeue_backups(folder: Path) -> list[str]`: `folder`의 `tracking-outbox-requeue-*` 파일 이름 정렬 목록(D10 테스트).
- `change_backfill(path: Path, sql: str, params: tuple[str | int, ...] = ()) -> None`: 합성 변조용 `sqlite3` 쓰기 한 문장(`with closing(...)`, 커밋). 소급 outbox 테스트 파일에만 쓴다.

### 5.2 등록 (T2, `tests/test_backfill_register.py`)

`fail_next["X"] = [N]`은 `fail_next["X"] = [lambda r: httpx.Response(N)]`(본문이 있으면 `json=`)의 줄임이다. 표 밖 상수: `REGISTER_IMPORTERS`(도우미, T2 `set()`, T3 `{"src/setlister/pipeline/backfill.py"}`).

공통: in-memory 110 `seed_s1` 스냅샷(`read_analysis_snapshot`), `key = s1_key(sid)`, `clock.now = REGISTERED_MS`, `register_backfill(s, analysis_key=key, now_ms=REGISTERED_MS, live_outbox=app_outbox(tmp_path), source_database=source_db(tmp_path), client=…, experiment=EXPERIMENT, clock_ms=clock.ms)`, `plan = backfill_plan(s, analysis_key=key, registered_ms=REGISTERED_MS)`.

| 테스트 | 입력 | 기대 |
|---|---|---|
| `test_register_uploads_the_backfill_run_once` | S1 | `status == REGISTERED`, `enqueue == ADDED`, 가짜 MLflow Run 1개 `start_time == T0`, `runs/create` 태그 == `plan.opening.tags` + `tracksync.analysis_key`, `log-batch` 본문의 파라미터·태그·지표 == `plan.terminal.record`(+ `tracksync.outcome`), PUT 11개 경로 순서 `manifest.json` 마지막·`store` 바이트 == `plan.bundle.files`, `runs/update` `end_time == T0+270000`·`FINISHED`, 소급 outbox 행 `finalized`·스풀 0행, `timestamps == {"analysis_created_at": "2026-01-01T00:00:00.000+00:00", "analysis_terminal_at": "2026-01-01T00:04:30.000+00:00", "as_of": "2026-01-31T00:00:00.000+00:00", "registered_at": "2026-01-31T00:00:00.000+00:00"}`, `tracksync.git_sha == "unknown"` |
| `test_register_sends_only_the_named_analysis` | 다른 분석 행을 먼저 남김: 같은 S1 스냅샷을 `analysis_key=OTHER`(`"0" * 31 + "1"`, 도우미 상수)로 등록하며 `fail_next["runs/log-batch"] = [503]` → `QUEUED`. 그 뒤 `clock.now`를 OTHER 행 `next_attempt_ms`보다 뒤로(기한 됨, S1 행보다 앞섬), `labels` 비움, `key`로 등록 | `key` 등록 `REGISTERED`. OTHER 행 `backfill_rows` 값(상태·`attempts`·`next_attempt_ms`·임대·사건·스풀)이 등록 전과 같음, 그 등록 중 요청 경로·본문에 OTHER·OTHER `run_id`가 없음(D9) |
| `test_second_registration_is_a_duplicate_without_network` | 위 뒤 `now_ms`·`clock.now`를 하루 뒤로 다시 | `enqueue == DUPLICATE`, `REGISTERED`, 같은 `run_id`, `timestamps` 첫 실행과 같음, 새 요청 0, 소급 outbox 바이트 표(`backfill_rows`) 같음 |
| `test_changed_facts_keep_the_first_record` | 첫 실행: `fail_next["runs/log-batch"] = [503]` → 다시: `clock.now += 60_000`, 스냅샷 `s.model_copy(update={"tracks": s.tracks[:-1]})` | 첫 `QUEUED`·`enqueue == ADDED`·`run_id` 있음. 둘째 `enqueue == CONFLICT`, 종료 사건 본문 == 첫 `plan.terminal`, `REGISTERED`, 마지막 `log-batch` 지표 == 첫 `plan.terminal.record`, `timestamps.registered_at` 첫 실행 값 |
| `test_stopped_rows_are_kept_until_an_explicit_retry` | `fail_next["runs/log-batch"] = [400 {"error_code": "INVALID_PARAMETER_VALUE"}]` → 기본 재실행 → 115 기본 `requeue_one(소급 outbox, key, now_ms=clock.now + 1)` → `clock.now += 2`, `retry_stopped=True`·`now_ms=clock.now` 재실행 | 첫 `STOPPED`·`stop_reason == PERMANENT`·`requeue_backup is None`. 기본 재실행 `STOPPED`·`enqueue == DUPLICATE`·새 요청 0·스풀 1행·종료 사건 그대로·`requeue_backups == []`. 115 기본 호출은 `RequeueRefused(SPOOL_PRESENT)`·`backfill_rows` 같음·백업 0(115 D8 유지). 명시 재시도 `REGISTERED`·같은 `run_id`·`enqueue == DUPLICATE`·PUT 11개 `store` 바이트 == 첫 `plan.bundle.files`·`requeue_backup == requeue_backups(폴더)[0]`(하나, `tracking-outbox-requeue-{key}-{clock.now}.sqlite3`), 그 백업 파일의 그 키 행 `stopped`·스풀 1행 |
| `test_retry_stopped_refuses_unless_the_original_stopped_row_matches` | 매개변수 여섯, 모두 `retry_stopped=True`: (a) 행 없음(첫 등록) (b) `fail_next["runs/log-batch"] = [503]`로 `queued` 행 (c) `registered` 행 (d) 멈춘 행 + 트랙 하나 뺀 스냅샷(`CONFLICT`) (e) 멈춘 행 + `change_backfill`로 스풀 `body` 변조 (f) 멈춘 행 + `stop_reason='artifacts_corrupt'`(115 `reason_not_allowed`) | 모두 `BackfillRefused(REQUEUE_REFUSED)`, 그 호출 동안 요청 0, `backfill_rows` 호출 전과 같음((a)는 행 0), `requeue_backups == []` |
| `test_backfill_spool_requeue_is_narrow` | 멈춘 소급 행(위 400 경로)에 115 `requeue_one(..., spool_sha256=)` 직접: (a) 같은 바이트를 다른 이름 `other.db`로 복사한 파일 + 맞는 해시 (b) `backfill-outbox.db` + `"0" * 64` (c) `add_live_row(소급 outbox, OTHER)` 뒤 맞는 해시 (d) `change_backfill`로 그 키 스풀 행 삭제 뒤 맞는 해시 | (a) `PATH_REFUSED` (b)~(d) `SPOOL_MISMATCH`, 모두 파일 바이트(`backfill_rows`) 같음·`requeue_backups == []`. `EXIT_CODES[RequeueRefusal.SPOOL_MISMATCH] == 16`, 115 CLI 기존 13개 종료 코드 그대로 |
| `test_live_row_refuses_without_writing` | `add_live_row(app, key)` | `BackfillRefused(LIVE_RUN_EXISTS)`, `tmp_path/"tracking"/"backfill-outbox.db"` 없음, 요청 0, 앱 outbox 바이트 같음 |
| `test_existing_remote_run_is_reported_not_joined` | 가짜 MLflow에 `client.create_run(…, key, …)`로 Run 하나 미리, `labels` 비움 | `status == EXISTS`, `enqueue is None`, `run_id ==` 그 Run, `labels == ["experiments/get-by-name", "runs/search"]`, 소급 outbox 행 0 |
| `test_unready_artifacts_are_refused_before_writing` | (a) `s.model_copy(update={"loudness": (50, 101)})` (b) `encode_artifact_facts`를 `ArtifactSpoolError`로 monkeypatch | 둘 다 `ARTIFACTS_UNAVAILABLE`, 행 0, 요청 0 |
| `test_unreachable_tracking_writes_nothing` | `fail_next["experiments/get-by-name"] = [503]` | `TRACKING_UNREACHABLE`, 행 0, `runs/create` 없음 |
| `test_unusable_outbox_paths_are_refused` | 앱 outbox 경로: 없음 · 폴더 · 아무 바이트 파일 · 이름이 `backfill-outbox.db`인 정상 outbox · 없는 `source_database` | 모두 `OUTBOX_UNAVAILABLE`, 없는 경로·`backfill-outbox.db`가 새로 생기지 않음(넷째 경우 파일 바이트 같음), 요청 0 |
| `test_backfill_outbox_aliases_are_refused_before_writing` | `<앱 outbox 폴더>/backfill-outbox.db`를 (a) 앱 outbox의 하드 링크 (b) 원본 DB(`source_db`)의 하드 링크(같은 볼륨, `os.link`) (c) 앱 outbox로 가는 심볼릭 링크 (d) 원본 DB로 가는 심볼릭 링크 (e) 끊긴 심볼릭 링크; (f) 원본 DB 자체가 `<앱 outbox 폴더>/backfill-outbox.db`(정상 SQLite 파일) | 모두 `OUTBOX_UNAVAILABLE`, 앱 outbox·원본 DB 바이트 같음, 링크 대상 쪽 새 파일 없음, 요청 0. (c)~(e)는 링크를 만들 권한이 없으면(Windows `OSError`) 그 경우만 `pytest.skip` — (a)(b)(f)가 같은 줄을 덮어 커버리지는 그대로 |
| `test_registration_report_carries_no_private_values` | S1 등록 보고 | `json.loads(render_registration(r))` 키 셋 == 3.1절 9개, `json` 왕복 같은 바이트. 보고·소급 outbox 바이트·모든 요청 URL·본문에 `SECRET`·`SALT`·`PATH_TOKEN`·`str(tmp_path)`·`EXPERIMENT`(보고만)·`"source_id"` 없음 |
| `test_refusal_reasons_render_like_113` | 새 이유 다섯 | `render_refusal(r)` == `{"reason": r.value, "report_schema": "1", "status": "refused"}` |
| `test_register_module_imports_and_dependency_direction` | `ast` | import 집합 == 1절, 금지 속성 호출 0, `drain` 호출에 `analysis_key` 키워드 있음, `requeue_one` 규칙(1절: `_retry_stopped` 안 1건·`spool_sha256` 키워드, `_retry_stopped` 호출은 `retry_stopped` 조건 `if` 안 1건), `src/` 역방향 importer는 `pipeline/backfill.py`만(T2 시점은 0 — 상수 `REGISTER_IMPORTERS`를 도우미에 두고 T3가 값만 바꿈) |

### 5.3 CLI (T3, `tests/test_backfill_register_cli.py`)

공통: 113 `file_db(tmp_path)`(S1·S2, `SPECIAL_NAME`), `app_outbox(tmp_path)`, `fake = ArtifactMlflow()`, `main([...], environ=TRACKING_ENV, now_ms=clock.ms, stdout=buf, transport=httpx.MockTransport(fake.handler))`, `block_network`, `monkeypatch.chdir(tmp_path / "cwd")`, `capsys` stderr 빔.

| 테스트 | 입력 | 기대 |
|---|---|---|
| `test_register_cli_prints_the_registration_and_keeps_the_app_db` | S1 `--register --outbox <앱 outbox>` | 0, 출력 == `render_registration(...)`의 `REGISTERED` 보고(같은 DB·같은 시계로 직접 부른 값과 바이트 같음), 앱 DB `fingerprint` 같음, `cwd/data` 없음, 출력에 `SECRET`·`SALT`·`PATH_TOKEN`·`"source_id"` 없음 |
| `test_register_cli_exit_codes` | `register_backfill`을 monkeypatch해 상태 넷을 돌려주거나 새 이유 다섯을 냄, S2(3) | `REGISTERED`·`EXISTS` 0, `QUEUED` 12, `STOPPED` 13, `OUTBOX_UNAVAILABLE` 6, `ARTIFACTS_UNAVAILABLE` 9, `LIVE_RUN_EXISTS` 11, `TRACKING_UNREACHABLE` 14, `REQUEUE_REFUSED` 15, S2 `classifier_undetermined` 3 — 출력 JSON 하나 |
| `test_retry_stopped_is_passed_only_when_given` | `register_backfill`을 monkeypatch해 받은 `retry_stopped`를 기록하고 `REGISTERED` 보고 반환: S1 `--register --outbox` · 같은 인자 + `--retry-stopped` | 둘 다 0, 기록 값 `[False, True]` |
| `test_register_usage_errors_touch_nothing` | `--register --dry-run --outbox X` · `--register`(outbox 없음) · `--dry-run --outbox X` · `--retry-stopped`(register 없음) · `--dry-run --retry-stopped` · `--register --outbox sqlite:///x` · `file:x` · `http://x` — `environ=RaisingEnviron()`, `now_ms`가 부르면 실패, 없는 DB 경로 | 64, `usage`, 경로 생기지 않음 |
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
| 113 | `backfill_plan`·`render_refusal`·`open_read_only`·CLI | `BackfillRefusal` +5, `backfill.py` import +6·인자·종료 코드(4절). dry-run 바이트 무변경 |
| 114 | `open_outbox_read_only` | 없음 |
| 115 | `requeue_one`(소급 outbox, `retry_stopped` 명시 재시도에서만), 백업·자격·잠금 검사 | 2.4절: `BACKFILL_OUTBOX_FILENAME`·`SPOOL_MISMATCH`(16)·선택 키워드 `spool_sha256`(기본 `None` = 115 그대로, 115 CLI 무변경) |
| 116 | 앱 outbox = 실시간 행만, 업로더는 훅과 함께 | 없음 |
