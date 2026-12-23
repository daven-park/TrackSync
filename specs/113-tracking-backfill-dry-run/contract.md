# 113 계약

1~6절은 **확정**이다 — spec "결정" D1~D8이 2026-12-23 총괄 승인됐다(offline dry-run 한정). T1~T5의 기준이다. 7절은 선행 계약과의 관계다.
2026-12-23 정정 F1(T5 검토 `2415802` 뒤 총괄 승인): 5절 `--source-id` 범위(`1..9223372036854775807`)와 6.5절 두 행. 그 밖의 값은 그대로다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·094·099·101·102·104·105·106·108·109·110·111·112 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/pipeline/backfill_plan.py` (새 파일) | `ArtifactStatus`, `RunPlan`, `assemble_run` | T1 |
| 같은 파일 | `BackfillRefusal`, `BackfillRefused`, `backfill_analysis_facts`, `backfill_plan` | T2 |
| 같은 파일 | `DRY_RUN_REPORT_SCHEMA`, `render_dry_run`, `render_refusal` | T3 |
| `src/setlister/pipeline/backfill.py` (새 파일) | `DatabaseUnavailableError`, `read_only_uri`, `open_read_only` | T4 |
| 같은 파일 | `EXIT_CODES`, `main`, `__main__` | T5 |
| `tests/backfill_fixtures.py` (새 테스트 도우미) | 6절 합성 입력, 임시 파일 DB, 파일 상태 지문 | T1(만듦), T2~T5(덧붙임) |
| `tests/test_backfill_plan.py` (새, `pytest.mark.unit`) | 2·3절, 6.2·6.3절 | T1~T3 |
| `tests/test_backfill_read_only.py` (새, `pytest.mark.integration` — 임시 파일 DB) | 4절 열기, 6.4절 | T4 |
| `tests/test_backfill_cli.py` (새, `pytest.mark.integration` — 임시 파일 DB) | 5절, 6.5절 | T5 |

- `backfill_plan.py`가 import하는 것(T3 완료 시 정확히 이 집합):
  `enum`(`StrEnum`), `re`, `pydantic`(`BaseModel`·`ConfigDict`·`ValidationError`),
  `setlister.pipeline.analysis_snapshot`(`AnalysisSnapshot`·`UnmergedSegmentsError`·`epoch_ms`·`snapshot_analysis_facts`·`snapshot_artifact_facts`),
  `setlister.tracking.artifacts`(`ArtifactBundle`·`ArtifactFacts`·`ArtifactPrivacyError`·`build_artifact_bundle`·`canonical_json`),
  `setlister.tracking.outbox`(`RunKind`·`RunOpening`·`TerminalEvent`), `setlister.tracking.payload`(`AnalysisFacts`·`MissingReason`·`build_run_payload`).
- `backfill.py`가 import하는 것(T5 완료 시 정확히 이 집합):
  `argparse`, `os`, `sqlite3`, `sys`, `time`, `collections.abc`(`Callable`·`Mapping`·`Sequence`), `pathlib`(`Path`), `typing`(`NoReturn`·`TextIO`), `urllib.parse`(`quote`),
  `pydantic`(`ValidationError`), `sqlalchemy`(`Engine`·`create_engine`·`event`), `sqlalchemy.engine`(`Connection`), `sqlalchemy.exc`(`SQLAlchemyError`), `sqlalchemy.orm`(`sessionmaker`), `sqlalchemy.pool`(`NullPool`),
  `setlister.pipeline.analysis_snapshot`(`read_analysis_snapshot`), `setlister.pipeline.backfill_plan`(`BackfillRefusal`·`BackfillRefused`·`backfill_plan`·`render_dry_run`·`render_refusal`),
  `setlister.tracking.config`(`TrackingConfigError`·`load_tracking_config`), `setlister.tracking.keys`(`analysis_key`).
- **그 밖은 import하지 않는다.** 특히 `httpx`·`socket`·`urllib.request`·`http`·`logging`·`setlister.api`·`setlister.ingest`·`setlister.db.database`(그 `engine`·`SessionLocal`),
  `setlister.tracking`의 `rest`·`sender`·`uploader`·`lifecycle`·`recorder`·`spool`·`batch`, `setlister.pipeline.live_facts`. (`setlister.db.models`는 110을 거쳐 간접으로만 들어온다.)
- **의존 방향**: `src/setlister/{api,ingest,db,tracking,segmentation,recognition}/**`은 두 새 모듈을 import하지 않는다(T1·T5 테스트가 `ast`로 확인). `tests/test_architecture.py`는 고치지 않는다.
- `backfill_plan.py`는 시계·난수·환경 변수·파일·DB·네트워크·로그를 쓰지 않는다. `backfill.py`의 시계는 `main`의 `now_ms` 인자(기본 `time.time_ns() // 1_000_000`) 한 번, 환경은 `environ` 인자(기본 `os.environ`), 출력은 `stdout` 인자(기본 `sys.stdout`)뿐이다.
- DB는 4절 엔진으로 **SELECT만** 한다. `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`는 pyproject 제외 규칙). 새 의존성·락파일 변경 없음.

## 2. 재사용 조립 (T1)

```python
class ArtifactStatus(StrEnum):
    READY = "ready"
    INVALID_INPUT = "invalid_input"  # 104·110 ValidationError (범위 밖 음량, 행 한도 등)
    PRIVACY_REFUSED = "privacy_refused"  # 104 ArtifactPrivacyError


class RunPlan(BaseModel):
    """One analysis's run exactly as a recorder would queue it -- built, never sent."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    opening: RunOpening
    terminal: TerminalEvent
    missing: dict[str, MissingReason]
    artifact_status: ArtifactStatus
    artifacts: ArtifactFacts | None
    bundle: ArtifactBundle | None


def assemble_run(
    snapshot: AnalysisSnapshot, facts: AnalysisFacts, *, analysis_key: str, start_time_ms: int
) -> RunPlan: ...
```

규칙(순서대로):

1. `analysis_key`가 `[0-9a-f]{32}`가 아니면 `raise ValueError("analysis key must be 32 lowercase hex characters")`.
2. `payload = build_run_payload(facts)` — 예외를 잡지 않는다(`ValidationError`·`PayloadAllowlistError`는 Run 자체가 없음).
3. `opening = RunOpening(analysis_key=analysis_key, run_kind=facts.context.run_kind, run_name=f"analysis-{analysis_key[:8]}", start_time_ms=start_time_ms, tags=payload.opening_tags)`,
   `terminal = TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)`.
4. `artifacts = snapshot_artifact_facts(snapshot, facts, analysis_key=analysis_key)`, `bundle = build_artifact_bundle(artifacts)`.
   `ValidationError`면 `INVALID_INPUT`, `ArtifactPrivacyError`면 `PRIVACY_REFUSED`이고 둘 다 `artifacts=None`·`bundle=None`(이 두 예외만 잡는다). 성공이면 `READY`.
5. `RunPlan(opening=…, terminal=…, missing=payload.missing, artifact_status=…, artifacts=…, bundle=…)`.

- `facts`는 **같은 스냅샷**으로 만든 사실이다(호출자 보장, 110 5절과 같다). run_kind를 따로 받지 않는다 — 실시간(FB-4)·소급(T2) 모두 같은 함수다.
- 보장(AC-1): `READY`면 105 `encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)`가 `ArtifactSpoolError` 없이 끝난다.

## 3. 소급 정책·출력 (T2·T3)

### 3.1 거절 이유 (T2)

```python
class BackfillRefusal(StrEnum):
    USAGE = "usage"
    REGISTRATION_NOT_ENABLED = "registration_not_enabled"
    TRACKING_DISABLED = "tracking_disabled"
    TRACKING_CONFIG_INVALID = "tracking_config_invalid"
    DATABASE_UNAVAILABLE = "database_unavailable"
    NOT_TERMINAL = "not_terminal"  # 없는 id 포함 (110 read_analysis_snapshot이 None)
    INVALID_STORED_DATA = "invalid_stored_data"
    UNMERGED_SEGMENTS = "unmerged_segments"
    CLASSIFIER_UNDETERMINED = "classifier_undetermined"
    CLOCK_BEFORE_TERMINAL = "clock_before_terminal"


class BackfillRefused(Exception):
    def __init__(self, reason: BackfillRefusal) -> None:
        super().__init__(reason.value)
        self.reason = reason
```

### 3.2 소급 사실 (T2)

```python
def backfill_analysis_facts(snapshot: AnalysisSnapshot, *, registered_ms: int) -> AnalysisFacts: ...
def backfill_plan(snapshot: AnalysisSnapshot, *, analysis_key: str, registered_ms: int) -> RunPlan: ...
```

`backfill_analysis_facts` 규칙(순서대로):

1. `snapshot.segment_stage in ("pre_merge", "mixed")` → `BackfillRefused(UNMERGED_SEGMENTS)`. (110 `UnmergedSegmentsError`보다 먼저 판정해 구간 0행 판정과 겹치지 않게 한다.)
2. `not snapshot.segments` → `BackfillRefused(CLASSIFIER_UNDETERMINED)` (D1: stub과 측정된 0을 구분하지 않음).
3. `terminal_ms = epoch_ms(snapshot.updated_at)`. `registered_ms < terminal_ms` → `BackfillRefused(CLOCK_BEFORE_TERMINAL)` (D6).
4. `snapshot_analysis_facts(snapshot, run_kind=RunKind.BACKFILL, git_sha=None, registered_ms=registered_ms, terminal_ms=terminal_ms, as_of_ms=registered_ms, classifier_is_stub=False, resource_supported=False)`.
   `ValidationError` → `BackfillRefused(INVALID_STORED_DATA)` (`from None`, 입력값 없음). `UnmergedSegmentsError`는 1에서 막혀 나오지 않지만 같은 이유로 바꾼다.

`backfill_plan` = `assemble_run(snapshot, facts, analysis_key=analysis_key, start_time_ms=facts.context.created_ms)`(D6). `assemble_run`의 `ValidationError`도 `INVALID_STORED_DATA`로 바꾼다. 다른 예외(`ValueError` 키 형식, `PayloadAllowlistError`)는 그대로 낸다(코드 버그).

### 3.3 dry-run JSON (T3)

```python
DRY_RUN_REPORT_SCHEMA = "1"


def render_dry_run(plan: RunPlan) -> bytes: ...
def render_refusal(reason: BackfillRefusal) -> bytes: ...
```

`render_dry_run(plan)` = `canonical_json(값)`(104, 정렬 키·들여쓰기 2·ASCII·끝 줄바꿈). 값의 키는 **정확히** 아래다.

```text
{
  "artifact_missing": {<부분>: <이유>},          # plan.bundle.missing, bundle 없으면 {}
  "artifact_status": "ready" | "invalid_input" | "privacy_refused",
  "artifacts": [{"bytes", "content_type", "path", "sha256"}, ...],   # plan.bundle.files 순서(11개), bundle 없으면 []
  "dry_run": true,
  "missing": {<이름>: <이유>},                    # plan.missing
  "report_schema": "1",
  "run": {"analysis_key", "run_kind", "run_name", "start_time_ms", "tags"},   # plan.opening 그대로
  "status": "ready",
  "terminal": {"end_time_ms", "outcome", "record": {"metrics": [{"key", "step", "value"}], "params", "tags"}},  # plan.terminal 그대로
  "timestamps": {
    "analysis_created_at": run.tags["tracksync.analysis_created_at"],
    "analysis_terminal_at": record.tags["tracksync.analysis_terminal_at"],
    "as_of": record.tags["tracks.as_of"],
    "registered_at": run.tags["tracksync.registered_at"]
  }
}
```

- `run`·`terminal`은 `model_dump(mode="json")`이다(값을 바꾸거나 다시 계산하지 않음). 이유는 `.value` 문자열.
- 넣지 않는 것: artifact `data`, `source_id`, DB 경로, salt, 추적 URI, 실험 이름, 예외 문구, `artifacts`(`ArtifactFacts`) 본문.
- `render_refusal(reason)` = `canonical_json({"reason": reason.value, "report_schema": "1", "status": "refused"})`.

## 4. 읽기 전용 열기 (T4)

```python
READ_BUSY_TIMEOUT_SECONDS = 2.0


class DatabaseUnavailableError(Exception):
    """The app database could not be opened read-only; the message never carries the path."""


def read_only_uri(path: Path) -> str: ...
def open_read_only(path: Path) -> Engine: ...
```

`read_only_uri(path)` (경로는 이미 `resolve` 된 절대 경로):

- `posix = path.as_posix()`, `/`로 시작하지 않으면(`C:/…`) 앞에 `/`를 붙인다. 반환 `"file:" + quote(posix, safe="/:") + "?mode=ro"`.
- 결과에는 `?`가 정확히 하나, `#`·`&`·공백·`%`(인코딩 밖)가 없다. `immutable`·`nolock`·`mode=rw`·`cache=` 없음.

`open_read_only(path)` 규칙(순서대로):

1. `resolved = path.resolve(strict=True)`. `OSError`·`ValueError`(NUL 등) → `DatabaseUnavailableError("database is unavailable")`. `resolved.is_file()`이 아니면 같은 오류.
2. 엔진: `create_engine("sqlite://", creator=…, poolclass=NullPool)`. `creator`는 `sqlite3.connect(read_only_uri(resolved), uri=True, isolation_level=None, timeout=READ_BUSY_TIMEOUT_SECONDS)` 뒤 `PRAGMA query_only=ON`.
3. `event.listen(engine, "begin", …)`에서 `conn.exec_driver_sql("BEGIN")`(deferred 읽기 트랜잭션, D7).
4. 즉시 확인: `with engine.connect() as conn: conn.exec_driver_sql("SELECT count(*) FROM sqlite_master")`. `SQLAlchemyError`·`sqlite3.Error` → `engine.dispose()` 뒤 `DatabaseUnavailableError("database is unavailable")`(`from None`).
5. 반환 엔진. 호출자가 `dispose`한다.

- 같은 오류 문구 하나만 쓴다(경로·SQLite 문구를 싣지 않음).
- 남는 부작용(D4): 닫힌 WAL DB를 열면 SQLite가 `-shm`·`-wal` 보조 파일을 만들 수 있다. 본 파일 바이트는 바뀌지 않는다. delete 모드(현재 앱 DB)는 아무 파일도 만들지 않는다.

## 5. CLI (T5)

```text
python -m setlister.pipeline.backfill --source-id 1 --database /srv/tracksync/setlister.db --dry-run
```

```python
EXIT_CODES: dict[BackfillRefusal | None, int] = {
    None: 0,  # ready
    BackfillRefusal.NOT_TERMINAL: 2,
    BackfillRefusal.CLASSIFIER_UNDETERMINED: 3,
    BackfillRefusal.UNMERGED_SEGMENTS: 4,
    BackfillRefusal.INVALID_STORED_DATA: 5,
    BackfillRefusal.DATABASE_UNAVAILABLE: 6,
    BackfillRefusal.TRACKING_DISABLED: 7,
    BackfillRefusal.TRACKING_CONFIG_INVALID: 7,
    BackfillRefusal.CLOCK_BEFORE_TERMINAL: 8,
    BackfillRefusal.REGISTRATION_NOT_ENABLED: 10,
    BackfillRefusal.USAGE: 64,
}


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    now_ms: Callable[[], int] | None = None,
    stdout: TextIO | None = None,
) -> int: ...
```

인자: `--source-id`(정수, **`1 ≤ n ≤ 9223372036854775807`**(= 2^63−1, SQLite INTEGER 최대) 양끝 포함 — 범위 밖은 사용법 오류, F1), `--database`(경로, `sqlite:`·`file:`로 시작하거나 `://`를 담으면 사용법 오류), `--dry-run`(플래그). `add_help=False`, `allow_abbrev=False`.
파서는 `ArgumentParser`를 상속해 `error()`가 `BackfillRefused(USAGE)`를 내게 한다(종료 코드 2·stderr 출력 없음). 모르는 인자·`--help`·중복 없는 필수 누락 모두 `USAGE`.

`main` 규칙(순서대로, 각 단계의 거절은 `render_refusal` 한 번 쓰고 표의 코드로 반환):

1. 인자 해석. `argv`가 `None`이면 `sys.argv[1:]`. `--source-id` 범위 검사(위 `1..9223372036854775807`)도 이 단계다 — 범위 밖은 `USAGE`(64)이고 환경·설정·DB·시계를 건드리지 않는다(stdout은 `render_refusal(USAGE)` 하나, stderr 빔).
   (F1: 범위 밖 값을 DB까지 보내면 SQLite 바인딩이 `OverflowError`를 내 종료 코드 1·stderr traceback이 된다. 6단계에서 잡지 않고 여기서 막는다.)
2. `--dry-run`이 없으면 `REGISTRATION_NOT_ENABLED` — **환경·DB·시계를 건드리기 전**. dry-run으로 바꿔 계속하지 않는다.
3. `config = load_tracking_config(environ)`. `None` → `TRACKING_DISABLED`, `TrackingConfigError` → `TRACKING_CONFIG_INVALID`. (salt만 쓴다. URI·실험·timeout·`git_sha`는 쓰지 않는다 — D5.)
4. `engine = open_read_only(Path(database))`. `DatabaseUnavailableError` → `DATABASE_UNAVAILABLE`.
5. `registered_ms = now_ms()` (한 번).
6. `sessionmaker(bind=engine, autoflush=False)()` 안에서 `read_analysis_snapshot(session, source_id)`. `SQLAlchemyError` → `DATABASE_UNAVAILABLE`, `ValidationError` → `INVALID_STORED_DATA`, `None` → `NOT_TERMINAL`. 세션은 닫는다(쓰기·`commit` 없음). **읽기 트랜잭션은 여기서 끝난다** — 7~9(키·조립·렌더링)는 트랜잭션 밖이다(D7).
7. `key = analysis_key(config.salt, source_id, snapshot.created_at)`.
8. `plan = backfill_plan(snapshot, analysis_key=key, registered_ms=registered_ms)`. `BackfillRefused` → 그 이유.
9. `stdout.write(render_dry_run(plan).decode("ascii"))`, 0 반환.

- 4~9는 `try/finally`로 `engine.dispose()`.
- 출력은 stdout에 JSON 문서 하나뿐이고 stderr에는 쓰지 않는다. `artifact_status`가 `ready`가 아니어도 0이다(실제 등록도 Run은 남고 artifact만 빠진다 — 기록기 규칙).
- 6의 세션은 `read_analysis_snapshot`만 부른다. `session.new`·`dirty`·`deleted`가 비어 있다.

## 6. 테스트 입력과 기대값

`tests/backfill_fixtures.py`. 합성 값만. 실제 DB·`data/`·`.env`·네트워크를 쓰지 않는다. 110 도우미(`SECRET`·`CREATED`·`UPDATED`·`memory_db`·`add_source`·`seed_s1`·`seed_s2`·`live_facts`·`backfill_facts`·`upload_live_facts`)와 104 `LIVE_KEY`·`BACKFILL_KEY`, 102 `T0`를 다시 내보낸다(`from backfill_fixtures import …`, 테스트 파일 사이 import 금지).
비교: 계산된 float는 `pytest.approx(…, abs=1e-9, rel=0)`, 나머지는 `==`.

### 6.1 공통 값과 도우미

```python
SALT = "SYNTHETIC-SALT-" + "x" * 32  # 47바이트, 출력에 없어야 함
REGISTERED_MS = T0 + 2592000000  # 2026-01-31T00:00:00.000+00:00
PATH_TOKEN = "PATHTOKEN"  # 임시 DB 경로에 넣어 출력 부재를 확인
SPECIAL_NAME = f"sp ace #{PATH_TOKEN}&mode=rw %25 한글.db"
TRACKING_ENV = {
    "SETLISTER_TRACKING_URI": "http://mlflow:5000",
    "SETLISTER_TRACKING_SALT": SALT,
    "SETLISTER_GIT_SHA": "0123abc",
}
```

- `file_db(tmp_path, name=SPECIAL_NAME, *, wal=False) -> Path`: `create_engine("sqlite://", creator=lambda: sqlite3.connect(path))`로 `Base.metadata.create_all`, `wal`이면 `PRAGMA journal_mode=WAL`. 시드는 `sessionmaker(bind=…)`로 110 `seed_s1`·`seed_s2`(사용자 `google_sub=SECRET`) — 파일 DB도 110 기대값을 그대로 쓴다. 시드 뒤 엔진 `dispose`.
- `fingerprint(path) -> dict[str, tuple[int, int, str | None]]`: DB 폴더의 모든 항목 → `(st_size, st_mtime_ns, sha256 또는 잠겨 못 읽으면 None)`.
- `S0`: `add_source(session, user_id, SourceStatus.DONE, None, None)`(행 없음, 커밋).
- `RaisingEnviron`: 어느 키에 접근해도 `AssertionError`인 `Mapping[str, str]`.
- `block_network(monkeypatch)`: `socket.socket`·`socket.create_connection`·`socket.getaddrinfo`를 `AssertionError`로 바꾼다.

### 6.2 조립 (T1)

| 입력 | 기대 |
|---|---|
| S1 `live_facts`, `LIVE_KEY`, `start_time_ms=T0+60000` | `opening.tags == build_run_payload(f).opening_tags`, `terminal.record == …record`, `terminal.end_time_ms == T0+270000`, `missing ==` 110 6.4절 32개(`not_measured`), `run_name == "analysis-01234567"`, `bundle == build_artifact_bundle(snapshot_artifact_facts(s, f, analysis_key=LIVE_KEY))`, 105 `encode_artifact_facts` 성공 |
| S1 `backfill_facts`, `BACKFILL_KEY` | 위와 같은 동등식, `opening.run_kind == BACKFILL`, `artifact_missing == {"plots/distributions.svg#chunk_wall": not_recorded_at_analysis_time}` |
| S2 `upload_live_facts`, `UPLOAD_KEY` | 결측 44개(110 6.4절), `bundle.missing` 4개(110 6.5절), 105 일치 검사 성공 |
| 음량 `[50, 101]`(110 6.5절) | `artifact_status == INVALID_INPUT`, `artifacts is None`, `bundle is None`, `terminal.record`는 `build_run_payload`와 같음 |
| `build_artifact_bundle`을 `ArtifactPrivacyError`로 바꿈(monkeypatch) | `PRIVACY_REFUSED`, `bundle is None` |
| `analysis_key="ABC"` · `"0"*31` | `ValueError`, 문구 `analysis key must be 32 lowercase hex characters` |
| 구간 `model="PANNs@1.0"` 사실 | `assemble_run` 이전에 110이 `ValidationError`(조립은 잡지 않음 — 사실 단계 몫) |
| 의존 | `backfill_plan.py` import 집합 == 1절(`ast`), `api`·`ingest`·`db`·`tracking`·`segmentation`·`recognition` 아래 새 모듈 import 0건 |

### 6.3 소급 정책·출력 (T2·T3)

| 입력 | 기대 |
|---|---|
| S1, `REGISTERED_MS`, `BACKFILL_KEY` | 결측 32개 모두 `not_recorded_at_analysis_time`, 지표 66개, 값은 110 6.4절 S1과 같음, `run.tags["tracksync.git_sha"] == "unknown"`, `"tracksync.run_kind" == "backfill"`, `registered_at == "2026-01-31T00:00:00.000+00:00"`, `analysis_created_at == "2026-01-01T00:00:00.000+00:00"`, `record.tags["tracksync.analysis_terminal_at"] == "2026-01-01T00:04:30.000+00:00"`, `"tracksync.terminal_at_source" == "sources.updated_at"`, `"tracks.as_of" == registered_at`, `start_time_ms == T0`, `end_time_ms == T0+270000` |
| S2 · S0 | `BackfillRefused`, `reason == CLASSIFIER_UNDETERMINED` |
| 110 6.3절 `pre_merge` · `mixed` | `UNMERGED_SEGMENTS` |
| 구간 `model="PANNs@1.0"` · 모델 5종 | `INVALID_STORED_DATA`, `str(exc) == "invalid_stored_data"` |
| S1, `registered_ms=T0+269999` / `T0+270000` | `CLOCK_BEFORE_TERMINAL` / 성공(같은 시각은 허용) |
| 반례(문서 고정): S1 `classifier_is_stub=True` 직접 호출 | 지표 16개·`classifier_stub` 11개 — 정책이 `True`를 쓰지 않음을 T2가 `backfill_analysis_facts(...).classifier.is_stub is False`로 확인 |
| 반례: S1 `git_sha="0123abc"` 직접 호출 | `tracksync.git_sha == "0123abc"` — 정책은 `None`(T2) |
| `render_dry_run`(S1 소급 계획) | 최상위 키 == 3.3절 10개, `json.loads` 왕복이 같은 바이트, `artifacts` 11개 경로 순서 == 104 `ARTIFACT_FILES`, `bytes`·`sha256` == bundle, `SECRET`·`"source_id"`·`data` 키 없음 |
| `render_dry_run`(음량 101 계획) | `artifact_status == "invalid_input"`, `artifacts == []`, `artifact_missing == {}` |
| `render_refusal(r)` (모든 r, parametrize) | `json.loads == {"reason": r.value, "report_schema": "1", "status": "refused"}` |

### 6.4 읽기 전용 열기 (T4, integration)

| 입력 | 기대 |
|---|---|
| `read_only_uri(Path("/srv/a #b&c %25 한글.db"))` | `== "file:/srv/a%20%23b%26c%20%2525%20%ED%95%9C%EA%B8%80.db?mode=ro"` |
| `read_only_uri(Path("C:/x/a.db"))` | `== "file:/C:/x/a.db?mode=ro"` |
| `SPECIAL_NAME` delete 모드 DB(S1 시드) | `open_read_only`로 `sources` 행 수가 시드와 같음, `INSERT`·`PRAGMA journal_mode=WAL`이 `OperationalError`(`readonly`), `fingerprint` 전후 같음 |
| 반례: 같은 DB를 `"file:" + 경로 + "?mode=ro"`(이스케이프 없음)로 `sqlite3.connect` | 열린 DB에 `sources` 테이블이 없고 DB 폴더에 새 파일이 생김(이 테스트는 이유를 고정할 뿐 제품 경로가 아님) |
| WAL DB, 쓰는 연결이 열린 채 커밋 행 2개(`wal_autocheckpoint=0`) + 진행 중 미커밋 1개 | 읽기 결과 커밋 행만, 본 파일·`-wal` sha256과 `-shm` `(size, mtime_ns)` 전후 같음 |
| WAL DB, 한 세션 안 SELECT 두 번 사이에 쓰는 쪽이 커밋 | 두 번째도 첫 번째와 같은 수, 새 연결은 새 행을 봄 |
| delete DB, 읽기 트랜잭션 중 쓰는 쪽(`timeout=0.1`)이 커밋 시도 | 쓰는 쪽 `database is locked`(D7 영향 고정), 읽기 결과는 같음 |
| 없는 경로 · 폴더 · 아무 바이트 파일 · `"a\x00b"` | `DatabaseUnavailableError`, `str(exc) == "database is unavailable"`, 없는 경로가 생기지 않음 |

### 6.5 CLI (T5, integration)

공통: `main([...], environ=TRACKING_ENV, now_ms=lambda: REGISTERED_MS, stdout=buf)`, `capsys`로 stderr 빔 확인, `block_network` 적용, `monkeypatch.chdir(tmp_path / "cwd")`.

| argv(요지) / 조건 | 코드 | 기대 |
|---|---|---|
| S1 id, `SPECIAL_NAME` DB, `--dry-run` | 0 | 출력 == `render_dry_run(backfill_plan(…))`(같은 DB를 열어 만든 스냅샷), `run.analysis_key == analysis_key(SALT.encode(), id, CREATED)`, `git_sha` 환경이 있어도 `"unknown"`, 출력에 `SECRET`·`SALT`·`PATH_TOKEN`·`"source_id"` 없음, DB `fingerprint` 같음, `cwd/data` 없음 |
| S2 id | 3 | `{"reason": "classifier_undetermined", …}` |
| `RECORDING` 분석 · 없는 id `9999` | 2 | `not_terminal` |
| `pre_merge` 분석 | 4 | `unmerged_segments` |
| 음량 `[True, 3]` 분석 | 5 | `invalid_stored_data` |
| 없는 DB 경로 · DB 아닌 파일 | 6 | `database_unavailable`, 경로 생기지 않음 |
| `environ={}` / salt 31바이트 | 7 / 7 | `tracking_disabled` / `tracking_config_invalid` |
| `now_ms=lambda: T0+269999` | 8 | `clock_before_terminal` |
| `--dry-run` 없음, 없는 DB 경로, `environ=RaisingEnviron()`, `now_ms`가 부르면 실패 | 10 | `registration_not_enabled`, 경로 생기지 않음 |
| `--source-id 0` · `x` · 누락 · `--database sqlite:///a.db` · `--database file:a.db` · `--help` · `--bogus` · `--source` | 64 | `usage`, stderr 빔 |
| `--source-id 9223372036854775808`(2^63, F1) + `--dry-run`, `environ=RaisingEnviron()`, `open_read_only`·`now_ms`가 부르면 실패, 없는 DB 경로 | 64 | `usage`(출력 == `render_refusal(USAGE)`), stderr 빔, 경로 생기지 않음 — 환경·DB·시계 전 |
| `--source-id 9223372036854775807`(최대, F1) + `--dry-run`, S1 DB | 2 | `not_terminal`(범위 안이라 DB까지 가고 행이 없음), stderr 빔 |
| 인자 기본값(`environ`·`now_ms`·`stdout` 생략, `monkeypatch.setenv`·`capsys`) | 0 | S1 성공(기본값 경로 커버) |
| 의존 | — | `backfill.py` import 집합 == 1절(`ast`) |

## 7. 선행 계약과의 관계

| 계약 | 113이 쓰는 것 | 변경 |
|---|---|---|
| 089 2절 | `load_tracking_config`(salt) | 없음 |
| 089 3·7절 | 소급 출처 표, dry-run 출력 항목 | **충돌 C1~C5**(spec) — 089는 고치지 않고 총괄이 정리 |
| 094 `keys.analysis_key` | 실시간과 같은 키(FB-2 중복 검사의 전제) | 없음 |
| 099 `RunOpening`·`TerminalEvent` | 큐에 넣을 모양 그대로(쓰지 않음) | 없음 |
| 101 G-Z5 / 106 C1~C4 | 닫힌 채, 113은 등록하지 않음 | 없음 |
| 102 3~10절 | `build_run_payload`, 결측·허용 목록, 소급 구조 검사 | 없음(D1 (b)·D5 새 태그를 택하면 FB-5) |
| 104 3·4·11절 | `build_artifact_bundle`, `canonical_json`, `ARTIFACT_FILES` | 없음 |
| 105 7절 | `encode_artifact_facts` 일치 검사(테스트에서만 호출) | 없음 |
| 108·109 | 110을 거쳐 간접(`recognition=None`) | 없음 |
| 110 1~5절·B5 | `read_analysis_snapshot`, `snapshot_analysis_facts`, `snapshot_artifact_facts`, `epoch_ms` | 없음(B5 stub 정책 = D1) |
| 111·112 | 쓰지 않음(소급은 측정기·훅 없음). FB-4가 `assemble_run`을 112 F1에서 재사용 | 없음 |
