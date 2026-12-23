# 115 계약

**확정 — 2026-12-23 총괄 승인(spec D1~D12·K1~K8) + 명확화 E1~E8 반영.** T1~T5의 기준이며 바꿀 때는 이 문서를 먼저 고친다. 값·이름·문구·시그니처·SQL은 구현에서 그대로 복사한다.
여기 적지 않은 099·101·104·105·106·113·114 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox_requeue.py` (새 파일) | 2절 인자·경로·열기 | T1 |
| 같은 파일 | 3절 스키마·자격 판정 | T2 |
| 같은 파일 | 4절 1~4단계 백업·검증 | T3 |
| 같은 파일 | 4절 5~8단계 조건부 requeue | T4 |
| 같은 파일 | 5절 보고서·종료 코드·`main`·`__main__` | T5 |
| `tests/outbox_requeue_fixtures.py` (새 도우미) | 6.1절 | T1(만듦), T2~T5(덧붙임) |
| `tests/test_outbox_requeue_{open,policy,backup,apply,cli}.py` (새, 모두 `pytest.mark.integration`) | 6.2~6.6절 | T1~T5 차례로 |

- **단계별 정확한 import 집합**(`ast` 표기 — `import x`는 `"x"`, `from m import n`은 `"m.n"`). 각 태스크 완료 시 모듈의 집합이 그 단계 행과 **같아야** 한다(E7):

  | 단계 | 더하는 이름 | 수 |
  |---|---|---|
  | T1 | `"argparse"`, `"re"`, `"sqlite3"`, `"collections.abc.Sequence"`, `"enum.StrEnum"`, `"pathlib.Path"`, `"typing.Annotated"`, `"typing.NoReturn"`, `"urllib.parse.quote"`, `"pydantic.AfterValidator"`, `"pydantic.BaseModel"`, `"pydantic.ConfigDict"` | 12 |
  | T2 | `"pydantic.Field"`, `"pydantic.StrictInt"`, `"pydantic.ValidationError"`, `"setlister.tracking.outbox.OUTBOX_SCHEMA_VERSION"`, `"setlister.tracking.outbox.RowState"`, `"setlister.tracking.outbox.RunIdentity"`, `"setlister.tracking.outbox.StopReason"` | 19 |
  | T3 | 없음(백업은 `sqlite3`·`Path`만, `stop_on_busy`는 `sqlite3.SQLITE_BUSY`·`SQLITE_LOCKED` 속성) | 19 |
  | T4 | 없음 | 19 |
  | T5 | `"sys"`, `"time"`, `"collections.abc.Callable"`, `"typing.TextIO"`, `"setlister.tracking.artifacts.canonical_json"` | **24(최종)** |

  검사 방식(114 T2 정정의 교훈): 도우미 상수 `REQUEUE_MODULE_IMPORTS`(그 단계 집합을 `frozenset({...})` 문자 그대로)와 `requeue_module_imports()`가 **처음(T1)부터** 있고, 모든 import 단언은 `requeue_module_imports() == REQUEUE_MODULE_IMPORTS`다(문자 집합을 테스트 파일에 적지 않음).
  T2·T5는 도우미 상수만 바꾸고 앞 태스크 테스트 파일은 고치지 않는다. T5 테스트만 `len(REQUEUE_MODULE_IMPORTS) == 24`를 더 본다. 표에 없는 이름이 필요하거나 표의 이름이 안 쓰이면(ruff `F401`) 표를 고치지 말고 멈추고 보고한다.
  `from __future__`·`typing.Self`·`typing.Literal`·`threading`·`subprocess` 없음.
- **import하지 않는 것**: `os`(환경·`os.link` — 링크·삭제는 `Path` 메서드), `json`, `logging`, `datetime`, `shutil`, `socket`·`httpx`·`urllib.request`·`http`, `sqlalchemy`,
  `setlister.tracking`의 `outbox_inspect`(114 1절 의존 방향, K6)·`rest`·`sender`·`uploader`·`lifecycle`·`recorder`·`spool`·`config`, `setlister.pipeline`·`api`·`ingest`·`db`.
- **쓰지 않는 이름**(`ast` `Name`·`Attribute`, 원문 검사 포함): `make_outbox_engine`, `ensure_outbox_schema`, `TrackingOutbox`, `resolve_outbox_path`, `OUTBOX_METADATA`, `immutable`, `nolock`, `journal_mode=WAL`, `VACUUM`, `DELETE FROM`.
- 실행하는 SQL은 2~4절에 적힌 문장뿐이다. outbox에 대한 쓰기는 4절 7단계 `UPDATE` 한 문장이다. 다른 모듈은 이 모듈을 import하지 않고 `pyproject.toml` 진입점도 없다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`만 제외). 새 의존성 없음.

## 2. 인자·경로·열기 (T1)

```python
REQUEUE_BUSY_TIMEOUT_SECONDS = 2.0
ANALYSIS_KEY_PATTERN = re.compile(r"[0-9a-f]{32}")


class RequeueRefusal(StrEnum):
    USAGE = "usage"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    PATH_REFUSED = "path_refused"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    INVALID_STORED_DATA = "invalid_stored_data"
    NOT_FOUND = "not_found"
    NOT_STOPPED = "not_stopped"
    REASON_NOT_ALLOWED = "reason_not_allowed"
    IDENTITY_UNCONFIRMED = "identity_unconfirmed"
    SPOOL_PRESENT = "spool_present"
    BACKUP_FAILED = "backup_failed"
    OUTBOX_BUSY = "outbox_busy"
    STALE_STATE = "stale_state"


class RequeueRefused(Exception):
    def __init__(self, reason: RequeueRefusal, *, backup_name: str | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.backup_name = backup_name


class RequeueArgs(BaseModel):  # frozen, extra="forbid", strict
    outbox: Path
    analysis_key: AnalysisKey  # ANALYSIS_KEY_PATTERN.fullmatch


def parse_requeue_args(argv: Sequence[str]) -> RequeueArgs: ...
def outbox_read_write_uri(path: Path) -> str: ...
def check_outbox_path(path: Path) -> Path: ...
def open_outbox_read_write(path: Path) -> sqlite3.Connection: ...
```

`parse_requeue_args(argv)` — 파일 시스템에 닿지 않는다:

1. `error`가 `RequeueRefused(USAGE)`를 던지는 `argparse.ArgumentParser` 하위 클래스, `add_help=False`, `allow_abbrev=False`.
   `--outbox`(`action="append"`), `--key`(`action="append"`), `--confirm`(`action="count"`, 기본 0).
2. `outbox`·`key` 목록 길이가 1이 아니거나 `confirm != 1`이면 `USAGE`(같은 값 반복도 — 값을 비교하지 않는다).
3. `outbox`가 빈 문자열이거나 `sqlite:`·`file:`로 시작하거나 `://`를 담으면 `USAGE`. `key`가 `ANALYSIS_KEY_PATTERN.fullmatch`가 아니면(대문자·끝 줄바꿈 포함) `USAGE`.

`outbox_read_write_uri(path)`: 114 `outbox_read_only_uri`와 같은 규칙(앞 `/`, `quote(posix, safe="/:")`)에 `?mode=rw`. 다른 질의 인자 없음(`mode=rwc` 금지 — 만들지 않음).

`check_outbox_path(path)`:

1. `path.is_symlink()`가 참이면 `PATH_REFUSED`(링크 대상을 보지 않는다).
2. `resolved = path.resolve(strict=True)`. `OSError`·`ValueError`이거나 `resolved.is_file()`이 거짓이면 `OUTBOX_UNAVAILABLE`.
3. `resolved.stat().st_nlink != 1`이면 `PATH_REFUSED`. `resolved`를 돌려준다.

`open_outbox_read_write(resolved)`:

1. `sqlite3.connect(outbox_read_write_uri(resolved), uri=True, isolation_level=None, timeout=REQUEUE_BUSY_TIMEOUT_SECONDS)`.
2. `PRAGMA synchronous=FULL`, `SELECT count(*) FROM sqlite_master`(DB 아닌 파일은 여기서 실패).
3. `sqlite3.Error`는 연결이 있으면 닫고 `OUTBOX_UNAVAILABLE`(`from None`). `journal_mode`·`foreign_keys`·`busy_timeout` PRAGMA를 걸지 않는다.
   다른 연결이 delete 모드 파일을 `BEGIN EXCLUSIVE`로 쥐고 있으면 2단계 `SELECT`가 연결 시한 뒤 `database is locked`이고 결과는 같은 `OUTBOX_UNAVAILABLE`이다(E2, spec 관찰 12 — 측정 3.25초, 새 분류 없음).

## 3. 스키마·자격 (T2)

```python
REQUEUE_SCHEMA_VERSION = OUTBOX_SCHEMA_VERSION  # 2
REQUIRED_COLUMNS: dict[str, frozenset[str]] = {
    "tracking_outbox_runs": frozenset(
        {
            "analysis_key",
            "state",
            "stop_reason",
            "identity",
            "run_id",
            "attempts",
            "create_attempts",
            "last_error",
            "next_attempt_ms",
            "lease_owner",
            "lease_until_ms",
            "updated_ms",
        }
    ),
    "tracking_outbox_events": frozenset({"analysis_key"}),
    "tracking_outbox_artifacts": frozenset({"analysis_key"}),
}
REQUEUE_ALLOWED_REASONS = frozenset({StopReason.PERMANENT, StopReason.ATTEMPTS_EXHAUSTED})
REQUEUE_ALLOWED_IDENTITIES = frozenset({RunIdentity.RESOLVED, RunIdentity.UNRESOLVED})


class RowGuard(BaseModel):  # frozen, extra="forbid", strict
    analysis_key: AnalysisKey
    stop_reason: StopReason
    identity: RunIdentity
    attempts: NonNegativeInt
    create_attempts: NonNegativeInt
    updated_ms: NonNegativeInt


class TableCounts(BaseModel):  # frozen, extra="forbid", strict
    runs: NonNegativeInt
    events: NonNegativeInt
    artifacts: NonNegativeInt


def read_requeue_guard(db: sqlite3.Connection, analysis_key: str) -> tuple[RowGuard, TableCounts]: ...
```

`read_requeue_guard` 규칙 — 호출자가 연 트랜잭션 안에서 읽기만 한다(T2 단독 사용 시 `BEGIN`(deferred)/`ROLLBACK`, T4 재확인 시 `BEGIN IMMEDIATE` 안):

1. `PRAGMA user_version`이 `REQUEUE_SCHEMA_VERSION`이 아니면 `UNSUPPORTED_SCHEMA`. 표마다 `PRAGMA table_info(<상수 표 이름>)` 열 집합이 `REQUIRED_COLUMNS`를 포함하지 않으면 `UNSUPPORTED_SCHEMA`.
2. `SELECT state, stop_reason, identity, run_id IS NOT NULL, attempts, create_attempts, updated_ms, (SELECT count(*) FROM tracking_outbox_artifacts a WHERE a.analysis_key = r.analysis_key) FROM tracking_outbox_runs r WHERE r.analysis_key = ?`.
   행 없음 → `NOT_FOUND`. `state`가 `'stopped'`가 아니면 `NOT_STOPPED`(모르는 상태 문자열 포함).
3. 판정 순서(첫 해당이 결과): `stop_reason`이 `REQUEUE_ALLOWED_REASONS` 값이 아님(`NULL`·모르는 값 포함) → `REASON_NOT_ALLOWED` · `identity`가 `REQUEUE_ALLOWED_IDENTITIES` 값이 아님(모르는 값 포함) → `IDENTITY_UNCONFIRMED` ·
   스풀 수 > 0 → `SPOOL_PRESENT` · `identity == 'resolved'`인데 `run_id` 없음, 또는 `unresolved`인데 `run_id` 있음 → `INVALID_STORED_DATA`.
4. `RowGuard(...)`(정수 열은 변환 없이 — `strict`가 문자열·실수·음수를 거절). 열거 필드는 3단계를 통과한 값을 `StopReason(stop_reason)`·`RunIdentity(identity)`로 바꿔 넣는다(strict는 문자열을 거절 — E8). `ValidationError` → `INVALID_STORED_DATA`(`from None`).
5. `SELECT (SELECT count(*) FROM tracking_outbox_runs), (SELECT count(*) FROM tracking_outbox_events), (SELECT count(*) FROM tracking_outbox_artifacts)` → `TableCounts`.
- 본문 열(`opening_tags`·`run_name`·`artifact_uri`·`body`·`sha256`·`last_error`)은 읽지 않는다. `sqlite3.Error`는 잡지 않는다(호출자가 `OUTBOX_UNAVAILABLE`/`OUTBOX_BUSY`로 바꿈).

## 4. 백업·requeue (T3·T4)

```python
BACKUP_FILE_MODE = 0o600
BACKUP_SIDECAR_SUFFIXES = ("-journal", "-wal", "-shm")


def backup_name(analysis_key: str, now_ms: int) -> str:  # f"tracking-outbox-requeue-{analysis_key}-{now_ms}.sqlite3"
def stop_on_busy(status: int, remaining: int, pagecount: int) -> None: ...
def write_verified_backup(source: Path, guard: RowGuard, counts: TableCounts, *, now_ms: int) -> str: ...
def apply_requeue(db: sqlite3.Connection, guard: RowGuard, *, now_ms: int) -> None: ...
def requeue_one(outbox: Path, analysis_key: str, *, now_ms: int) -> tuple[RowGuard, str]: ...
```

`write_verified_backup(source, guard, counts, now_ms)` (T3) — `final = source.parent / backup_name(key, now_ms)`, `partial = final + ".partial"`:

1. 이름 검사: `final`·`partial`과 각각에 `BACKUP_SIDECAR_SUFFIXES`를 붙인 이름(8개) 중 하나라도 `exists()` 또는 `is_symlink()`이면 `BACKUP_FAILED`(아무것도 만들지 않음, `backup_name=None`).
   이 검사가 미리 있던 파일을 지키는 유일한 장치다 — SQLite는 `.partial` 옆의 남은 `-wal`·`-journal`을 말없이 지우거나 되감는다(spec 관찰 13, E5). `final`의 보조 이름도 보는 이유: 나중에 백업을 열 때 남은 `-journal`이 hot journal로 되감기지 않게.
2. `partial.touch(mode=BACKUP_FILE_MODE, exist_ok=False)`(`O_CREAT|O_EXCL`, 배타 생성 — `FileExistsError` → `BACKUP_FAILED`, `backup_name=None`). POSIX에서 소유자만(umask가 더 뺄 수 있음), Windows는 모드 무시(E3). `chmod`·`os` 없음, 분기 없음.
   이후 실패는 `backup_name=partial.name`으로 `BACKUP_FAILED`이고 `partial`을 지우지 않는다.
3. 읽기 연결 `src = sqlite3.connect(<source의 mode=ro URI>, uri=True, timeout=REQUEUE_BUSY_TIMEOUT_SECONDS)`, `dst = sqlite3.connect(<partial의 mode=rw URI>, uri=True)`;
   `src.backup(dst, progress=stop_on_busy)`(기본 `pages=-1`, 한 번에), `dst.execute("PRAGMA journal_mode=DELETE")`의 결과가 `("delete",)`인지 확인, 둘 다 `finally`로 닫는다. 쓰기 연결(4절 `requeue_one`의 `db`)에서는 `backup`을 부르지 않는다(spec 관찰 3).
   `stop_on_busy(status, remaining, pagecount)`: `status`가 `sqlite3.SQLITE_BUSY` 또는 `sqlite3.SQLITE_LOCKED`이면 `raise sqlite3.OperationalError("backup source is busy")`, 아니면 `None`.
   CPython `backup`은 BUSY·LOCKED에서 끝없이 다시 시도하므로(spec 관찰 11) 이 콜백이 유일한 한도다 — 한 단계 대기는 연결 시한이 묶는다(측정 3.2초). 콜백 예외는 `backup` 밖으로 그대로 나오고 아래 `sqlite3.Error` 처리로 `BACKUP_FAILED`가 된다. `sleep` 인자는 넘기지 않는다.
4. 검증: `partial`의 `mode=ro` URI로 열어 `PRAGMA integrity_check`가 `[("ok",)]`, `PRAGMA journal_mode == "delete"`, `read_requeue_guard(v, key)`(`BEGIN`/`ROLLBACK`)의 결과가 `(guard, counts)`와 같음. 연결은 `finally`로 닫는다. 어긋나거나 `sqlite3.Error`·`RequeueRefused`면 `BACKUP_FAILED`.
5. `final.hardlink_to(partial)`(있으면 실패 — 덮어쓰지 않음; `OSError` → `BACKUP_FAILED`, `backup_name=partial.name`). 성공하면 `partial.unlink()`로 **우리가 배타 생성한 `.partial` 이름만** 해제한다(같은 파일의 다른 이름이 `final`이므로 데이터는 남음). `final.name`을 돌려준다.
- 링크를 지원하지 않는 파일 시스템에서는 5단계가 `BACKUP_FAILED`이고 outbox는 바뀌지 않는다(남는 위험: FAT/exFAT).
- **가정(E4): 신뢰하는 폴더.** outbox 폴더는 운영자·앱 계정만 쓸 수 있다. 1단계 검사와 SQLite의 보조 파일 생성 사이, 4단계 검증과 5단계 링크 사이, `check_outbox_path`와 3단계 원본 다시 열기 사이의 이름 경합·교체는 막지 않는다(검증의 `(guard, counts)` 비교는 우연한 교체만 잡음).
- **남은 파일(E5).** 어떤 단계도 미리 있던 이름을 지우거나 바꾸거나 덮어쓰지 않는다(`touch(exist_ok=False)`·`hardlink_to`는 있으면 실패). 지우는 것은 5단계 성공 뒤 우리가 만든 `.partial` 이름 하나뿐이다. 실패로 남은 `.partial`은 다음 실행이 지우지 않으며, 다음 실행은 새 `now_ms` 이름을 쓴다.

`apply_requeue(db, guard, now_ms)` (T4) — 호출자가 `BEGIN IMMEDIATE`를 연 상태:

```sql
UPDATE tracking_outbox_runs
SET state = 'pending', stop_reason = NULL, attempts = 0, create_attempts = 0, last_error = NULL,
    next_attempt_ms = :now, lease_owner = NULL, lease_until_ms = NULL, updated_ms = :now
WHERE analysis_key = :key AND state = 'stopped' AND stop_reason = :stop_reason AND identity = :identity
  AND attempts = :attempts AND create_attempts = :create_attempts AND updated_ms = :updated_ms
```

`SET` 값은 099 contract 5절 `requeue`와 문자 그대로 같다(`run_id`·`identity`·`create_since_ms`·`artifact_uri`·사건·스풀은 건드리지 않음). `rowcount != 1`이면 `STALE_STATE`.

`requeue_one(outbox, key, now_ms)` 순서:

1. `resolved = check_outbox_path(outbox)`, `db = open_outbox_read_write(resolved)`. 이후 `finally: db.close()`.
2. `BEGIN` → `guard, counts = read_requeue_guard(db, key)` → `ROLLBACK`(거절이면 여기서 끝 — 백업 없음).
3. `name = write_verified_backup(resolved, guard, counts, now_ms=now_ms)`.
4. 아래 5~8단계의 `RequeueRefused`·`sqlite3.Error`에는 `backup_name=name`을 붙인다.
5. `BEGIN IMMEDIATE`(`sqlite3.OperationalError` → `OUTBOX_BUSY`).
6. `again, _ = read_requeue_guard(db, key)`. 거절이면 그 이유 대신 `STALE_STATE`(백업 뒤 바뀜), `again != guard`이면 `STALE_STATE`. 행 수는 비교하지 않는다(다른 행의 변화는 허용 — D6).
7. `apply_requeue(db, guard, now_ms=now_ms)`.
8. `COMMIT`. `sqlite3.OperationalError`(잠김)면 `ROLLBACK`·`OUTBOX_BUSY`. 5~8단계 어디서든 실패하면 `in_transaction`일 때 `ROLLBACK`.
9. `(guard, name)`을 돌려준다.
- 그 밖의 `sqlite3.Error`(1~3단계 포함)는 `OUTBOX_UNAVAILABLE`. 잠금 구간은 5~8단계뿐이다. 쓰기 연결 `db`는 백업 동안 열려 있고 마지막에 닫힌다(원본 `mode=ro` 연결이 만든 outbox `-wal`·`-shm`은 `db`가 닫힐 때 정리 — spec 관찰 13).
- **커밋 뒤 결과(E6).** 모양은 `db = open…` → `try: 2~9단계` / `except sqlite3.Error: (in_transaction이면 ROLLBACK) → RequeueRefused` / `finally: db.close()`.
  `COMMIT`이 돌아온 뒤에는 `RequeueRefused`를 만드는 코드가 없다. `finally`의 `db.close()`가 낸 예외는 같은 `try`의 `except`에 잡히지 않으므로 거절(`mutated: false`)로 바뀌지 않고 그대로 올라간다 — 이 모양을 바꾸지 않는다(검토 항목).
  `COMMIT`이 실패하면 `in_transaction`이 참일 때만 `ROLLBACK`(BUSY면 참으로 남음 — 관찰 15) 뒤 거절이며 행은 바뀌지 않는다. `main`은 `RequeueRefused`만 잡으므로 커밋 뒤 오류·stdout 쓰기 실패는 처리되지 않은 예외로 끝난다(성공을 거절로 알리지 않음).

## 5. 보고서·CLI (T5)

```python
REQUEUE_REPORT_SCHEMA = "1"
EXIT_CODES: dict[RequeueRefusal | None, int] = {
    None: 0,
    RequeueRefusal.INVALID_STORED_DATA: 4,
    RequeueRefusal.UNSUPPORTED_SCHEMA: 5,
    RequeueRefusal.OUTBOX_UNAVAILABLE: 6,
    RequeueRefusal.OUTBOX_BUSY: 7,
    RequeueRefusal.PATH_REFUSED: 8,
    RequeueRefusal.NOT_FOUND: 9,
    RequeueRefusal.NOT_STOPPED: 10,
    RequeueRefusal.REASON_NOT_ALLOWED: 11,
    RequeueRefusal.IDENTITY_UNCONFIRMED: 12,
    RequeueRefusal.SPOOL_PRESENT: 13,
    RequeueRefusal.BACKUP_FAILED: 14,
    RequeueRefusal.STALE_STATE: 15,
    RequeueRefusal.USAGE: 64,
}


def wall_clock_ms() -> int:  # time.time_ns() // 1_000_000
def render_requeued(guard: RowGuard, *, now_ms: int, backup: str) -> bytes: ...
def render_requeue_refusal(refused: RequeueRefused) -> bytes: ...
def main(argv: Sequence[str] | None = None, *, stdout: TextIO | None = None, clock_ms: Callable[[], int] = wall_clock_ms) -> int: ...
```

- `render_requeued` = `canonical_json({"report_schema": "1", "status": "requeued", "analysis_key": key, "previous": {"stop_reason", "identity", "attempts", "create_attempts", "updated_ms"}, "requeued_at_ms": now_ms, "backup_name": backup})`.
- `render_requeue_refusal` = `canonical_json({"report_schema": "1", "status": "refused", "reason": r.value, "mutated": False, "backup_name": 이름 또는 None})`.
- `main`: `parse_requeue_args(sys.argv[1:] if argv is None else argv)` → `now_ms = clock_ms()`(인자 통과 뒤 한 번) → `requeue_one(args.outbox, args.analysis_key, now_ms=now_ms)` → 출력 한 번, 표의 코드. `RequeueRefused`만 잡는다. stderr·환경·salt·로그 없음.
- 명령: `python -m setlister.tracking.outbox_requeue --outbox PATH --key KEY --confirm`.

## 6. 테스트 입력과 기대값

### 6.1 도우미 `tests/outbox_requeue_fixtures.py`

- 다시 내보내기(import만): `outbox_inspect_fixtures`의 `seed_inspection_outbox`·`LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`·`ODD_KEY`·`PENDING_KEY`·`FINALIZED_KEY`·`CLAIM_OWNER`, `backfill_fixtures`의 `SECRET`·`PATH_TOKEN`·`SPECIAL_NAME`·`fingerprint`·`block_network`.
- `requeue_outbox(tmp_path, name=SPECIAL_NAME) -> Path` — 114 시드 + 제품 API로 **허용 행** `RESOLVED_KEY = "a" * 32`(스풀 없이 `register` → `claim_next` → `set_run_id` → `record_failure(PERMANENT, …)` → `stopped/permanent`, `resolved`)를 더한 닫힌 WAL 파일.
  114 행: `LIVE_KEY`(`permanent`이지만 스풀 있음 → `SPOOL_PRESENT`), `UPLOAD_KEY`(`attempts_exhausted`·`unresolved`·스풀 없음 → 허용), `BACKFILL_KEY`(`artifacts_corrupt`), `ODD_KEY`(모르는 값).
- `stopped_variant(path, key, *, stop_reason, identity, spool: bool, run_id: bool)` — SQL로 한 행의 조합을 만든다(6.3 parametrize용).
- `twin_requeue(path, key, now_ms)` — 같은 시드의 사본에 099 `TrackingOutbox(make_outbox_engine(p)).requeue(key, now_ms=now_ms)`(테스트만 제품 엔진).
- `dump_tables(path)` — 세 표 전체를 `mode=ro`로 정렬해 읽은 값. `hold_write_lock(path)`·`hold_shared_read(path)` 컨텍스트, `after_backup(monkeypatch, action)` — `write_verified_backup` 반환 직후 `action()`.
- `delete_mode_outbox(tmp_path) -> Path` — `requeue_outbox` 뒤 평범한 `sqlite3` 연결로 `PRAGMA journal_mode=DELETE`(`("delete",)` 확인)·닫기. 헤더 바이트 18·19 `[1, 1]`.
- `hold_exclusive(path, *, release_after: float)` 컨텍스트 — `check_same_thread=False` 연결로 `BEGIN EXCLUSIVE`를 쥐고, `threading.Timer(release_after, <rollback>)`가 그 시간 뒤 스스로 푼다(종료 시 `cancel`·`join`·`rollback`·`close`).
  잘못된 구현(콜백 없는 `backup`)도 테스트를 멈추게 하지 않고 늦게 **성공**해 시간·결과 단언에서 실패하게 하는 장치다(spec 관찰 11). 테스트 전용 — 제품은 `threading`을 쓰지 않는다. `time.sleep` 없음, 경과는 `time.monotonic()`.
- `REQUEUE_MODULE_IMPORTS`·`requeue_module_imports()` — 1절 표·검사 방식. T1이 만들고 T2·T5가 상수만 바꾼다.

### 6.2 인자·경로 (T1)

| 입력 | 기대 |
|---|---|
| 사용법(parametrize): 인자 없음, `--confirm` 없음, `--confirm` 두 번, `--outbox` 같은 값 두 번, 대소문자만 다른 두 값, 다른 두 경로, `--key` 두 번, `--key` `"A"*32`·`"0"*31`·`"0"*32+"\n"`, `--outbox ""`·`sqlite:///x`·`file:x`·`http://x/y`, `--help`, `--out` 축약, `--delete`, `--finalize`, `--all` | `RequeueRefused(USAGE)`, `open_outbox_read_write`·`check_outbox_path`가 불리지 않음(monkeypatch로 실패하게), 폴더 그대로 |
| `outbox_read_write_uri(Path("/tmp/a b#c&d%e 한.db"))` | `file:/tmp/a%20b%23c%26d%25e%20%ED%95%9C.db?mode=rw` |
| 없는 경로·폴더·아무 바이트 파일 | `OUTBOX_UNAVAILABLE`, 새 파일 없음 |
| 하드 링크가 걸린 outbox | `PATH_REFUSED`, 지문 같음 |
| 심볼릭 링크 outbox(`os.symlink` 실패 시 `pytest.skip`) | `PATH_REFUSED` |
| `SPECIAL_NAME` 닫힌 outbox 열기·닫기 | 성공, 본 파일 sha256 같음(쓰기 없음), delete 모드 사본의 헤더 바이트 18·19 `[1, 1]` 그대로 |
| `delete_mode_outbox` + `hold_exclusive(release_after=10.0)` 동안 `open_outbox_read_write` | `OUTBOX_UNAVAILABLE`, 경과 `< 2 * REQUEUE_BUSY_TIMEOUT_SECONDS + 2.0`(6초), 지문 같음(E2) |
| 의존 | `requeue_module_imports() == REQUEUE_MODULE_IMPORTS`(T1 행 12개), 쓰지 않는 이름 없음, `src/` 역방향 import 0건(`outbox_requeue`·`outbox_inspect` 둘 다 — 114 검사와 같은 규칙), `pyproject.toml`에 `outbox_requeue` 없음 |

### 6.3 자격 (T2)

| 입력 | 기대 |
|---|---|
| `RESOLVED_KEY`·`UPLOAD_KEY` | `RowGuard` 값 그대로, `TableCounts` = 세 표 행 수 |
| `stopped_variant` 7 이유 × 3 식별 × 스풀 유무(42, `run_id`는 식별에 맞춤) | `permanent`·`attempts_exhausted` × `resolved`·`unresolved` × 스풀 없음 4개만 통과. 나머지는 3절 3단계 순서의 첫 이유 |
| `stop_reason` `NULL`·`'future_reason'`, `identity` `'odd'` | `REASON_NOT_ALLOWED` / `IDENTITY_UNCONFIRMED` |
| `PENDING_KEY`·`FINALIZED_KEY`·`state='paused'`·없는 키 | `NOT_STOPPED`×3, `NOT_FOUND` |
| `resolved`+`run_id NULL`, `unresolved`+`run_id`, `attempts='abc'`·`-1`, `updated_ms=1.5` | `INVALID_STORED_DATA` |
| `user_version` 1·3, 스풀 표 삭제, `lease_until_ms` 열 없는 표 | `UNSUPPORTED_SCHEMA` |
| 모든 거절 | outbox 지문 같음, 폴더에 `tracking-outbox-requeue-*` 없음, 실행된 SQL에 `UPDATE`·본문 열 없음(`set_trace_callback`) |

### 6.4 백업 (T3)

| 입력 | 기대 |
|---|---|
| 쓰는 연결이 `wal_autocheckpoint=0`으로 열린 채 `RESOLVED_KEY`의 `updated_ms`를 커밋(`-wal`에만) | 백업의 그 값이 새 값, `integrity_check ok`, `journal_mode delete`, 행 수 같음, 백업 폴더에 `-wal`·`-shm`·`.partial` 없음. 반례: `shutil.copyfile` 사본은 옛 값 |
| 최종 이름·`.partial`과 각각의 `-journal`·`-wal`·`-shm`(8개)이 미리 있음(각각 바이트 `b"stale"`, parametrize) | `BACKUP_FAILED`, `backup_name is None`, 미리 있던 파일 바이트 그대로, 새 이름 0개, outbox 그대로 |
| 반례(제품 함수 밖, 평범한 `sqlite3`): `.partial` 옆 `-wal`·`-journal`을 둔 채 백업·`journal_mode=DELETE` | 그 파일이 사라짐 — 1단계 검사가 필요한 이유(spec 관찰 13) |
| `delete_mode_outbox` + `hold_exclusive(release_after=10.0)` 동안 `write_verified_backup` | `BACKUP_FAILED`, `backup_name`이 `.partial` 이름, 경과 `< 6.0`초, 최종 이름 없음, outbox 지문 같음(E1) |
| `stop_on_busy` 직접: `(sqlite3.SQLITE_BUSY, 1, 2)`·`(sqlite3.SQLITE_LOCKED, 1, 2)` / `(sqlite3.SQLITE_DONE, 0, 2)`·`(sqlite3.SQLITE_OK, 1, 2)` | `sqlite3.OperationalError` / `None` |
| POSIX만(`skipif(os.name == "nt")`): 성공한 백업의 `st_mode & 0o077` | `0`(E3). 제품 코드에 플랫폼 분기 없음 |
| `Connection.backup`이 `sqlite3.OperationalError`(monkeypatch) | `BACKUP_FAILED`, `backup_name`이 `.partial` 이름, outbox 그대로 |
| 검증 실패 주입: 백업 뒤 `.partial`을 반으로 자름 / 행 수 다른 `counts` | `BACKUP_FAILED`, 최종 이름 없음 |
| `Path.hardlink_to`가 `OSError`(monkeypatch) | `BACKUP_FAILED`, 최종 이름 없음 |
| 출력 이름 | `backup_name(RESOLVED_KEY, 9000) == "tracking-outbox-requeue-" + "a"*32 + "-9000.sqlite3"`, 경로·`SECRET` 없음 |

### 6.5 requeue (T4)

| 입력 | 기대 |
|---|---|
| `requeue_one(RESOLVED_KEY, now_ms=9000)` | 그 행만 바뀜: `dump_tables` == `twin_requeue(…, 9000)`의 `dump_tables`. 백업의 그 행은 `stopped`. 사건·스풀 표 같음 |
| `UPLOAD_KEY` | 같은 방식으로 쌍둥이와 같음 |
| `after_backup`: 다른 연결이 `RESOLVED_KEY`를 `create_unconfirmed_limit`·`create_unconfirmed`로 / 099 `requeue` 후 재멈춤(`updated_ms` 변경) / `pending`으로 | `STALE_STATE`, `backup_name` 있음, outbox는 그 변경만 |
| `after_backup`: 다른 연결이 다른 행을 바꿈 | 성공(행 수 비교 안 함) |
| `after_backup`: `hold_write_lock` | `OUTBOX_BUSY`, 2초 안, 행 그대로 |
| delete 모드 사본 + `after_backup`: `hold_shared_read` | `OUTBOX_BUSY`(커밋 잠김), `ROLLBACK` 뒤 행 `stopped` |
| 계약 4절 SQL 원문 | `SET` 절 이름·값이 099 `requeue`의 `values(...)` 이름 집합과 같음(테스트가 `outbox.py` `ast`에서 뽑아 비교) |
| 커밋 결과(E6): 성공 뒤 / delete 모드 `hold_shared_read`로 `COMMIT` 막힘 | 성공: 돌아온 뒤 새 연결에서 행 `pending`·`updated_ms == 9000`. 막힘: `OUTBOX_BUSY`, `backup_name` 있음, `dump_tables`가 `requeue_one` 전과 같음(ROLLBACK 확인) |
| 구조(E6, `ast`): `requeue_one` | `db.close()` 호출이 어떤 `Try`의 `finalbody` 안에 있고, 그 `Try`의 `handlers`에 `sqlite3.Error`를 잡는 것이 있음("`COMMIT` 뒤 거절 없음"은 Claude 검토 항목) |

### 6.6 CLI (T5)

| 입력 | 코드 | 기대 |
|---|---|---|
| 허용 키, `block_network`, 빈 작업 폴더, `SETLISTER_TRACKING_OUTBOX_PATH`=다른 outbox·salt=`SECRET`, `clock_ms=lambda: 9000` | 0 | stdout == `render_requeued(...)`, stderr 빔, 다른 outbox 지문 같음, 작업 폴더 빈 채, 출력에 경로·`SECRET`·`PATH_TOKEN` 없음 |
| 같은 입력 두 번(두 번째는 `not_stopped`) | 0·10 | 두 번째 `mutated: false`, 백업은 하나 |
| 5절 표의 각 거절 | 표 | JSON 키 == `{report_schema, status, reason, mutated, backup_name}` |
| 기본값(`argv=None`·`stdout=None`·실제 `wall_clock_ms`) | 0 | 성공, `requeued_at_ms`가 정수 |
| 의존 | — | `requeue_module_imports() == REQUEUE_MODULE_IMPORTS`, `len == 24`(1절 최종), 쓰지 않는 이름 없음, `threading`·`subprocess` 없음 |
