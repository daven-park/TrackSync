# 114 계약

1~6절은 spec "결정" D1~D11 권고 그대로 **2026-12-23 총괄 승인으로 확정**됐다(`57405e5` 기준, 오프라인 조회 한정). T1~T4의 기준이며 바꿀 때는 이 문서를 먼저 고친다. 7절은 선행 계약과의 관계다.
값·이름·문구·시그니처·SQL 열 목록은 구현에서 그대로 복사한다. 여기 적지 않은 089·094·099·101·102·104·105·106·113 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox_inspect.py` (새 파일) | `INSPECT_BUSY_TIMEOUT_SECONDS`, `OutboxUnavailableError`, `outbox_read_only_uri`, `open_outbox_read_only` | T1 |
| 같은 파일 | `INSPECT_REPORT_SCHEMA`, `UNRECOGNIZED`, `INVALID_VERSION`, `LAST_ERROR_PATTERN`, `InspectRefusal`, `InspectRefused`, `known_value`, `classify_last_error`, `SpoolSummary`, `StoppedRow`, `OutboxInspection`, `render_inspection`, `render_refusal` | T2 |
| 같은 파일 | `INSPECT_DEFAULT_LIMIT`, `INSPECT_MAX_LIMIT`, `SUPPORTED_SCHEMA_VERSIONS`, `READ_COLUMNS`, `read_outbox_inspection` | T3 |
| 같은 파일 | `EXIT_CODES`, `main`, `__main__` | T4 |
| `tests/outbox_inspect_fixtures.py` (새 테스트 도우미) | 6.1절 합성 outbox·지문·끼워 넣기 | T1(만듦), T2~T4(덧붙임) |
| `tests/test_outbox_inspect_open.py` (새, `pytest.mark.integration` — 임시 파일 DB) | 2절, 6.2절 | T1 |
| `tests/test_outbox_inspect_report.py` (새, `pytest.mark.unit` — DB·파일 없음) | 3절, 6.3절 | T2 |
| `tests/test_outbox_inspect_read.py` (새, `pytest.mark.integration`) | 4절, 6.4절 | T3 |
| `tests/test_outbox_inspect_cli.py` (새, `pytest.mark.integration`) | 5절, 6.5절 | T4 |

- `outbox_inspect.py`가 import하는 것(T4 완료 시 **정확히** 이 집합):
  `argparse`, `re`, `sqlite3`, `sys`, `collections.abc`(`Sequence`), `enum`(`StrEnum`), `pathlib`(`Path`), `typing`(`Annotated`·`Literal`·`NoReturn`·`TextIO`), `urllib.parse`(`quote`),
  `pydantic`(`AfterValidator`·`BaseModel`·`ConfigDict`·`Field`·`StrictBool`·`StrictInt`·`ValidationError`·`model_validator`),
  `setlister.tracking.artifacts`(`canonical_json`),
  `setlister.tracking.outbox`(`OUTBOX_SCHEMA_VERSION`·`EventState`·`RowState`·`RunIdentity`·`RunKind`·`StopReason`).
  T1~T3 시점에는 이 집합의 부분집합이다. 구현에 필요 없는 이름은 빼도 되지만 그때는 이 절을 먼저 고친다(Claude 검토).
- **단계별 정확한 import 집합**(2026-12-23 정정 — T2 STOPPED, 아래 "단계별 검사 방식"). 이름은 테스트의 `ast` 표기(`import x` → `"x"`, `from m import n` → `"m.n"`)다. 각 단계는 앞 단계를 그대로 포함한다.

  | 단계 | 집합(앞 단계에 더하는 것) | 크기 |
  |---|---|---|
  | T1 | `"re"`, `"sqlite3"`, `"pathlib.Path"`, `"urllib.parse.quote"` | 4 |
  | T2 | + `"enum.StrEnum"`, `"typing.Annotated"`, `"typing.Literal"`, `"pydantic.AfterValidator"`, `"pydantic.BaseModel"`, `"pydantic.ConfigDict"`, `"pydantic.Field"`, `"pydantic.StrictBool"`, `"pydantic.StrictInt"`, `"pydantic.model_validator"`, `"setlister.tracking.artifacts.canonical_json"`, `"setlister.tracking.outbox.EventState"`, `"setlister.tracking.outbox.RowState"`, `"setlister.tracking.outbox.RunIdentity"`, `"setlister.tracking.outbox.RunKind"`, `"setlister.tracking.outbox.StopReason"` | 20 |
  | T3 | + `"pydantic.ValidationError"`, `"setlister.tracking.outbox.OUTBOX_SCHEMA_VERSION"` | 22 |
  | T4 | + `"argparse"`, `"sys"`, `"collections.abc.Sequence"`, `"typing.NoReturn"`, `"typing.TextIO"` (= 위 최종 집합) | 27 |

  - `from __future__ import annotations`(`"__future__.annotations"`)·`typing.Self`는 어느 단계에도 없다. `model_validator(mode="after")` 메서드의 반환 주석은 따옴표 클래스 이름(`-> "SpoolSummary"`)으로 쓴다.
  - 어떤 단계에서 표에 없는 이름이 꼭 필요하거나 표의 이름이 그 단계에 쓰이지 않으면(ruff `F401`) 표를 고치지 말고 멈추고 보고한다(Claude가 이 표를 먼저 고친다).
- **단계별 검사 방식**: 정확한 집합은 도우미 상수 `INSPECT_MODULE_IMPORTS`(6.1) **한 곳**에 문자 그대로 적고, 모든 import 테스트가 `==`로 비교한다. T2·T3·T4는 각자 이 상수를 자기 단계의 집합으로 바꾼다(도우미 파일은 매 태스크 수정 파일이다).
  T1 테스트(`test_outbox_inspect_open.py::test_open_module_imports_and_dependency_direction`)는 T2에서 **딱 두 곳만** 바뀐다: `from outbox_inspect_fixtures import LIVE_KEY, …` 한 문장에 `INSPECT_MODULE_IMPORTS`를 더하고(ruff isort 순서·format 줄바꿈은 따름), `assert imports == {"re", "sqlite3", "pathlib.Path", "urllib.parse.quote"}` 한 줄을 `assert imports == INSPECT_MODULE_IMPORTS`로 바꾼다.
  집합 계산·쓰지 않는 이름 검사·`immutable`/`nolock` 원문 검사·역방향 import 검사는 그대로 둔다. 그 뒤 T3·T4는 `test_outbox_inspect_open.py`·`test_outbox_inspect_report.py`를 고치지 않는다(상수만 바뀌므로 필요 없다).
- **그 밖은 import하지 않는다.** 특히 `os`(환경 없음), `time`·`datetime`(시계 없음), `json`(출력은 `canonical_json`만), `logging`, `httpx`·`socket`·`urllib.request`·`http`, `sqlalchemy`,
  `setlister.tracking`의 `rest`·`sender`·`uploader`·`lifecycle`·`recorder`·`spool`·`batch`·`config`·`keys`·`payload`, `setlister.pipeline`·`api`·`ingest`·`db`.
- **쓰지 않는 이름**(모듈 `ast`에 `Name`·`Attribute`로 나타나지 않음): `make_outbox_engine`, `ensure_outbox_schema`, `TrackingOutbox`, `resolve_outbox_path`, `OUTBOX_METADATA`, `immutable`, `nolock`.
  (`immutable`·`nolock`은 문자열 안에도 없다 — 모듈 원문 검사.)
- **의존 방향**: `src/setlister/**`의 다른 어떤 모듈도 `setlister.tracking.outbox_inspect`를 import하지 않는다(T1·T4 테스트가 `ast`로 확인). `pyproject.toml` 진입점은 추가하지 않는다. `tests/test_architecture.py`는 고치지 않는다.
- 모듈은 시계·난수·환경 변수·네트워크·로그를 쓰지 않는다. 파일은 2절 연결로만 열고 **SELECT·`PRAGMA user_version`·`PRAGMA table_info`·`PRAGMA query_only=ON`·`BEGIN`·`ROLLBACK`만** 실행한다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`는 pyproject 제외 규칙). 새 의존성·락파일 변경 없음.

## 2. 읽기 전용 열기 (T1)

```python
INSPECT_BUSY_TIMEOUT_SECONDS = 2.0


class OutboxUnavailableError(Exception):
    """The outbox could not be opened read-only; the message never carries the path."""


def outbox_read_only_uri(path: Path) -> str: ...
def open_outbox_read_only(path: Path) -> sqlite3.Connection: ...
```

`outbox_read_only_uri(path)`(113 contract 4절 `read_only_uri`와 같은 규칙):

1. `posix = path.as_posix()`. `/`로 시작하지 않으면 앞에 `/`를 붙인다(Windows `C:/…` → `/C:/…`).
2. `"file:" + quote(posix, safe="/:") + "?mode=ro"`. 다른 질의 인자(`immutable`·`nolock`·`cache`·`vfs`)를 붙이지 않는다.

`open_outbox_read_only(path)` 규칙(순서대로):

1. `resolved = path.resolve(strict=True)`. `OSError`·`ValueError`이거나 `resolved.is_file()`이 거짓이면 `raise OutboxUnavailableError("tracking outbox is unavailable") from None`.
2. `db = sqlite3.connect(outbox_read_only_uri(resolved), uri=True, isolation_level=None, timeout=INSPECT_BUSY_TIMEOUT_SECONDS)`.
3. `db.execute("PRAGMA query_only=ON")`, 그리고 `db.execute("SELECT count(*) FROM sqlite_master").fetchone()`(DB 아닌 파일은 여기서 실패).
4. 2·3단계의 `sqlite3.Error`는 연결이 있으면 닫고 `raise OutboxUnavailableError("tracking outbox is unavailable") from None`.
5. 성공이면 연결을 돌려준다. 닫는 것은 호출자다. `journal_mode`·`synchronous`·`foreign_keys`·`busy_timeout` PRAGMA를 걸지 않는다(제품 엔진과 다름, spec 관찰 1).

- 오류 문구는 하나뿐이고 경로·SQLite 메시지를 담지 않는다.
- 보장(AC-1): 없는 경로·폴더·DB 아닌 파일은 파일을 만들지 않는다. 열린 연결의 쓰기는 `sqlite3.OperationalError`다. 닫힌 WAL 파일에서 SQLite가 만드는 `<이름>-shm`·`<이름>-wal`(0 B)은 D2의 문서화된 부작용이다.

## 3. 보고서 모델·분류·렌더링 (T2)

```python
INSPECT_REPORT_SCHEMA = "1"
UNRECOGNIZED = "unrecognized"
INVALID_VERSION = "invalid"

LAST_ERROR_PATTERN = re.compile(
    r"MLflow (?:get_experiment|create_experiment|search_runs|create_run|log_batch|update_run|set_tag|upload_artifact)"
    r" failed: (?:transient|permanent|unknown_outcome)(?: \(HTTP [1-5][0-9]{2}\))?(?: [A-Z_]{1,64})?"
    r"|unexpected [A-Za-z_][A-Za-z0-9_]{0,63}"
    r"|run creation unconfirmed|BatchLimitError|error_redacted"
    r"|permanent|attempts_exhausted|payload_invalid|create_unconfirmed_limit"
    r"|artifacts_absent|artifacts_unsupported_version|artifacts_corrupt"
)


class InspectRefusal(StrEnum):
    USAGE = "usage"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    INVALID_STORED_DATA = "invalid_stored_data"


class InspectRefused(Exception):
    def __init__(self, reason: InspectRefusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


def known_value[E: StrEnum](
    value: object, allowed: type[E]
) -> E | Literal["unrecognized"]: ...  # PEP 695, db/models.py `_str_enum`과 같은 형식
def classify_last_error(value: object) -> str | None: ...
```

- `known_value(value, allowed)`: `value`가 `str`이고 `allowed`의 값 중 하나면 그 멤버, 그 밖(`None`·비문자열·다른 문자열·대소문자 다름·앞뒤 공백)은 `"unrecognized"`.
- `classify_last_error(value)`: `None`이면 `None`. `str`이고 `LAST_ERROR_PATTERN.fullmatch(value)`면 `value` 그대로. 그 밖(비문자열 포함)은 `"unrecognized"`. `re.match`·`search`가 아니라 **`fullmatch`**다(끝 줄바꿈도 거절).
- 허용 목록은 문자 그대로 고정하고, 테스트가 094 `rest.Operation`·`FailureKind` 값, 099 `StopReason` 값, `sender.UNCONFIRMED_ERROR`와 같은지 확인한다(제품 모듈은 `rest`·`sender`를 import하지 않는다).

```python
NonNegativeInt = Annotated[StrictInt, Field(ge=0)]
AnalysisKey = Annotated[
    str, AfterValidator(_check_key)
]  # re.fullmatch(r"[0-9a-f]{32}", value) 아니면 ValueError("analysis key must be 32 lowercase hex characters")


class SpoolSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    present: StrictBool
    size_bytes: NonNegativeInt | None
    artifact_schema_version: str | None  # "[1-9][0-9]{0,7}" 또는 "invalid"


class StoppedRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    analysis_key: AnalysisKey
    run_kind: RunKind | Literal["unrecognized"]
    stop_reason: StopReason | Literal["unrecognized"]
    identity: RunIdentity | Literal["unrecognized"]
    run_id_present: StrictBool
    attempts: NonNegativeInt
    create_attempts: NonNegativeInt
    duplicate_count: NonNegativeInt
    last_error: str | None
    created_ms: NonNegativeInt
    updated_ms: NonNegativeInt
    pending_events: NonNegativeInt
    terminal_event: EventState | Literal["absent", "unrecognized"]
    spool: SpoolSummary


class OutboxInspection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    schema_version: Literal[1, 2]
    limit: Annotated[StrictInt, Field(ge=1, le=1000)]
    truncated: StrictBool
    rows_by_state: dict[str, NonNegativeInt]
    stopped_by_reason: dict[str, NonNegativeInt]
    stopped_spool_count: NonNegativeInt
    stopped_spool_bytes: NonNegativeInt
    stopped: tuple[StoppedRow, ...]
```

모델 검사(`model_validator(mode="after")`, 실패는 `ValueError` → `ValidationError`):

| 모델 | 조건 |
|---|---|
| `SpoolSummary` | `present`가 참이면 `size_bytes`·`artifact_schema_version`이 둘 다 `None`이 아니고, 버전은 `re.fullmatch(r"[1-9][0-9]{0,7}", v)` 또는 `"invalid"`. 거짓이면 둘 다 `None` |
| `StoppedRow` | `last_error`가 `None`이거나 `"unrecognized"`이거나 `LAST_ERROR_PATTERN.fullmatch` |
| `OutboxInspection` | `rows_by_state` 키 집합 == `{s.value for s in RowState} | {"unrecognized"}`, `stopped_by_reason` 키 집합 == `{r.value for r in StopReason} | {"unrecognized"}`, `sum(stopped_by_reason.values()) == rows_by_state["stopped"]`, `len(stopped) <= limit`, `truncated == (rows_by_state["stopped"] > len(stopped))`, `stopped_spool_count <= rows_by_state["stopped"]` |

```python
def render_inspection(inspection: OutboxInspection) -> bytes: ...
def render_refusal(reason: InspectRefusal) -> bytes: ...
```

- `render_inspection(i)` = `canonical_json({"report_schema": INSPECT_REPORT_SCHEMA, "status": "ok", **i.model_dump(mode="json")})`(104: 정렬 키·들여쓰기 2·ASCII·끝 줄바꿈). 최상위 키는 **정확히**
  `{report_schema, status, schema_version, limit, truncated, rows_by_state, stopped_by_reason, stopped_spool_count, stopped_spool_bytes, stopped}`, `stopped`의 원소 키는 `StoppedRow` 필드 14개, `spool` 키는 3개다.
- `render_refusal(r)` = `canonical_json({"reason": r.value, "report_schema": INSPECT_REPORT_SCHEMA, "status": "refused"})`.
- 출력에 없는 것: 경로·파일 이름·salt·`opening_tags`·`run_name`·`run_id` 값·`artifact_uri`·`lease_owner`·사건·스풀 본문·`sha256`·예외 문구·시각 "지금".

## 4. 스냅샷 읽기 (T3)

```python
INSPECT_DEFAULT_LIMIT = 100
INSPECT_MAX_LIMIT = 1000
SUPPORTED_SCHEMA_VERSIONS = (1, OUTBOX_SCHEMA_VERSION)  # (1, 2)
READ_COLUMNS: dict[str, frozenset[str]] = {
    "tracking_outbox_runs": frozenset(
        {
            "analysis_key",
            "run_kind",
            "state",
            "stop_reason",
            "identity",
            "run_id",
            "attempts",
            "create_attempts",
            "duplicate_count",
            "last_error",
            "created_ms",
            "updated_ms",
        }
    ),
    "tracking_outbox_events": frozenset({"analysis_key", "seq", "kind", "state"}),
    "tracking_outbox_artifacts": frozenset({"analysis_key", "artifact_schema_version", "size_bytes"}),
}


def read_outbox_inspection(db: sqlite3.Connection, *, limit: int) -> OutboxInspection: ...
```

규칙(순서대로):

1. `limit`이 `bool`이거나 `int`가 아니거나 `1..INSPECT_MAX_LIMIT` 밖이면 `raise ValueError("inspection limit must be within 1..1000")`(DB에 닿기 전).
2. `db.execute("BEGIN")`. 이후 전부 `try`, `finally`에서 `db.in_transaction`이면 `db.execute("ROLLBACK")`. **쓰기·`COMMIT` 없음.** 연결은 닫지 않는다(호출자).
3. `version = db.execute("PRAGMA user_version").fetchone()[0]`. `SUPPORTED_SCHEMA_VERSIONS`에 없으면 `InspectRefused(UNSUPPORTED_SCHEMA)`.
4. 확인할 표: 버전 1이면 `runs`·`events`, 2면 셋 다. 표마다 `{row[1] for row in db.execute(f"PRAGMA table_info({table})")}`(표 이름은 `READ_COLUMNS`의 상수만)가 `READ_COLUMNS[table]`을 포함하지 않으면(표 없음 = 빈 집합 포함) `InspectRefused(UNSUPPORTED_SCHEMA)`.
5. 상태 합계: `SELECT state, count(*) FROM tracking_outbox_runs GROUP BY state`. `known_value(state, RowState)`로 묶어 더한다. 모든 `RowState` 값과 `"unrecognized"`를 0으로 채운다.
6. 이유 합계: `SELECT stop_reason, count(*) FROM tracking_outbox_runs WHERE state = 'stopped' GROUP BY stop_reason`. `known_value(…, StopReason)`(`NULL` 포함 모르는 값은 `"unrecognized"`), 0으로 채움.
7. 스풀 합계(버전 2만, 1이면 `(0, 0)`):
   `SELECT count(a.analysis_key), coalesce(sum(a.size_bytes), 0) FROM tracking_outbox_runs r JOIN tracking_outbox_artifacts a ON a.analysis_key = r.analysis_key WHERE r.state = 'stopped'`.
   둘 중 하나라도 `int`가 아니면(`sum`이 실수가 된 경우 — spec 관찰 8) `InspectRefused(INVALID_STORED_DATA)`.
8. 목록(버전 2; 열 순서·필터·정렬·`LIMIT ?`는 그대로, 공백·줄바꿈은 자유):

   ```sql
   SELECT r.analysis_key, r.run_kind, r.stop_reason, r.identity, r.run_id IS NOT NULL,
          r.attempts, r.create_attempts, r.duplicate_count, r.last_error, r.created_ms, r.updated_ms,
          (SELECT count(*) FROM tracking_outbox_events e
            WHERE e.analysis_key = r.analysis_key AND e.state = 'pending'),
          (SELECT e.state FROM tracking_outbox_events e
            WHERE e.analysis_key = r.analysis_key AND e.kind = 'terminal' ORDER BY e.seq LIMIT 1),
          a.analysis_key IS NOT NULL, a.size_bytes, a.artifact_schema_version
   FROM tracking_outbox_runs r
   LEFT JOIN tracking_outbox_artifacts a ON a.analysis_key = r.analysis_key
   WHERE r.state = 'stopped'
   ORDER BY r.updated_ms, r.analysis_key
   LIMIT ?
   ```

   버전 1은 마지막 세 열을 `0, NULL, NULL`로 바꾸고 `LEFT JOIN` 줄을 뺀 같은 문장이다. 매개변수는 `(limit,)`.
9. 행마다 `StoppedRow(...)`: `run_kind`·`stop_reason`·`identity`는 `known_value`, `run_id_present = (값 == 1)`, `last_error = classify_last_error(값)`,
   `terminal_event`는 `None`이면 `"absent"`, 아니면 `known_value(값, EventState)`, `spool`은 존재 열이 `1`이면 `SpoolSummary(present=True, size_bytes=값, artifact_schema_version=값 if 문자열이고 버전 정규식 fullmatch else "invalid")`, 아니면 `SpoolSummary(present=False, size_bytes=None, artifact_schema_version=None)`.
   정수 열은 변환하지 않고 그대로 넣는다(`strict`가 문자열·실수·음수를 거절).
10. `OutboxInspection(schema_version=version, limit=limit, truncated=rows_by_state["stopped"] > len(rows), …)`.
11. 9·10단계의 `ValidationError`는 `raise InspectRefused(INVALID_STORED_DATA) from None`. `sqlite3.Error`는 잡지 않는다(호출자가 `OUTBOX_UNAVAILABLE`로 바꿈).

- 읽기 상한: 표 훑기 둘(합계)과 목록 `limit`행. 본문 열은 어떤 문장에도 나오지 않는다(6.4절 추적 콜백 검사).
- 보장(AC-3): 2~10단계가 한 읽기 트랜잭션이라 합계와 목록이 같은 순간이다. 쓰는 쪽의 열린 쓰기 트랜잭션은 이 읽기를 막지 않는다(WAL, spec 관찰 1).

## 5. CLI (T4)

```python
EXIT_CODES: dict[InspectRefusal | None, int] = {
    None: 0,  # ok (멈춘 행 0개 포함)
    InspectRefusal.INVALID_STORED_DATA: 4,
    InspectRefusal.UNSUPPORTED_SCHEMA: 5,
    InspectRefusal.OUTBOX_UNAVAILABLE: 6,
    InspectRefusal.USAGE: 64,
}


def main(argv: Sequence[str] | None = None, *, stdout: TextIO | None = None) -> int: ...


if __name__ == "__main__":
    raise SystemExit(main())
```

명령: `python -m setlister.tracking.outbox_inspect --outbox PATH [--limit N]`.

`main` 규칙(순서대로; 각 단계의 거절은 `render_refusal(reason).decode("ascii")`를 출력에 한 번 쓰고 표의 코드를 돌려준다):

1. 출력은 `stdout`이 `None`이면 `sys.stdout`. 인자 해석은 `error`가 `InspectRefused(USAGE)`를 던지는 `argparse.ArgumentParser` 하위 클래스(`add_help=False`, `allow_abbrev=False`)로:
   `--outbox`(필수 문자열, `action="append"`), `--limit`(`type=int`, 기본 `INSPECT_DEFAULT_LIMIT`). `argv`가 `None`이면 `sys.argv[1:]`.
   `--outbox`가 두 번 이상 나오면(같은 경로든 다른 경로든) `USAGE`다 — argparse 기본(마지막 값 채택)을 쓰지 않아 "명시한 outbox 하나만"을 지킨다(2026-12-23 spec-verify 정정, `b730248` 구현 그대로·제품 변경 없음).
   `limit`이 `1..INSPECT_MAX_LIMIT` 밖이거나, `outbox`가 빈 문자열이거나 `sqlite:`·`file:`로 시작하거나 `://`를 담으면 `USAGE`. 모르는 옵션(`--requeue`·`--delete`·`--finalize`·`--help` 등)도 `USAGE`. 파일을 건드리기 전이다.
2. `db = open_outbox_read_only(Path(outbox))`. `OutboxUnavailableError` → `OUTBOX_UNAVAILABLE`.
3. `try: inspection = read_outbox_inspection(db, limit=limit)`, `sqlite3.Error` → `OUTBOX_UNAVAILABLE`(`from None`), `InspectRefused`는 그 이유대로. `finally: db.close()`.
4. `output.write(render_inspection(inspection).decode("ascii"))`, `0`.

- 환경 변수·추적 설정(salt)·시계를 읽지 않는다. stderr에 쓰지 않는다. 위에 적은 예외만 잡는다(그 밖은 결함이므로 그대로 올라간다).
- Windows 텍스트 모드 stdout의 `\r\n` 변환은 113 검증 기록 관찰과 같다(운영 대상 Linux에서는 없음).

## 6. 테스트 입력과 기대값

### 6.1 도우미 `tests/outbox_inspect_fixtures.py`

- 다시 내보내기(import만, 원본 수정 금지): `tracking_spool_fixtures`의 `outbox_at`·`make_v1_outbox`·`seed_v1_rows`·`opening_and_terminal`, `tracking_artifact_fixtures`의 `live_full_artifacts`·`backfill_artifacts`·`LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`,
  `backfill_fixtures`의 `SECRET`·`PATH_TOKEN`·`SPECIAL_NAME`·`fingerprint`·`block_network`.
- `PENDING_KEY = "c" * 32`, `FINALIZED_KEY = "d" * 32`, `ODD_KEY = "e" * 32`, `CLAIM_OWNER = "9" * 32`(099 `claim_next`는 32자 소문자 hex 소유자만 받는다. 아래 표의 `claim_next(now_ms=…)`는 모두 `claim_next(CLAIM_OWNER, now_ms=…)`).
- `seed_inspection_outbox(path: Path) -> None` — 제품 API(`outbox_at` → `TrackingOutbox`)로 만들고 닫는다. 아래 표 그대로(시각은 `now_ms`):

| 키 | 만드는 방법 | 결과 상태 |
|---|---|---|
| `LIVE_KEY` | `live_full_artifacts()` 사실로 `add_terminal(…, now_ms=1000, artifact_spool=encode_artifact_facts(…))` → `claim_next(now_ms=1001)` → `set_run_id(MlflowRun(run_id="f"*32, start_time=1, artifact_uri=f"mlflow-artifacts:/1/{SECRET}/artifacts"), duplicate_count=0, now_ms=1002)` → `record_failure(PERMANENT, "MLflow log_batch failed: permanent (HTTP 403)", now_ms=4000)` | `stopped/permanent`, `resolved`, 시도 1, 대기 사건 1, 종료 `pending`, 스풀 4857 B·`"1"` |
| `UPLOAD_KEY` | `register(opening_and_terminal(live_full_artifacts(), UPLOAD_KEY)[0], now_ms=2000)` → SQL `attempts=47` → `claim_next(now_ms=2001)` → `record_failure(TRANSIENT, "unexpected RuntimeError", now_ms=3000)` | `stopped/attempts_exhausted`, `unresolved`, 시도 48, 대기 0, 종료 `absent`, 스풀 없음 |
| `BACKFILL_KEY` | `backfill_artifacts()` 사실로 스풀 포함 `add_terminal(now_ms=2500)` → `claim_next(now_ms=2501)` → `stop(ARTIFACTS_CORRUPT, "artifacts_corrupt", now_ms=5000)` | `stopped/artifacts_corrupt`, `unresolved`, 시도 0, 스풀 3434 B·`"1"` |
| `ODD_KEY` | `register(opening_and_terminal(live_full_artifacts(), ODD_KEY)[0], now_ms=2600)`(`PENDING_KEY`·`FINALIZED_KEY`도 같은 방식) 뒤 SQL: `state='stopped'`, `stop_reason='future_reason'`, `run_kind='future'`, `identity='odd'`, `last_error=f"C:\\Users\\{SECRET}\\{PATH_TOKEN}.db"`, `updated_ms=5000` | 모두 `unrecognized`, 스풀 없음 |
| `PENDING_KEY` | `register(now_ms=2700)` | `pending`(목록 밖) |
| `FINALIZED_KEY` | `register(now_ms=2800)` 뒤 SQL `state='finalized'` | `finalized`(목록 밖) |

  모든 행에 SQL로 `opening_tags = json.dumps({"tracksync.note_free": SECRET})`, `run_name = f"analysis-{SECRET}"`, `lease_owner = SECRET`(멈춘 행은 리스가 비어 있으므로 강제로 채움)을 넣고, 스풀 본문은 원래대로 둔다(본문에는 104 사실의 합성 값). 시각 계산이 위 표와 다르면 표를 기준으로 테스트를 맞추지 말고 멈추고 보고한다(실제 크기 4857·3434는 spec 관찰 9 probe 값).
- 기대 목록 순서(`updated_ms`, 키): `UPLOAD_KEY`(3000) → `LIVE_KEY`(4000) → `BACKFILL_KEY`(5000) → `ODD_KEY`(5000, `"2"*32 < "e"*32`).
  기대 합계: `rows_by_state = {"pending": 1, "stopped": 4, "finalized": 1, "unrecognized": 0}`, `stopped_by_reason`은 `permanent`·`attempts_exhausted`·`artifacts_corrupt`·`unrecognized` 각 1·나머지 0, `stopped_spool_count = 2`, `stopped_spool_bytes = 8291`.
- `closed_outbox(tmp_path, name=SPECIAL_NAME) -> Path`: `tmp_path / name`에 위 시드 후 엔진을 닫은 파일(WAL, 보조 파일 없음 확인).
- `inject_on(db, prefix, action)`: `db.set_trace_callback`으로 `sql.lstrip().startswith(prefix)`인 **첫** 문장에서 `action()`을 한 번 부른다(spec 관찰 5: 두 번째 문장에 끼움).
- `traced(db) -> list[str]`: 실행된 SQL 문장 목록을 모으는 추적 콜백.
- (T2가 더함, 2026-12-23 정정) `INSPECT_MODULE_IMPORTS: frozenset[str]` — 1절 "단계별 정확한 import 집합" 표의 **현재 단계** 집합을 `frozenset({...})` 문자 그대로(합집합 계산 없이) 적은 상수. T2는 20개, T3은 22개, T4는 27개로 바꾼다. `__all__`에 더한다.
- (T2가 더함) `inspect_module_imports() -> frozenset[str]`: `Path(__file__).parents[1] / "src/setlister/tracking/outbox_inspect.py"`를 `ast`로 읽어 T1 테스트와 같은 규칙(`ast.Import` → `alias.name`, `ast.ImportFrom` → `f"{node.module}.{alias.name}"`)으로 모은 집합. T2·T3·T4의 import 테스트가 `inspect_module_imports() == INSPECT_MODULE_IMPORTS`로 쓴다.
  소스 파일을 읽는 것은 `tests/test_architecture.py`(unit)와 같으므로 T2 unit 테스트의 "DB·파일 없음"(데이터 파일을 만들거나 읽지 않음)에 어긋나지 않는다.

### 6.2 열기 (T1, integration)

| 입력 | 기대 |
|---|---|
| `outbox_read_only_uri(Path("/tmp/a b#c&d%e 한.db"))`, `outbox_read_only_uri(Path("C:/x y/o.db"))` | `file:/tmp/a%20b%23c%26d%25e%20%ED%95%9C.db?mode=ro`, `file:/C:/x%20y/o.db?mode=ro` (두 입력 모두 Windows·Linux에서 `as_posix()`가 같아 플랫폼별 `skipif`가 필요 없다) |
| `closed_outbox` + `open_outbox_read_only` → `SELECT count(*) … state='stopped'` | 4. `INSERT`·`UPDATE`·`PRAGMA journal_mode=DELETE`가 `sqlite3.OperationalError`. 닫은 뒤 본 파일 `fingerprint` 항목(크기·mtime·sha256) 같음, 새 항목은 `<이름>-shm`·`<이름>-wal`(크기 0)뿐 |
| 없는 경로, `tmp_path` 폴더, 아무 바이트 파일 | `OutboxUnavailableError`, `str(exc) == "tracking outbox is unavailable"`, 경로 문자열 없음, 폴더 목록 그대로(새 파일 없음) |
| 반례: `sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)`로 `SELECT … FROM tracking_outbox_runs` | `sqlite3.OperationalError`, 폴더에 `#` 앞까지의 이름(`sp ace `로 시작)인 새 파일이 생김 — 이스케이프가 필요한 이유 고정 |
| 반례: 제품 엔진 | (a) 없는 경로에 `make_outbox_engine` + 연결 한 번 → 파일 생김. (b) `closed_outbox`를 `journal_mode=DELETE`로 바꾼 사본에 `TrackingOutbox(make_outbox_engine(p)).snapshot(LIVE_KEY)` → 본 파일 sha256 바뀜. (c) v1 파일에 `ensure_outbox_schema` → `user_version` 2·스풀 표 생김. (d) 다른 연결이 `BEGIN IMMEDIATE`를 잡은 동안 `make_outbox_engine(p, busy_timeout_seconds=0.2)`의 `snapshot` → `OperationalError`, 같은 순간 `open_outbox_read_only` 읽기는 성공 |
| 의존 | 모듈 import 집합 == T1 시점 집합(`re`·`sqlite3`·`pathlib.Path`·`urllib.parse.quote` — T1 커밋 `fb4a487`의 문자 그대로. T2부터는 같은 줄이 `== INSPECT_MODULE_IMPORTS`, 1절 "단계별 검사 방식"), 1절 "쓰지 않는 이름" 없음, `src/setlister/**` 어디도 이 모듈을 import하지 않음(`ast`) |

### 6.3 보고서 (T2, unit — DB·파일 없음)

| 입력 | 기대 |
|---|---|
| `classify_last_error` 통과(parametrize): `MLflow log_batch failed: permanent (HTTP 403)`, `MLflow create_run failed: unknown_outcome`, `MLflow search_runs failed: transient (HTTP 503) TEMPORARILY_UNAVAILABLE`, `unexpected RuntimeError`, `run creation unconfirmed`, `BatchLimitError`, `error_redacted`, `StopReason` 값 7개 | 입력 그대로 |
| `classify_last_error` 거절: `C:\Users\SECRET\x.db`, `/home/SECRET/x`, `SECRET`, `x`, `MLflow log_batch failed: permanent (HTTP 403)\n`, `MLflow drop_table failed: permanent`, `unexpected Runtime Error`, `"a" * 201`, `3`, `b"x"` | `"unrecognized"`; `None` → `None` |
| 허용 목록 일치 | 패턴 원문에서 뽑은 연산 이름 집합 == `{o.value for o in Operation}`, 종류 집합 == `{k.value for k in FailureKind}`, 이유 집합 == `{r.value for r in StopReason}`, `UNCONFIRMED_ERROR == "run creation unconfirmed"`(테스트만 `rest`·`sender` import) |
| `known_value` | 각 열거형의 모든 값 → 그 멤버, `None`·`3`·`"Permanent"`·`" permanent"`·`"future_reason"` → `"unrecognized"` |
| 모델 거절(parametrize) | 키 `"A"*32`·`"0"*31`·`"0"*32+"\n"`·`SECRET`, 정수 `-1`·`"3"`·`3.0`·`True`, `SpoolSummary(present=True, size_bytes=None, …)`·`(present=False, size_bytes=1, …)`·버전 `"01"`, `last_error="C:\\x"`, 합계 키 누락·추가, `sum(이유) != stopped`, `truncated` 불일치 → `ValidationError` |
| `render_inspection`(6.1 기대값으로 직접 만든 모델) | `json.loads` 키 셋이 3절과 정확히 같음, `render_inspection(x) == render_inspection(x)`이고 `canonical_json(json.loads(출력)) == 출력`, ASCII·끝 `\n`, `SECRET`·`PATH_TOKEN`·`mlflow`·`opening_tags`·`artifact_uri`·`sha256` 없음 |
| 멈춘 행 0개 모델 | 모델 `stopped == ()`(필드가 `tuple`), 렌더링한 JSON의 `stopped == []`, `truncated is False`, 합계 0 채움 |
| `render_refusal(r)`(모든 r) | `json.loads == {"reason": r.value, "report_schema": "1", "status": "refused"}` |
| 의존 | `inspect_module_imports() == INSPECT_MODULE_IMPORTS`(T2 집합 20개, 1절 표). 같은 태스크에서 `test_outbox_inspect_open.py`의 집합 줄을 상수로 바꾼다(1절 "단계별 검사 방식") |

- 모델은 `strict`이므로 테스트·`expected_inspection()`은 열거 필드에 **열거 멤버**(`RunKind.LIVE` 등) 또는 `"unrecognized"`/`"absent"`를 넣는다. 값 문자열(`"live"`)은 `ValidationError`다(2026-12-23 scratchpad probe로 확인).

### 6.4 스냅샷 읽기 (T3, integration)

| 입력 | 기대 |
|---|---|
| `closed_outbox` → `read_outbox_inspection(db, limit=100)` | 6.1 기대 순서·합계. 행 값: `LIVE_KEY` 위 표 그대로(`run_id_present=True`, `last_error` 원문), `UPLOAD_KEY` `last_error="unexpected RuntimeError"`, `BACKFILL_KEY` `last_error="artifacts_corrupt"`, `ODD_KEY` 열거 셋·`last_error` 모두 `"unrecognized"`. `schema_version == 2`, `truncated is False`. 읽은 뒤 `db.in_transaction is False` |
| `limit=2` | 목록 = 앞 두 행, `truncated is True`, 합계는 limit 100과 같음 |
| `limit` `0`·`1001`·`True`·`2.0` | `ValueError`, 실행된 SQL 0개(`traced`) |
| v1: `make_v1_outbox` + `seed_v1_rows` | `schema_version == 1`, 멈춘 행 `UPLOAD_KEY`(`last_error="unrecognized"` — 도우미 문구 `"x"`), 스풀 `present=False`, `stopped_spool_count == 0`. 닫은 뒤 본 파일 sha256 같음, `user_version` 여전히 1, 스풀 표 여전히 없음 |
| 빈 SQLite 파일(버전 0), `user_version=3`, v2에서 `tracking_outbox_artifacts` 삭제, `tracking_outbox_runs`에서 `last_error` 열 없는 표 | `InspectRefused`, `.reason == UNSUPPORTED_SCHEMA` |
| 변조: 키 `SECRET`, `attempts='abc'`, `attempts=-1`, `created_ms=1.5`, `size_bytes='abc'`(합계 실수) | `InspectRefused(INVALID_STORED_DATA)`, 예외 문구 == `"invalid_stored_data"` |
| 변조: `artifact_schema_version='v2'` / `size_bytes=1` | 그 행 버전 `"invalid"` / 크기 `1`(저장값 그대로 — D7 반례 고정) |
| 일관성: `inject_on(db, "SELECT r.analysis_key", 다른 연결로 BACKFILL_KEY를 pending으로 커밋)` | 결과는 끼우기 전과 같음(멈춘 행 4, 목록 4). 같은 연결로 다시 읽으면 3 |
| 쓰는 쪽 열림: 다른 연결 `BEGIN IMMEDIATE` + `UPDATE`(커밋 안 함) 중 읽기 | 성공, 커밋 안 된 변경 안 보임, 대기 없이 끝남(`timeout` 2초 안) |
| 읽은 SQL(`traced`) | 모든 문장이 `BEGIN`·`ROLLBACK`·`PRAGMA user_version`·`PRAGMA table_info(`·`SELECT`로 시작하고, `opening_tags`·`run_name`·`artifact_uri`·`lease_owner`·`body`·`sha256`·`event_id` 문자열이 어느 문장에도 없음. `run_id`는 `run_id IS NOT NULL`로만 나타남 |
| 의존 | `inspect_module_imports() == INSPECT_MODULE_IMPORTS`(T3이 상수를 22개 집합으로 바꿈). T1·T2 테스트 파일은 고치지 않는다 |

### 6.5 CLI (T4, integration)

| 입력 | 종료 코드 | 기대 |
|---|---|---|
| `--outbox <closed_outbox>`, `block_network`, `monkeypatch.chdir(빈 폴더)`, `SETLISTER_TRACKING_OUTBOX_PATH`·`SETLISTER_TRACKING_SALT`를 다른 값으로 설정 | 0 | stdout == `render_inspection(read_outbox_inspection(...))`과 같은 바이트(같은 파일을 다시 열어 계산), stderr 빔, 본 파일 지문 같음, 작업 폴더 빈 채, salt·경로·`SECRET` 없음 |
| 같은 파일 두 번 실행 | 0·0 | 두 출력 같음(시계 없음) |
| `--limit 1` | 0 | 목록 1행, `truncated: true` |
| 없는 경로 / 폴더 / DB 아닌 파일 | 6 | `outbox_unavailable`, 파일 생기지 않음 |
| 버전 3 파일 | 5 | `unsupported_schema` |
| 키 변조 파일 | 4 | `invalid_stored_data` |
| 읽기 중 SQLite 오류(`read_outbox_inspection`을 `sqlite3.OperationalError`를 내는 함수로 monkeypatch) | 6 | `outbox_unavailable`, 연결 닫힘 |
| 사용법(parametrize): 인자 없음, `--outbox` 값 없음, `--outbox ""`, `sqlite:///x.db`, `file:x.db`, `http://x/y`, `--limit 0`, `--limit 1001`, `--limit x`, `--requeue LIVE_KEY`, `--delete`, `--finalize`, `--help`, `--out` 축약 | 64 | `usage`, stderr 빔, `open_outbox_read_only`가 불리지 않음(monkeypatch로 실패하게 해 둠) |
| `--outbox` 반복: 같은 경로 두 번, 다른 경로 두 번(2026-12-23 spec-verify 정정) | 64 | `usage`, stderr 빔, 파일을 열지 않음. **커밋된 테스트 없음** — `b730248` 구현 동작을 문서화한 항목이며 spec-verify가 격리된 합성 서브프로세스 탐침으로 확인해 검증 기록에 따로 남긴다(AC-4 목록 밖, 회귀 테스트 추가는 후속 선택) |
| 기본값(`argv=None`·`stdout=None`, `monkeypatch.setattr(sys, "argv", …)`·`capsys`) | 0 | 성공(기본값 경로 커버) |
| 의존 | — | `inspect_module_imports() == INSPECT_MODULE_IMPORTS`이고 T4가 바꾼 상수가 1절 최종 집합 27개와 문자 그대로 같음(`ast`, `==`. T1·T2·T3 테스트 파일은 고치지 않는다), 쓰지 않는 이름·`immutable`·`nolock` 원문 없음, `src/setlister/**` 역방향 import 0건, `pyproject.toml`에 `outbox_inspect` 없음 |

## 7. 선행 계약과의 관계

| 선행 | 114가 쓰는 것 | 바뀌는 것 |
|---|---|---|
| 099 2·3절 | 표 이름·열 이름, `RowState`·`StopReason`·`RunIdentity`·`RunKind`·`EventState` 값 | 없음. 쓰기 경로·`requeue`·`snapshot`·`events`는 쓰지 않는다(K2) |
| 099 5절 `_sanitize_error` | 저장 형식 관찰 | 없음. 출력은 3절 허용 형식만(K5) |
| 101 2절 | — | 없음. `resolve_outbox_path`·환경 변수를 쓰지 않는다(K4) |
| 104 | `canonical_json` | 없음 |
| 105 2·3절 | 스풀 표 `size_bytes`·`artifact_schema_version` 열 | 없음. 본문·`artifact_spool(key)`를 쓰지 않는다(K3) |
| 106 Q2·C2 | 멈춘 행 보존 | 없음. 폐기·끝내기는 FO-2(C2 뒤) |
| 113 4절·D3·D4 | 열기 규칙(같은 문구로 옮김) | 없음. 113 코드는 고치지 않는다(FO-4) |
