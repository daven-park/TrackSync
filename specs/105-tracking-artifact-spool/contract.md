# 105 계약

1~8절은 **확정**이며 T1~T6의 기준이다. 9절은 선행 계약과의 관계·후속 관문 기록이다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 099·101·102·104 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/outbox.py` (099 파일 수정) | 스키마 2·스풀 테이블, `add_terminal` 선택 인자·검증, `artifact_spool` 읽기, `finalize` 정리 | T1~T3 |
| `src/setlister/tracking/spool.py` (새 파일) | 사실 ↔ 스풀 문서, 종료 기록 대조, 출력 검사, 재생성 읽기 | T4, T5 |
| `src/setlister/tracking/recorder.py` (099 파일 수정) | `analysis_finished(..., artifacts=None)` — 키 묶기·인코딩·실패 낮추기 | T6 |
| `tests/tracking_spool_fixtures.py` (새 테스트 도우미) | 8절 도우미 | T1(만듦), T2~T6(덧붙임) |
| `tests/test_tracking_spool.py` (새 파일, `pytest.mark.unit`) | 파일·DB 없는 인코딩·디코딩 | T4, T5 |
| `tests/test_tracking_spool_outbox.py` (새 파일, `pytest.mark.integration`) | `tmp_path` outbox 파일을 쓰는 스키마·원자성·정리·재시작·기록기 | T1~T3, T5, T6 |
| `tests/test_tracking_outbox.py` (099 테스트) | 기존 단언 **세 개만**(행 번호가 아니라 단언으로 정한다): `test_outbox_engine_uses_durable_serialized_sqlite`의 `user_version == 1` → `== 2`와 테이블 집합 `{"tracking_outbox_runs", "tracking_outbox_events"}` → `"tracking_outbox_artifacts"`를 더한 세 테이블, `test_private_or_reserved_payload_is_rejected_before_writing`의 `assert counts() == before == [0, 0]` → `[0, 0, 0]`. `counts()`가 `OUTBOX_METADATA.sorted_tables` 전체를 세므로 세 번째 단언은 세 테이블 모두에 아무것도 쓰지 않았음을 확인하는 개인정보 검사로 남는다. Ruff가 이 단언들을 여러 줄로 감싸는 것은 허용 | T1 |

- `outbox.py`는 지금 import에 표준 라이브러리 `hashlib`만 더한다. `setlister.tracking.artifacts`·`spool`·`payload`를 import하지 않는다(순환: `artifacts`·`payload`가 `outbox`를 import).
- `spool.py`가 import하는 것: 표준 라이브러리(`hashlib`, `json`, `enum`), pydantic(`BaseModel`, `ConfigDict`, `ValidationError`),
  `setlister.tracking.artifacts`의 `ARTIFACT_SCHEMA_VERSION`·`ArtifactBundle`·`ArtifactFacts`·`ArtifactFile`·`build_artifact_bundle`·`check_artifact_privacy`,
  `setlister.tracking.payload`의 `build_run_payload`, `setlister.tracking.outbox`의 `ARTIFACT_SPOOL_MAX_BYTES`·`ArtifactSpool`·`RunOpening`·`SpooledArtifacts`·`TerminalEvent`·`TrackingOutbox`.
  **그 밖의 `setlister.*`는 import하지 않는다**(`db`·`ingest`·`segmentation`·`recognition`·`api`·`tracklist`, `rest`·`sender`·`lifecycle`·`recorder`·`batch`·`keys`·`config`). T4 테스트가 `ast`로 확인한다.
- `recorder.py`는 `setlister.tracking.spool`의 `encode_artifact_facts`, `setlister.tracking.artifacts`의 `ArtifactFacts`, `outbox`의 `ArtifactSpool`만 더 import한다. `httpx`·`rest`·`sender`는 여전히 금지(099 T7 테스트 그대로).
- `sender.py`·`lifecycle.py`·`payload.py`·`artifacts.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`, 102·104 도우미(`tests/tracking_payload_fixtures.py`·`tests/tracking_artifact_fixtures.py`, import만),
  `tests/test_architecture.py`, `tests/conftest.py`, 앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`)은 **수정하지 않는다**.
- 시계·난수·환경 변수·네트워크를 쓰지 않는다. 시간은 호출자가 넘긴 `now_ms`(099 1절). 새 의존성·락파일 변경 없음.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 구현이 하나뿐인 Protocol·추상 클래스를 만들지 않는다. 새 모델은 모두 `ConfigDict(frozen=True, extra="forbid")`.
- 로그는 `logging.getLogger("setlister.tracking")`, 키·본문·값 원문을 넣지 않는다.

## 2. 스키마 2와 스풀 테이블 — `outbox.py` (T1)

```python
OUTBOX_SCHEMA_VERSION = 2  # 099의 1에서 올림
```

`tracking_outbox_artifacts` — 분석 하나당 0 또는 1행 (`OUTBOX_METADATA`, SQLAlchemy Core `Table`, 모듈 안 이름 `_ARTIFACTS`)

| 열 | 타입 | 규칙 |
|---|---|---|
| `analysis_key` | `String(32)`, PK, FK → `tracking_outbox_runs.analysis_key` | 행이 있어야 스풀이 있다 |
| `artifact_schema_version` | `String(8)` not null | 문서 버전(104 `ARTIFACT_SCHEMA_VERSION` 값) |
| `body` | `Text` not null | 사실 압축 정규 JSON(4절), 인쇄 가능한 ASCII |
| `sha256` | `String(64)` not null | `hashlib.sha256(body.encode("ascii")).hexdigest()` — outbox가 계산 |
| `size_bytes` | `Integer` not null | `len(body)` |
| `created_ms` | `BigInteger` not null | 넣은 `add_terminal`의 `now_ms` |

기존 두 테이블의 열·제약은 **바뀌지 않는다**.

**`ensure_outbox_schema`** — 한 트랜잭션에서(099 2절과 같은 순서):
`PRAGMA user_version`이 `0`·`1`·`2`가 아니면 `OutboxError("unsupported tracking outbox schema version")`(문구 불변, 파일 불변) →
`OUTBOX_METADATA.create_all(conn)`(있는 테이블은 건너뜀 — v1 파일이면 스풀 테이블만 생김) → `PRAGMA user_version=2`. 몇 번 불러도 같다.

- **v1 → v2 이전**: 기존 행·사건은 읽지도 바꾸지도 않는다. 이전된 종료 행에는 스풀이 없다(`artifact_spool(key) is None`, spec 결정 Q2).
- SQLite는 `CREATE TABLE`과 `PRAGMA user_version`을 트랜잭션 안에서 되돌리므로 반쯤 이전된 파일은 없다.
- **되돌림**: v1 코드(099)는 `user_version=2`를 거절 → `open_recorder`가 경고 뒤 `None`(101 lifespan은 추적 꺼짐으로 계속). 다시 v2로 올리면 그대로 이어진다.

## 3. 스풀 넣기·검증·읽기 — `outbox.py` (T2)

```python
ARTIFACT_SPOOL_MAX_BYTES = 8 * 1024 * 1024


class ArtifactSpool(BaseModel):  # 넣을 문서. frozen, extra forbid
    artifact_schema_version: str
    body: str


class SpooledArtifacts(BaseModel):  # 읽은 행. frozen, extra forbid
    artifact_schema_version: str
    body: str
    sha256: str
    size_bytes: int
    created_ms: int


class TrackingOutbox:
    def add_terminal(
        self,
        opening: RunOpening,
        terminal: TerminalEvent,
        *,
        now_ms: int,
        artifact_spool: ArtifactSpool | None = None,
    ) -> EnqueueResult: ...
    def artifact_spool(self, analysis_key: str) -> SpooledArtifacts | None: ...
```

**문서 검사** — `artifact_spool`이 있으면 099 `_validate_opening`·`_validate_record` **뒤, 트랜잭션 전에** 순서대로 보고 처음 어긴 문구로 `OutboxPayloadError`(값 원문 없음). 실패하면 아무것도 쓰지 않는다.

| # | 조건 | 문구 |
|---|---|---|
| 1 | `artifact_schema_version`이 정규식 `[1-9][0-9]{0,7}`에 `fullmatch`하지 않음 | `artifact spool version has an invalid format` |
| 2 | `body`가 비었거나 0x20~0x7E 밖 문자가 있음(줄바꿈·탭·비 ASCII 포함) | `artifact spool body must be printable ascii` |
| 3 | `len(body) > ARTIFACT_SPOOL_MAX_BYTES` | `artifact spool body exceeds the size limit` |

**`add_terminal`** — 099 3절 순서 그대로, 한 `BEGIN IMMEDIATE` 트랜잭션:

1. `_register(conn, opening, now_ms)`
2. `previous = 종료 사건 본문`. 있으면 `DUPLICATE`(같은 본문) 또는 `CONFLICT`(다른 본문)를 돌려준다. **스풀 테이블을 읽지도 쓰지도 않는다** — 원래 스풀(또는 스풀 없음)이 그대로다.
3. 없으면 `_append(..., TERMINAL, "terminal", body, now_ms)`, 그리고 `artifact_spool`이 있으면 `_ARTIFACTS`에 한 행(`created_ms=now_ms`, `sha256`·`size_bytes`는 2절 계산)을 넣는다. `ADDED`.
4. 어느 쓰기든 예외면 트랜잭션 전체가 되돌려진다(등록 포함). 예외는 잡지 않고 올린다(기록기가 잡는다, 099 7절).

`artifact_spool`이 `None`이면 스풀 테이블을 건드리지 않는다(v1 파일에서도 1~3이 동작한다 — T1 이전 테스트가 쓴다).
outbox는 본문을 **해석하지 않는다**(JSON·키·사실 검사는 `spool.py`). 따라서 다른 분석의 사실이나 모르는 버전도 형식만 맞으면 들어간다 — 읽을 때 `corrupt`·`unsupported_version`이 된다(6절).

**`artifact_spool(analysis_key)`** — 한 트랜잭션에서 그 키의 스풀 행을 읽어 `SpooledArtifacts`, 없으면 `None`. 키 형식을 검사하지 않는다(없는 키는 `None`). 099 `snapshot`·`events`·`OutboxRow`는 **바뀌지 않는다**.

## 4. 정리 — `outbox.py` (T3)

**`finalize(claim, seq, *, now_ms)`** — 099 4절 순서 뒤에 한 줄을 더한다. 같은 트랜잭션:
`_send_event(conn, claim, seq, now_ms)` → `_update_owned(... state=FINALIZED ...)`(099 그대로) → `conn.execute(_ARTIFACTS.delete().where(_ARTIFACTS.c.analysis_key == claim.analysis_key))`.

- 리스를 잃었으면 `_send_event`의 `LeaseLostError`가 삭제 전에 난다 → 아무것도 바뀌지 않는다.
- 삭제가 실패하면 트랜잭션 전체가 되돌려진다 → 행 `pending`, 사건 `pending`, 스풀 그대로. 예외는 올린다(전송자는 099 6절대로 `STORE_ERROR`).
- 그 밖의 메서드(`register`·`add_progress`·`claim_next`·`renew`·`set_run_id`·`mark_create_intent`·`clear_create_intent`·`mark_event_sent`·`release`·`record_failure`·`stop`·`requeue`)는 스풀을 **건드리지 않는다**.
- **불변식**: `state = finalized`인 행에 스풀 행이 없다(첫 종료와 함께만 넣고 3절 2, `finalize`에서 지움). 이미 `finalized`인 행은 종료 사건이 있으므로 3절 2에 걸려 스풀이 다시 들어가지 않는다.

## 5. 인코딩 — `spool.py` (T4)

```python
SPOOL_PRIVACY_PATH = "artifact_facts.json"


class ArtifactSpoolError(ValueError): ...


class ArtifactSpoolVersionError(ArtifactSpoolError): ...  # 6절


def encode_artifact_facts(
    facts: ArtifactFacts, *, opening: RunOpening, terminal: TerminalEvent
) -> ArtifactSpool: ...
```

순서대로:

1. `payload = build_run_payload(facts.analysis)` (102. 예외 `PayloadAllowlistError`는 잡지 않는다).
2. **종료 기록 대조** — 다음이 모두 참이 아니면 `ArtifactSpoolError("artifact facts do not match the terminal record")`:
   `facts.analysis_key == opening.analysis_key`, `facts.analysis.context.run_kind == opening.run_kind`, `payload.opening_tags == opening.tags`,
   `payload.outcome == terminal.outcome`, `payload.end_time_ms == terminal.end_time_ms`, `payload.record == terminal.record`.
3. `body = json.dumps(facts.model_dump(mode="json"), ensure_ascii=True, allow_nan=False, sort_keys=True, separators=(",", ":"))` — 한 줄, 행 순서 보존.
4. `len(body) > ARTIFACT_SPOOL_MAX_BYTES`면 `ArtifactSpoolError("artifact facts exceed the spool size limit")`.
5. `data = body.encode("ascii")`; `check_artifact_privacy((ArtifactFile(path=SPOOL_PRIVACY_PATH, content_type="application/json", data=data, sha256=hashlib.sha256(data).hexdigest()),))` — 104 9절 규칙 1~4(경로가 `.csv`가 아니라 5는 해당 없음). `ArtifactPrivacyError`는 잡지 않는다.
6. `ArtifactSpool(artifact_schema_version=ARTIFACT_SCHEMA_VERSION, body=body)`.

- 같은 사실 → 같은 본문. 행 순서가 다른 사실 → 다른 본문이지만 같은 묶음(104 R6). 중복 판정은 본문이 아니라 종료 사건(3절 2)이다.
- 104 상한을 가장 긴 값으로 채운 사실(8절 `max_size_artifacts()`)도 4를 통과한다(≈ 4.9 MB, 2026-12-23 설계 탐침 4,924,227바이트).

## 6. 디코딩·재생성 읽기 — `spool.py` (T5)

```python
class SpoolStatus(StrEnum):
    READY = "ready"
    ABSENT = "absent"
    UNSUPPORTED_VERSION = "unsupported_version"
    CORRUPT = "corrupt"


class SpoolRead(BaseModel):  # frozen, extra forbid
    status: SpoolStatus
    bundle: ArtifactBundle | None  # READY일 때만 값, 나머지는 None


def decode_artifact_facts(spooled: SpooledArtifacts, *, analysis_key: str) -> ArtifactFacts: ...
def load_artifact_bundle(outbox: TrackingOutbox, analysis_key: str) -> SpoolRead: ...
```

**`decode_artifact_facts`** — 순서대로, 처음 어긴 규칙으로 예외(문구 고정, 값 원문 없음):

| # | 조건 | 예외 |
|---|---|---|
| 1 | `spooled.artifact_schema_version != ARTIFACT_SCHEMA_VERSION` | `ArtifactSpoolVersionError("unsupported artifact spool version")` |
| 2 | `hashlib.sha256(spooled.body.encode("ascii")).hexdigest() != spooled.sha256` | `ArtifactSpoolError("artifact spool checksum mismatch")` |
| 3 | `ArtifactFacts.model_validate_json(spooled.body)`가 `ValidationError` | `ArtifactSpoolError("artifact spool body is invalid")` (`from None` — pydantic 문구를 싣지 않는다) |
| 4 | `facts.analysis_key != analysis_key` | `ArtifactSpoolError("artifact spool key does not match")` |

**`load_artifact_bundle`** — `spooled = outbox.artifact_spool(analysis_key)`:
`None` → `SpoolRead(status=ABSENT, bundle=None)`. `decode`가 `ArtifactSpoolVersionError` → `UNSUPPORTED_VERSION`(스풀을 지우지 않는다), 그 밖의 `ArtifactSpoolError` → `CORRUPT`.
성공 → `SpoolRead(status=READY, bundle=build_artifact_bundle(facts))`.

- 내용 문제로는 예외를 던지지 않는다. `SQLAlchemyError`(저장소)와 `build_artifact_bundle`의 예외(유효한 사실에서는 나지 않는 버그)는 잡지 않는다.
- 파일·오디오 디렉터리·앱 DB·시계를 읽지 않는다. 입력은 outbox 행 하나뿐이다 → **엔진을 닫고 다시 연 새 프로세스에서도 같은 묶음**(R5).
- **버전 호환 규칙**: `ARTIFACT_SCHEMA_VERSION`을 올리는 스펙은 (a) 이전 버전 디코더를 함께 두거나 (b) 이전 버전 스풀이 모두 `finalized`로 비워진 뒤 배포한다. 모르는 버전은 지우지 않고 `unsupported_version`으로 남긴다.

## 7. 기록기 — `recorder.py` (T6)

```python
class OutboxRecorder:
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
        artifacts: ArtifactFacts | None = None,
    ) -> bool: ...
```

099 7절 순서에 스풀을 끼운다. 바깥 `try`/`except Exception`(099 그대로) 안에서:

1. `key`, `opening`, `terminal` — 099 그대로.
2. `spool: ArtifactSpool | None = None`. `artifacts`가 있으면 **안쪽** `try`:
   `spool = encode_artifact_facts(artifacts.model_copy(update={"analysis_key": key}), opening=opening, terminal=terminal)`.
   `except Exception as exc`: `_warn("analysis_finished artifacts", exc)` → 로그 `tracking recorder analysis_finished artifacts skipped: <예외 클래스 이름>`, `spool = None`.
   (분석 경로를 지키기 위한 의도된 넓은 catch, 099 7절과 같은 이유.)
3. `self._outbox.add_terminal(opening, terminal, now_ms=terminal.end_time_ms, artifact_spool=spool) in _ACCEPTED`.

- 키 묶기: 사실의 `analysis_key`는 무시되고 salt 키로 바뀐다(Z2는 salt를 모른다). 키는 094 `analysis_key` 출력이라 형식 검사가 필요 없다.
- 스풀 실패는 종료 기록을 막지 않는다. `add_terminal` 자체 실패(저장소·형식)는 099대로 `False` + 경고 `tracking recorder analysis_finished skipped: <클래스>`.
- `analysis_started`·`analysis_progress`·`open_recorder`는 바뀌지 않는다.

## 8. 테스트 도우미 — `tests/tracking_spool_fixtures.py` (T1 만들고 T2~T6 덧붙임)

104 도우미(`live_full_artifacts`·`upload_failed_artifacts`·`backfill_artifacts`·`LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`)와 102 `build_run_payload`를 import만 한다. 합성 값만, 매번 새 객체.

```python
def opening_and_terminal(
    facts: ArtifactFacts, key: str | None = None
) -> tuple[RunOpening, TerminalEvent]: ...
def outbox_at(
    path: Path,
) -> tuple[Engine, TrackingOutbox]: ...  # make_outbox_engine → ensure_outbox_schema → TrackingOutbox
def make_v1_outbox(path: Path) -> Engine: ...  # 아래 규칙
def fail_on(engine: Engine, table: str, action: Literal["INSERT", "DELETE"]) -> None: ...  # 아래 규칙
def seed_v1_rows(engine: Engine) -> tuple[str, str, str]: ...  # (pending 키, stopped 키, finalized 키)
def table_dump(engine: Engine, table: str) -> list[tuple[str | int | None, ...]]: ...
def max_size_artifacts() -> ArtifactFacts: ...  # T4
```

- `opening_and_terminal`: `payload = build_run_payload(facts.analysis)`, `k = key or facts.analysis_key` →
  `RunOpening(analysis_key=k, run_kind=facts.analysis.context.run_kind, run_name=f"analysis-{k[:8]}", start_time_ms=facts.analysis.context.registered_ms, tags=payload.opening_tags)`,
  `TerminalEvent(outcome=payload.outcome, end_time_ms=payload.end_time_ms, record=payload.record)`.
- `make_v1_outbox`: `make_outbox_engine(path)`, 한 트랜잭션에서 `OUTBOX_METADATA.create_all(conn, tables=[OUTBOX_METADATA.tables["tracking_outbox_runs"], OUTBOX_METADATA.tables["tracking_outbox_events"]])`, `PRAGMA user_version=1`. 099 v1 파일과 같은 모양.
- `seed_v1_rows`: `TrackingOutbox(engine)`로 LIVE 사실 시작·종료(`opening_and_terminal`)를 써서 키 A `register`·`add_progress(1)`·`add_terminal`(스풀 인자 없음), 키 B(`UPLOAD_KEY` 사실) `register`·`claim_next`·`stop(PERMANENT, "x")`,
  키 C(`BACKFILL_KEY` 사실) `add_terminal` 뒤 원시 SQL로 runs `state='finalized'`·`next_attempt_ms=NULL`, events `state='sent'`. 스풀 테이블을 건드리지 않아 v1·v2 파일 모두에서 동작한다. 세 키를 돌려준다.
- `fail_on`: `engine.begin()`에서 `CREATE TRIGGER fail_<action 소문자>_<table> BEFORE <action> ON <table> BEGIN SELECT RAISE(ABORT, 'injected'); END` — 실패 주입(테스트 전용, 제품 코드 아님). SQLAlchemy는 `IntegrityError`(`SQLAlchemyError`)로 올린다.
- `table_dump`: `SELECT * FROM <table> ORDER BY 1, 2`(스풀·runs는 PK 한 열이라 `ORDER BY 1`) 행 튜플 목록.
- `max_size_artifacts`: `live_full_artifacts()`를 바탕으로 구간 20,000행(각 `start_seconds=12345.678901234567`, `end_seconds=23456.789012345678`, `label="singing"`, `confidence=0.12345678901234568`, `model="a"*32 + "@" + "b"*16`),
  트랙 5,000행(`start_seconds=12345.678901234567`, `end_seconds=23456.789012345678`, `kind="chapter"`, `method="embedding"`, `singing_score=0.12345678901234568`, `title_present=False`, `suggestion_count=1_000_000_000`),
  음량 86,400개(모두 100). `analysis`는 그대로(교차 불일치는 부분 결측일 뿐 인코딩과 무관).

## 9. 선행 계약과의 관계·후속 관문

| 선행 | 105가 바꾸는 것 | 바꾸지 않는 것 |
|---|---|---|
| 099 2절 | `OUTBOX_SCHEMA_VERSION` 1 → 2, 허용 버전 `0·1·2`, 테이블 하나 추가 | 기존 두 테이블, 엔진·PRAGMA, 거절 문구 |
| 099 3절 | `add_terminal`의 키워드 전용 선택 인자 `artifact_spool`, 문서 검사 3개 | 기존 검증·결과(`ADDED`·`DUPLICATE`·`CONFLICT`…)·정규 JSON, `register`·`add_progress` |
| 099 4·5절 | `finalize`가 같은 트랜잭션에서 스풀 삭제 | 리스·펜싱·백오프·멈춤·`requeue` |
| 099 6절 | — | `ArtifactUpload` 시그니처·호출 순서, `PassResult`, 재전송 표 |
| 099 7절 | `analysis_finished`의 키워드 전용 선택 인자 `artifacts` | 반환값·예외 없음·로그 문구·`open_recorder` |
| 101 7절 G-Z5 | 조건 추가: **Z2는 Z5-Upload가 훅을 넘기기 전까지 `artifacts=`를 넘기지 않는다**(업로더 없으면 `finalize`가 스풀을 올리지 않고 지운다) | `upload_artifacts=None`, G-Z5 닫힘 |
| 104 11절 Z5-Spool | 이 스펙으로 완료 | `ArtifactFacts`·묶음·출력 검사 |

이 표가 099 contract 2·3·4·7절과 101 contract 7절의 해당 부분을 **대체**한다(그 문서들의 주석 반영은 통합 단계, spec 결정 Q4·후속 F2).

| 후속 | 쓰는 105 인터페이스 | 규칙 |
|---|---|---|
| Z5-Upload | `load_artifact_bundle(outbox, key)` → `SpoolRead` | 훅 `(key, MlflowRun)` 안에서 부른다. `ready` → 104 11절 순서 PUT. 나머지 → spec 후속 F1(G-Z5 면제·필수 artifact 없는 자동 성공은 승인되지 않음). 실패는 `TrackingTransportError` |
| Z2-Pipeline | `analysis_finished(..., artifacts=...)` | 위 G-Z5 조건. 예외는 기록기가 낮춘다 |
| Z6-Ops | `artifact_spool(key)` | 멈춘 행 스풀 크기 조회·정리(spec 결정 Q5·후속 F3) |
