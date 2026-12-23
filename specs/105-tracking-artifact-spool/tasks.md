# 105 태스크

이 스펙의 태스크는 T1~T6이다. 제품 파일은 `src/setlister/tracking/outbox.py`·`src/setlister/tracking/spool.py`(새)·`src/setlister/tracking/recorder.py`만,
테스트는 `tests/tracking_spool_fixtures.py`(새)·`tests/test_tracking_spool.py`(새, unit)·`tests/test_tracking_spool_outbox.py`(새, integration)와 `tests/test_tracking_outbox.py`의 기존 단언 세 개(T1)만 바꾼다.
업로드·전송자 연결·파이프라인 연결·Dev는 spec.md "후속 연동"이다. **G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~8절에서 **그대로 복사**한다. 9절은 범위가 아니다.
- 기준: `f53329c`(104 Done) 위 105 설계 커밋. spec.md "총괄 확정 결정" Q1(스키마 v2)·Q2(소급 사실 없음)·Q3(업로드 처리는 Z5-Upload, G-Z5 면제·자동 성공 없음)·Q4(선행 스펙 문서 수정 없음)·Q5(`stopped` 스풀은 `finalized`까지 보존)를 따른다. 미결 사항 없음.
- **수정 파일이 아닌 것**: `sender.py`·`lifecycle.py`·`payload.py`·`artifacts.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`, 앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`),
  102·104 도우미(`tests/tracking_payload_fixtures.py`·`tests/tracking_artifact_fixtures.py` — import만), 099·101·102·104의 다른 테스트, `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·배포 설정·`docs/`·`specs/`.
  바꿔야 할 것 같으면 멈추고 보고한다.
- 099 기존 테스트는 T1의 기존 단언 세 개 말고는 **고치지 않고 그대로 통과**해야 한다(`add_terminal`·`analysis_finished`의 새 인자는 키워드 전용 선택 인자라 기존 호출이 그대로 동작).
- 테스트 티어: `tmp_path`에 outbox 파일을 만드는 테스트는 `tests/test_tracking_spool_outbox.py`(`pytestmark = pytest.mark.integration`), 파일·DB 없는 테스트는 `tests/test_tracking_spool.py`(`pytestmark = pytest.mark.unit`).
  공통 입력은 `tests/tracking_spool_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지). 엔진은 `try`/`finally`로 `dispose()`한다.
- 실패 주입은 도우미 `fail_on`(SQLite 트리거)만 쓴다. 제품 코드에 테스트용 훅·플래그를 넣지 않는다. 시간은 `now_ms` 정수 인자만 쓴다(시계·`sleep` 금지).
- 네트워크·실제 MLflow·`data/`·`.env`·실제 DB·고정 포트·e2e를 쓰지 않는다. 합성 사실(104·102 도우미)만 쓴다.
- 백엔드 VERIFY: `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 오류·로그 단언은 계약 문구를 복사한다. 키·본문·값 원문이 오류·로그에 없음을 단언할 때는 `str(exc)`·`caplog.text`에 대해 `not in`으로 본다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다(T4의 최대 크기 사실은 메모리에서만 만든다).

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T4 |
| AC-7 | T5 |
| AC-8 | T6 |

## 태스크

### T1 outbox 스키마 2가 스풀 테이블을 더하고 v1 파일을 행 그대로 올린다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: integration — tests/test_tracking_spool_outbox.py::test_outbox_schema_v2_adds_the_artifact_spool_table, tests/test_tracking_spool_outbox.py::test_outbox_schema_migrates_v1_rows_unchanged, tests/test_tracking_outbox.py
- 수정 파일: src/setlister/tracking/outbox.py, tests/tracking_spool_fixtures.py, tests/test_tracking_spool_outbox.py, tests/test_tracking_outbox.py
- 메모:
  - contract 2절: `OUTBOX_SCHEMA_VERSION = 2`, `_ARTIFACTS` 테이블(열 6개·PK·FK), `ensure_outbox_schema` 허용 버전 `0·1·2`. 3절 이후(`add_terminal` 인자·`finalize` 삭제)는 T2부터 — 이 태스크에서 `_ARTIFACTS`를 쓰는 코드는 없다.
  - `tests/test_tracking_outbox.py`: 기존 단언 **세 개만** 바꾼다(행 번호가 아니라 단언으로 정한다, 계약 1절 표).
    1. `test_outbox_engine_uses_durable_serialized_sqlite`: `PRAGMA user_version` 단언 `== 1` → `== 2`.
    2. 같은 테스트: `set(tables.scalars()) == {"tracking_outbox_runs", "tracking_outbox_events"}`에 `"tracking_outbox_artifacts"`를 더한다.
    3. `test_private_or_reserved_payload_is_rejected_before_writing`: `assert counts() == before == [0, 0]` → `[0, 0, 0]`. `counts()`는 `OUTBOX_METADATA.sorted_tables` 전체를 세므로 세 테이블 모두에 쓰지 않았다는 개인정보 검사를 그대로 유지한다. `counts()`·매개변수·다른 단언은 바꾸지 않는다.
    Ruff가 이 단언들을 여러 줄로 감싸는 것은 허용한다. **이 세 단언 말고는 바꾸지 않는다.** (먼저 이 세 단언을 바꿔 RED를 본다.)
  - 도우미(contract 8절): `opening_and_terminal`, `outbox_at`, `make_v1_outbox`, `seed_v1_rows`, `table_dump`. (`fail_on`은 T2, `max_size_artifacts`는 T4.)
  - `test_outbox_schema_v2_adds_the_artifact_spool_table`: 새 파일에 `ensure_outbox_schema` 두 번 → `user_version` 2, `sqlite_master` 테이블 집합이 정확히 세 개,
    `PRAGMA table_info(tracking_outbox_artifacts)`의 열 이름·순서·`notnull`·PK가 계약 표대로, `PRAGMA foreign_key_list`가 `tracking_outbox_runs.analysis_key`를 가리킨다.
  - `test_outbox_schema_migrates_v1_rows_unchanged`: `make_v1_outbox` 파일에 `seed_v1_rows`로(도우미 안에서 `TrackingOutbox`로) — LIVE 사실 키 A `register`·`add_progress(1)`·`add_terminal`(스풀 인자 없음, 이 태스크엔 아직 인자가 없다), 키 B `register` 뒤 `claim_next`·`stop(PERMANENT, "x")`,
    키 C `add_terminal` 뒤 원시 SQL로 runs `state='finalized'`·events `state='sent'`(T3 뒤 `finalize`는 스풀 테이블을 지우므로 v1 파일에서 쓸 수 없다 — 그래서 원시 SQL).
    `table_dump` 두 테이블 → `ensure_outbox_schema` → `user_version` 2, 두 덤프가 이전과 `==`, 스풀 테이블 행 0. 한 번 더 불러도 같다. (`artifact_spool` 읽기 단언은 T2 테스트가 같은 파일 모양으로 더한다.)
  - 099 `user_version=7` 거절 테스트는 고치지 않고 통과해야 한다.
- 커밋: feat(tracking): add the artifact spool table in outbox schema v2
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9ba1ab7`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool_outbox.py`·`tests/test_tracking_outbox.py` 46 passed(`--no-cov`), 변경 파일 4개 ruff·format 통과, 프로젝트 `mypy`(102 파일) 통과, `Any`·`# type: ignore` 없음, 변경 파일 4개(태스크 표와 같음), 트레일러 `Task: 105-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range 58350b9..9ba1ab7` rc=0. RED 1+2 failed → GREEN 46 passed와 전체 VERIFY 1741 passed·100%(TOTAL 6136문·1358분기)는 Codex 보고(`.agent-reports/105-T1.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `_ARTIFACTS`가 `OUTBOX_METADATA`에 계약 2절 열 순서·타입(`String(32)` PK·FK → `_RUNS.c.analysis_key`, `String(8)`·`Text`·`String(64)`·`Integer`·`BigInteger` 모두 not null)으로 있고 이 태스크에서 쓰는 코드는 없다. `ensure_outbox_schema`는 한 트랜잭션에서 버전 검사(`0, 1, OUTBOX_SCHEMA_VERSION`, 문구 불변) → `create_all` → `user_version=2` 순서 그대로다. `tests/test_tracking_outbox.py` diff는 정확히 단언 세 개(`== 2`, 세 테이블 집합 — Ruff 여러 줄, `[0, 0, 0]`)이고 `counts()`는 여전히 `OUTBOX_METADATA.sorted_tables` 전체를 센다. 도우미 `opening_and_terminal`·`outbox_at`·`make_v1_outbox`·`seed_v1_rows`·`table_dump`가 계약 8절 시그니처·규칙과 같고 `fail_on`·`max_size_artifacts`는 아직 없다(T2·T4). 새 테스트 두 개는 `ensure_outbox_schema` 두 번, `table_info`의 이름·타입·notnull·pk, `foreign_key_list`의 대상 테이블·열, v1 덤프 두 테이블 `==`·스풀 0행을 두 번 확인한다.
    탐침(`tmp_path` 상당 임시 디렉터리, 제품 미수정): 새 v2 파일과 이전된 v1 파일의 `sqlite_master`(type·name·tbl_name·sql)가 같다, 없는 키로 스풀 행 삽입은 FK로 `IntegrityError`, `user_version=7` 빈 파일은 099 문구로 거절되고 테이블 0개·버전 7 그대로다.
  - 사소한 점(수용): `mypy`를 테스트 파일에 직접 돌리면 `tests/test_tracking_outbox.py` 503·525행 `comparison-overlap` 4건이 나오지만 T1이 건드리지 않은 099 기존 줄이고 프로젝트 mypy 관문(`packages = ["setlister"]`) 밖이다. `seed_v1_rows`의 반환 키는 T1 테스트가 쓰지 않는다(T2 `test_migrated_v1_terminals_have_no_spool`이 쓴다).

### T2 첫 종료 사건과 같은 트랜잭션에서만 스풀을 넣고 원본을 지킨다
- 담당: Codex
- AC: AC-3, AC-4
- 테스트: integration — tests/test_tracking_spool_outbox.py::test_add_terminal_stores_the_spool_atomically, tests/test_tracking_spool_outbox.py::test_add_terminal_rejects_malformed_spool_documents, tests/test_tracking_spool_outbox.py::test_add_terminal_rolls_back_when_the_spool_insert_fails, tests/test_tracking_spool_outbox.py::test_repeated_terminals_preserve_the_original_spool, tests/test_tracking_spool_outbox.py::test_migrated_v1_terminals_have_no_spool
- 수정 파일: src/setlister/tracking/outbox.py, tests/tracking_spool_fixtures.py, tests/test_tracking_spool_outbox.py
- 메모:
  - contract 3절: `ARTIFACT_SPOOL_MAX_BYTES`, `ArtifactSpool`, `SpooledArtifacts`, `add_terminal(..., artifact_spool=None)`, 문서 검사 3개(순서·문구), `artifact_spool(key)`. 도우미 `fail_on` 추가.
  - 문서 본문은 아직 `spool.py`가 없으므로 테스트가 직접 만든 ASCII 문자열(예 `'{"x":1}'`)을 쓴다. outbox는 본문을 해석하지 않는다.
  - `test_add_terminal_stores_the_spool_atomically`: 등록된 키와 등록 안 된 키 각각 `add_terminal(..., now_ms=T, artifact_spool=문서)` → `ADDED`, 종료 사건 1개, `artifact_spool(key)`가 버전·본문·`sha256`(`hashlib`로 기대값 계산)·`size_bytes`·`created_ms=T`.
    인자 없이 넣은 키는 `artifact_spool` `None`. 없는 키 `None`.
  - `test_add_terminal_rejects_malformed_spool_documents`(parametrize): 버전 `"0"`·`"v1"`·`""`·`"123456789"`, 본문 `""`·`"é"`·`"a\nb"`·`"a\tb"`, `"a" * (ARTIFACT_SPOOL_MAX_BYTES + 1)` → 계약 문구의 `OutboxPayloadError`, 그 뒤 runs·events·스풀 `table_dump`가 호출 전과 같다.
    경계: 버전 `"1"`·`"12345678"`, 본문 정확히 한도 길이는 `ADDED`.
  - `test_add_terminal_rolls_back_when_the_spool_insert_fails`: `fail_on(engine, "tracking_outbox_artifacts", "INSERT")` → 등록 안 된 키에 스풀과 함께 `add_terminal` → `SQLAlchemyError`, 세 테이블 어디에도 그 키가 없다(등록까지 되돌려짐).
    미리 `register`한 키는 runs 행이 호출 전 덤프 그대로이고 종료 사건·스풀이 없다. 같은 엔진에서 스풀 없이 `add_terminal`은 `ADDED`(트리거는 스풀 삽입만 막음).
  - `test_repeated_terminals_preserve_the_original_spool`: 스풀 S1과 함께 종료 → (같은 종료 + S2) `DUPLICATE`, (같은 종료 + 없음) `DUPLICATE`, (다른 `end_time_ms` 종료 + S3) `CONFLICT` — 매번 종료 사건 본문·`artifact_spool`(본문·`sha256`·`created_ms`)이 처음과 같다.
    스풀 없이 종료된 다른 키에 (같은 종료 + S1) → `DUPLICATE`이고 여전히 `None`.
  - `test_migrated_v1_terminals_have_no_spool`: `make_v1_outbox` + `seed_v1_rows` → 이전 → 키 A·B·C 모두 `artifact_spool` `None`, 키 A에 (같은 종료 + 문서) → `DUPLICATE`, 여전히 `None`(spec 결정 Q2).
- 커밋: feat(tracking): spool artifact facts with the first terminal event
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`a8db852`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool_outbox.py`·`tests/test_tracking_outbox.py` 66 passed, 099 `tests/test_tracking_recorder.py`·`tests/test_tracking_sender.py` 32 passed(모두 `--no-cov`), 변경 파일 3개 ruff·format 통과, `mypy src/setlister/tracking/outbox.py` 통과, `Any`·`# type: ignore` 없음, 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 105-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range 03bc83f..a8db852` rc=0. RED 20 failed → GREEN 66 passed와 전체 VERIFY 1761 passed·100%(TOTAL 6167문·1370분기, `outbox.py` 370문·86분기)는 Codex 보고(`.agent-reports/105-T2.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `ARTIFACT_SPOOL_MAX_BYTES`·`ArtifactSpool`·`SpooledArtifacts`(frozen·extra forbid)·`add_terminal(..., artifact_spool=None)`(키워드 전용)·`artifact_spool(key)`가 계약 3절 시그니처 그대로다. `_validate_spool`은 `_validate_opening`·`_validate_record` 뒤, 트랜잭션 전에 버전(`fullmatch`) → 인쇄 가능 ASCII(빈 본문 거절) → 크기 순서로 계약 문구만 싣는다. 트랜잭션은 `_register` → 종료 사건 비교(있으면 스풀을 읽지도 쓰지도 않고 `DUPLICATE`/`CONFLICT`) → `_append` → 스풀 한 행(`sha256`·`size_bytes=len(body)`·`created_ms=now_ms`) 순서이고 예외를 잡지 않는다. import 추가는 `hashlib`뿐이다. `fail_on`은 계약 8절 문장 그대로다. 테스트는 검증 순서(시작 → 기록 → 스풀, `oversize-invalid`로 규칙 2가 3보다 먼저), 경계 `"1"`·`"12345678"`·정확히 한도, 등록 전·후 트리거 롤백(세 테이블 덤프 `==`), 중복·충돌 뒤 원래 스풀·스풀 없음 보존, v1 이전 키 A·B·C `None`을 본다.
    탐침(임시 디렉터리 합성 사실, 제품 미수정, 20건 모두 통과): events·runs INSERT 트리거로 실패시키면 스풀과 함께 넣은 호출이 세 테이블 모두 그대로 되돌려진다. 스풀 INSERT·DELETE 트리거를 건 뒤에도 같은/다른 종료는 예외 없이 `DUPLICATE`/`CONFLICT`이고 원래 스풀이 같다(스풀 테이블에 쓰지 않음). 버전 `"1\n"`·`"01"`, 본문 `"x\n"`·`"a\r"`·`"\x00"`은 계약 문구로 거절되고 `"99999999"`·`" ~"`(0x20·0x7E)은 `ADDED`다. 엔진을 닫고 다시 열어도 같은 스풀을 읽는다. 이전하지 않은 v1 파일은 스풀 없는 `add_terminal`이 `ADDED`, 스풀과 함께면 `SQLAlchemyError`로 두 테이블이 그대로다(정상 경로는 `ensure_outbox_schema`가 먼저 v2로 올린다).
  - 사소한 점(수용): 검증이 트랜잭션 전이라 이미 종료된 키에 형식이 틀린 스풀을 넘기면 `DUPLICATE`가 아니라 `OutboxPayloadError`다 — 계약 3절 "트랜잭션 전에" 그대로이고 T6 기록기는 `encode_artifact_facts`가 만든 문서만 넘긴다. `tests/test_tracking_spool_outbox.py`가 104 도우미 `tracking_artifact_fixtures`에서 `live_full_artifacts`·`upload_failed_artifacts`를 직접 import한다 — 테스트 파일 사이 import가 아니고 104 도우미 import만 허용(계약 8절)이라 수용하며, T3 이후 같은 방식으로 써도 된다.

### T3 finalize와 같은 트랜잭션에서만 스풀을 지운다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_tracking_spool_outbox.py::test_spool_survives_retries_stops_and_requeue, tests/test_tracking_spool_outbox.py::test_finalize_deletes_the_spool, tests/test_tracking_spool_outbox.py::test_finalize_keeps_the_spool_when_it_cannot_commit
- 수정 파일: src/setlister/tracking/outbox.py, tests/test_tracking_spool_outbox.py
- 메모:
  - contract 4절: `finalize` 끝에 `_ARTIFACTS` 삭제 한 줄. 다른 메서드는 바꾸지 않는다.
  - 리스 잡기는 099 API 그대로: `claim_next(new_owner_token(), now_ms=…)`, `set_run_id(claim, MlflowRun(run_id="r1", start_time=…, artifact_uri="mlflow-artifacts:/1/r1/artifacts"), duplicate_count=0, now_ms=…)`. 종료 사건 `seq`는 `pending_events(claim)`에서 얻는다.
  - `test_spool_survives_retries_stops_and_requeue`: 스풀과 함께 종료된 키 → `claim_next`·`renew`·`record_failure(TRANSIENT, "boom")`(백오프 시각 뒤 다시 잡기) 2번·`release`·`stop(PERMANENT, "x")`·`requeue`를 거치며 매 단계 `artifact_spool`이 처음과 `==`(spec 결정 Q5: `stopped`도 `finalized`까지 보존).
  - `test_finalize_deletes_the_spool`: 잡고 `set_run_id` 뒤 `finalize(claim, seq)` → 행 `finalized`, 사건 `sent`, `artifact_spool` `None`. 다시 같은 종료 + 문서 `add_terminal` → `DUPLICATE`이고 여전히 `None`(재조정이 사본을 되살리지 않음).
    모든 테스트 끝에 "runs `state='finalized'`인 키 ∩ 스풀 키 = ∅"을 원시 SQL로 단언하는 도우미 단언을 둔다.
  - `test_finalize_keeps_the_spool_when_it_cannot_commit`: (1) 리스 만료 시각 뒤 `finalize` → `LeaseLostError`, 사건 `pending`·스풀 그대로. (2) `fail_on(engine, "tracking_outbox_artifacts", "DELETE")` 뒤 유효한 리스로 `finalize` → `SQLAlchemyError`, 행 `pending`, 사건 `pending`, 스풀 그대로.
- 커밋: feat(tracking): drop spooled artifact facts when the run is finalized
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`6c13099`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool_outbox.py`·`tests/test_tracking_outbox.py`·`tests/test_tracking_sender.py`·`tests/test_tracking_recorder.py` 101 passed(`--no-cov`), 변경 파일 2개 ruff·format 통과, `mypy src/setlister/tracking/outbox.py` 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 105-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range f87fed5..6c13099` rc=0. RED 2 failed·1 passed → GREEN 3 passed와 전체 VERIFY 1764 passed·100%(TOTAL 6168문·1370분기, `outbox.py` 371문·86분기)는 Codex 보고(`.agent-reports/105-T3.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 제품 변경은 `finalize`의 `_update_owned(... FINALIZED ...)` 뒤 `conn.execute(_ARTIFACTS.delete().where(_ARTIFACTS.c.analysis_key == claim.analysis_key))` 한 줄뿐이고 같은 `engine.begin()` 안이다. `_ARTIFACTS` 사용처는 넣기(`add_terminal`)·읽기(`artifact_spool`)·이 삭제 셋뿐이라 `renew`·`release`·`record_failure`·`stop`·`requeue` 등은 스풀을 건드리지 않는다. 리스를 잃으면 `_send_event`의 `LeaseLostError`가 삭제 전에 나고, 삭제가 실패하면 트랜잭션 전체가 되돌려진다. 테스트는 재시도 2번(백오프 뒤 다시 잡기)·`renew`·`release`·`stop`·`requeue`의 매 단계 `==`, 정상 확정 뒤 `None`과 재조정 `DUPLICATE`가 되살리지 않음, 만료 리스와 DELETE 트리거 실패에서 행·사건·스풀 보존, 모든 테스트 끝 원시 SQL `INTERSECT` 공집합을 본다.
    탐침(임시 디렉터리 합성 사실, 제품 미수정, 7건 모두 통과): 다른 소유자가 리스를 가져간 뒤 옛 리스의 `finalize`는 `LeaseLostError`로 스풀·행 `pending`을 지키고 새 리스의 `finalize`가 지운다. `record_failure(PERMANENT)` → `stopped`에서도 스풀이 남고 `requeue` → 확정에서 지워진다. `mark_create_intent`·`clear_create_intent`·`record_failure(UNKNOWN_OUTCOME)`·`add_progress`도 스풀을 바꾸지 않는다. 두 키 중 확정한 키의 스풀만 지워진다. runs의 `finalized` UPDATE 트리거로 실패시키면 사건·스풀이 그대로이고 트리거를 지우면 같은 리스로 확정된다. DELETE 실패 뒤 트리거를 지우고 다시 확정하면 지워지고, 스풀 INSERT 트리거를 건 채 같은/다른 종료를 다시 넣어도 예외 없이 `DUPLICATE`/`CONFLICT`(되살리지 않음), 엔진을 다시 열어도 `None`·불변식 유지. 스풀 없는 키의 확정도 그대로 된다.
  - 사소한 점(수용): `test_spool_survives_retries_stops_and_requeue`는 처음부터 통과한 특성 테스트다(그 메서드들은 바꾸지 않으므로 RED가 없음이 맞다). 리스 상실은 만료로만 보고 다른 소유자 탈취는 탐침으로 확인했다 — 같은 `_fence` 경로라 추가 테스트는 요구하지 않는다.

### T4 종료 기록과 맞는 사실만 압축 정규 JSON 스풀 문서로 만든다
- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_tracking_spool.py::test_encode_artifact_facts_is_canonical_ascii, tests/test_tracking_spool.py::test_encode_rejects_facts_that_do_not_match_the_terminal, tests/test_tracking_spool.py::test_encode_runs_the_artifact_privacy_check, tests/test_tracking_spool.py::test_encode_enforces_the_size_limit, tests/test_tracking_spool.py::test_spool_module_imports_only_allowed_modules
- 수정 파일: src/setlister/tracking/spool.py, tests/tracking_spool_fixtures.py, tests/test_tracking_spool.py
- 메모:
  - contract 5절: `SPOOL_PRIVACY_PATH`, `ArtifactSpoolError`, `ArtifactSpoolVersionError`(정의만, 쓰는 곳은 T5), `encode_artifact_facts`(순서 1~6). 도우미 `max_size_artifacts` 추가.
  - `test_encode_artifact_facts_is_canonical_ascii`(세 사실 parametrize): 버전 `"1"`, 본문 = 계약 3번 `json.dumps` 식과 같음, `"\n"`·`" "` 없음, ASCII, 두 번 같음, `ArtifactFacts.model_validate_json(본문) == 사실`.
  - `test_encode_rejects_facts_that_do_not_match_the_terminal`(parametrize): 시작의 키(다른 32자 hex)·`run_kind`·태그 하나 값, 종료의 `outcome`·`end_time_ms + 1`·`record`(지표 하나 값 바꿈) 각각 → `ArtifactSpoolError`, 문구 정확히 `artifact facts do not match the terminal record`.
  - `test_encode_runs_the_artifact_privacy_check`: `monkeypatch.setattr("setlister.tracking.spool.check_artifact_privacy", 기록 함수)` → 한 번, 파일 하나, `path == SPOOL_PRIVACY_PATH`, `data == 본문.encode("ascii")`, `sha256` 맞음.
    기록 함수가 `ArtifactPrivacyError("artifact contains a url")`를 던지게 하면 그대로 올라온다. (유효한 `ArtifactFacts`는 원문을 담을 수 없어 실제 위반 입력을 만들 수 없으므로 호출 계약으로 확인한다.)
  - `test_encode_enforces_the_size_limit`: `max_size_artifacts()`(+ 그 사실로 만든 시작·종료) → 성공이고 `len(본문) <= ARTIFACT_SPOOL_MAX_BYTES`. `monkeypatch.setattr("setlister.tracking.spool.ARTIFACT_SPOOL_MAX_BYTES", len(LIVE 본문) - 1)` → `artifact facts exceed the spool size limit`, 정확히 `len`이면 성공.
  - `test_spool_module_imports_only_allowed_modules`: `ast`로 `spool.py`의 `setlister.*` import가 contract 1절 세 모듈의 허용 이름뿐임을 확인한다.
- 커밋: feat(tracking): encode artifact facts as a canonical spool document
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`ccde0e0`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool.py`·`tests/test_tracking_spool_outbox.py`·`tests/test_tracking_recorder.py` 39 passed(`--no-cov`), 변경 파일 3개 ruff·format 통과, `mypy src/setlister/tracking/spool.py` 통과, `Any`·`# type: ignore` 없음, 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 105-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range 0b21256..ccde0e0` rc=0. RED ImportError → GREEN 12 passed와 전체 VERIFY 1776 passed·100%(TOTAL 6187문·1378분기, `spool.py` 19문·8분기)는 Codex 보고(`.agent-reports/105-T4.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `SPOOL_PRIVACY_PATH`·`ArtifactSpoolError(ValueError)`·`ArtifactSpoolVersionError(ArtifactSpoolError)`(정의만)·`encode_artifact_facts(facts, *, opening, terminal)`가 계약 5절 시그니처 그대로다. 순서는 `build_run_payload`(예외 미포착) → 대조 6항목(키·`run_kind`·`opening_tags`·`outcome`·`end_time_ms`·`record`, 문구 하나) → 계약 3번 `json.dumps` 식 → `len(body)` 한도 → `ArtifactFile(SPOOL_PRIVACY_PATH, "application/json", data, sha256)` 하나로 `check_artifact_privacy`(예외 미포착) → `ArtifactSpool(ARTIFACT_SCHEMA_VERSION, body)`이고 예외를 잡지 않는다. `setlister.*` import는 `artifacts`(4개)·`outbox`(4개)·`payload`(1개)로 계약 1절 허용 이름의 부분집합이고 표준 라이브러리는 `hashlib`·`json`뿐이다. `max_size_artifacts`는 계약 8절 값(구간 20,000·트랙 5,000·음량 86,400, `analysis`·히스토그램 그대로)과 같다. 테스트는 세 사실의 정규식·ASCII·공백/줄바꿈 없음·두 번 같음·왕복, 대조 6항목 각각의 정확한 문구, 개인정보 검사 호출 계약(한 번·파일 하나·경로·`content_type`·데이터·`sha256`)과 예외 전파, 최대 사실 통과와 한도 `len-1` 거절·`len` 통과, `ast` import 허용 목록(상대 import·`import setlister.x`도 거절)을 본다.
    탐침(합성 사실·임시 디렉터리, 제품 미수정, 28건 모두 통과): 최대 사실 본문 4,924,227바이트(계약 설계 탐침과 같음, 한도 8,388,608)이고 실제 `check_artifact_privacy`를 통과하며 왕복·안정적이다. 세 사실 모두 디코드한 사실을 다시 인코딩하면 같은 문서(고정점), 본문이 0x20~0x7E만 쓰고 `json.loads == model_dump(mode="json")`, 행 순서를 뒤집으면 본문은 다르지만 `build_artifact_bundle`은 같다. 한도 1·대조 불일치를 함께 주면 대조 문구가 먼저, 한도만 넘으면 한도 문구이고 두 경우 모두 개인정보 검사를 부르지 않는다(순서 2 → 4 → 5). 다른 키로 만든 시작·다른 사실의 종료는 거절된다. 실제 개인정보 검사는 `.json` 경로의 URL을 `artifact contains a url`로 잡는다. LIVE·최대 문서는 T2 `add_terminal` 검증을 통과해 `ADDED`, `artifact_spool`의 본문·`sha256`·`size_bytes`가 맞다.
  - 사소한 점(수용): 대조 테스트의 `tags`·`record` 사례는 frozen 모델 안의 dict·list를 제자리에서 바꾼다 — `opening_and_terminal`이 매번 새 객체를 만들고 인코더는 사실에서 payload를 다시 만들므로 영향이 없다. import 검사는 허용 이름의 부분집합만 보므로 T5가 `ArtifactBundle`·`SpooledArtifacts` 등을 더 import해도 그대로 통과한다(의도대로).

### T5 재시작 뒤 스풀에서 같은 artifact 묶음을 다시 만든다
- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_tracking_spool.py::test_decode_artifact_facts_rules; integration — tests/test_tracking_spool_outbox.py::test_bundle_regenerates_after_restart_and_retries, tests/test_tracking_spool_outbox.py::test_load_reports_absent_unsupported_and_corrupt
- 수정 파일: src/setlister/tracking/spool.py, tests/test_tracking_spool.py, tests/test_tracking_spool_outbox.py
- 메모:
  - contract 6절: `SpoolStatus`, `SpoolRead`, `decode_artifact_facts`(규칙 1~4 순서·문구), `load_artifact_bundle`.
  - `test_decode_artifact_facts_rules`(unit, `SpooledArtifacts`를 직접 만든다): 정상 → 사실 `==`. 버전 `"2"` → `ArtifactSpoolVersionError`(그리고 `ArtifactSpoolError`의 하위). `sha256` 한 글자 변경 → checksum 문구. 본문 `"{}"`·`"[1]"`(체크섬은 맞게) → invalid 문구이고 `str(exc)`에 `"input"`·`"validation error"` 없음. 다른 키 → key 문구.
    규칙 순서: 버전도 다르고 체크섬도 틀리면 버전 예외.
  - `test_bundle_regenerates_after_restart_and_retries`(세 사실 parametrize): `outbox_at` → `encode_artifact_facts` → `add_terminal(..., artifact_spool=…)` → `engine.dispose()` → **새 엔진** `outbox_at(같은 경로)` → 잡고 `record_failure(TRANSIENT)` 2번(백오프 뒤) →
    `load_artifact_bundle` → `READY`, `bundle == build_artifact_bundle(원래 사실)`. 행 순서를 뒤집은 사실(104 방식 `model_copy`)로 넣은 경우도 같은 묶음. 테스트는 outbox 경로 말고 다른 파일·디렉터리를 만들지 않는다.
  - `test_load_reports_absent_unsupported_and_corrupt`: 스풀 없이 종료 → `ABSENT`. 정상 스풀 → `finalize` 뒤 `ABSENT`. `ArtifactSpool(artifact_schema_version="2", body=정상 본문)` → `UNSUPPORTED_VERSION`이고 `artifact_spool` 그대로.
    원시 SQL로 `sha256` 변경 → `CORRUPT`. `ArtifactSpool("1", "not json")` → `CORRUPT`. 키 A 사실의 문서를 키 B 종료와 함께 → `CORRUPT`. 모두 `bundle is None`, 예외 없음.
- 커밋: feat(tracking): rebuild the artifact bundle from the spool
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9ff3d3c`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool.py`·`tests/test_tracking_spool_outbox.py`·`tests/test_tracking_outbox.py`·`tests/test_tracking_recorder.py` 97 passed(`--no-cov`), 변경 파일 3개 ruff·format 통과, `mypy src/setlister/tracking/spool.py` 통과, `Any`·`# type: ignore` 없음, 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 105-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range 2279f4b..9ff3d3c` rc=0. RED AttributeError 14 failed → GREEN 14 passed와 전체 VERIFY 1790 passed·100%(TOTAL 6221문·1386분기, `spool.py` 53문·16분기)는 Codex 보고(`.agent-reports/105-T5.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `SpoolStatus`(값 4개·순서)·`SpoolRead`(frozen·extra forbid, `bundle: ArtifactBundle | None`)·`decode_artifact_facts(spooled, *, analysis_key)`·`load_artifact_bundle(outbox, analysis_key)`가 계약 6절 시그니처 그대로다. 디코드는 버전 → 체크섬 → `model_validate_json`(`ValidationError`만 잡고 `from None`) → 키 순서이고 문구 네 개가 정확하다. 로더는 `None` → `ABSENT`, `ArtifactSpoolVersionError` → `UNSUPPORTED_VERSION`, 그 밖의 `ArtifactSpoolError` → `CORRUPT`, 성공 → `build_artifact_bundle`이고 `SQLAlchemyError`·묶음 예외는 잡지 않으며 스풀을 쓰거나 지우지 않는다. 새 `setlister.*` import(`ArtifactBundle`·`build_artifact_bundle`·`SpooledArtifacts`·`TrackingOutbox`)는 계약 1절 허용 이름이다. 테스트는 정상 왕복, 버전 `"2"`(체크섬도 틀린 경우 포함) 하위 클래스 예외, 체크섬·비 ASCII·`{}`/`[1]` invalid(pydantic 문구 없음·`__suppress_context__`)·다른 키, 세 사실 × 행 역순으로 엔진을 닫고 새 엔진에서 `TRANSIENT` 2번(백오프 뒤) 후 `READY`·묶음 `==`, 스풀 없음·`finalize` 뒤 `ABSENT`, 버전 `"2"` `UNSUPPORTED_VERSION`과 스풀 그대로, 원시 SQL `sha256`·본문 변조·`"not json"`·다른 키 `CORRUPT`(모두 `bundle is None`)를 본다.
    탐침(임시 디렉터리 합성 사실, 제품 미수정, 22건 모두 통과): 세 사실을 넣은 파일을 **별도 Python 프로세스 두 번**에서 읽어도 `ready`·같은 묶음 다이제스트(원래 사실의 `build_artifact_bundle`과 같음). 원시 SQL로 비 ASCII 본문(체크섬 그대로/다시 계산), 잘린 본문·모르는 필드 추가·다른 키 사실(체크섬 다시 계산), 대문자 `sha256`은 모두 `corrupt`이고 예외가 없으며, 두 번 읽어도 같은 결과·스풀 테이블 덤프 불변이다. 버전 `"2"`+틀린 체크섬·버전 `"10"`은 `unsupported_version`, 버전 `"2"` 스풀은 읽기·`TRANSIENT` 뒤에도 그대로다. `size_bytes`·`created_ms`만 바꾸면 `ready`(디코드 입력 아님). 없는 키·형식이 틀린 키·v1에서 올린 파일의 세 기존 행은 `absent`. 체크섬 → invalid → 키 순서와 오류 문구에 키·본문 원문이 없음을 확인했다.
  - 사소한 점(수용): 규칙 2에 `not spooled.body.isascii()`를 더했다 — 계약 식 `body.encode("ascii")`는 비 ASCII 본문(T2 검사를 거치지 않은 원시 변조)에서 `UnicodeEncodeError`를 내 로더가 예외를 올리게 되므로, 같은 문구 `artifact spool checksum mismatch`로 낮추는 것이 계약 6절 "내용 문제로는 예외를 던지지 않는다"와 맞다(문서 정정 없음). 재시작 테스트는 "outbox 경로 말고 다른 파일을 만들지 않음"을 단언하지 않는다 — 코드가 파일을 열지 않아 추가 테스트는 요구하지 않는다. 테스트가 104 사실을 `tracking_spool_fixtures` 재노출로 가져오도록 바꿨다(계약 8절 "공통 입력은 도우미에서만"에 더 가깝고 mypy 통과).

### T6 기록기가 종료 기록과 함께 사실을 스풀하고 실패는 낮춘다
- 담당: Codex
- AC: AC-8
- 테스트: integration — tests/test_tracking_spool_outbox.py::test_recorder_spools_artifacts_under_its_own_key, tests/test_tracking_spool_outbox.py::test_recorder_skips_only_the_spool_on_mismatch, tests/test_tracking_spool_outbox.py::test_recorder_without_artifacts_matches_099
- 수정 파일: src/setlister/tracking/recorder.py, tests/test_tracking_spool_outbox.py
- 메모:
  - contract 7절: `analysis_finished(..., artifacts: ArtifactFacts | None = None)`, 안쪽 `try`, 로그 이름 `"analysis_finished artifacts"`. `tests/test_tracking_recorder.py`는 수정 파일이 아니며 **고치지 않고** 통과해야 한다(import 금지 `ast` 검사 포함).
  - 기록기 입력: salt `b"q" * 32`, `source_id`·`created_at` 임의 합성 값, `tags`·`outcome`·`record` = `opening_and_terminal(사실)`의 값, `ended_at = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=payload.end_time_ms)`(부동소수 없이), `run_kind` = 사실의 `run_kind`.
  - `test_recorder_spools_artifacts_under_its_own_key`(세 사실): `True`. 키 `k = analysis_key(salt, source_id, created_at)` ≠ 사실의 키, `artifact_spool(k)`가 있고 `decode_artifact_facts(…, analysis_key=k).analysis_key == k`, `load_artifact_bundle(outbox, k)` `READY`. 사실의 원래 키로는 `None`.
    같은 호출을 한 번 더 → `True`, 스풀 그대로(`created_ms` 포함).
  - `test_recorder_skips_only_the_spool_on_mismatch`: `ended_at`을 1 ms 늦춘 호출 → `True`, 종료 사건 1개, 스풀 `None`, 경고 정확히 1줄 `tracking recorder analysis_finished artifacts skipped: ArtifactSpoolError`, `caplog.text`에 키·`source_id`·본문 조각 없음.
    `encode_artifact_facts`를 `RuntimeError`로 바꾼(monkeypatch `setlister.tracking.recorder.encode_artifact_facts`) 호출도 `True`·종료만·`... skipped: RuntimeError`.
  - `test_recorder_without_artifacts_matches_099`: `artifacts` 없이 → `True`, 스풀 `None`, 로그 없음. `fail_on(engine, "tracking_outbox_artifacts", "INSERT")` 뒤 `artifacts`와 함께 → `False`, 경고 `tracking recorder analysis_finished skipped: IntegrityError`, 종료 사건 없음(원자성 — 재조정이 다시 부른다).
- 커밋: feat(tracking): let the recorder spool artifact facts with the terminal record
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9736b23`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_spool_outbox.py`·`tests/test_tracking_recorder.py`·`tests/test_tracking_spool.py` 59 passed(`--no-cov`), 변경 파일 2개 ruff·format 통과, `mypy src/setlister/tracking/recorder.py` 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), `tests/test_tracking_recorder.py` 무수정 통과(`ast` import 검사 포함), 트레일러 `Task: 105-T6`·`Co-Authored-By: Codex`, `agent_scope.py --range d4499c1..9736b23` rc=0. RED 6 failed → GREEN 8 passed와 전체 VERIFY 1796 passed·100%(TOTAL 6229문·1388분기, `recorder.py` 63문·4분기)는 Codex 보고(`.agent-reports/105-T6.md`·`105-T6-verify.txt` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 시그니처가 계약 7절 그대로(`artifacts: ArtifactFacts | None = None` 키워드 전용 끝). 바깥 `try` 안에서 `key`·`opening`·`terminal` → `spool = None` → 안쪽 `try`에서 `encode_artifact_facts(artifacts.model_copy(update={"analysis_key": key}), opening=, terminal=)` → `except Exception`에서 `_warn("analysis_finished artifacts", exc)` → `add_terminal(..., now_ms=terminal.end_time_ms, artifact_spool=spool) in _ACCEPTED` 순서다. 새 import는 `ArtifactFacts`·`ArtifactSpool`·`encode_artifact_facts` 셋뿐이고 `analysis_started`·`analysis_progress`·`open_recorder`는 그대로다. 테스트는 세 사실에서 salt 키 ≠ 사실 키, salt 키 스풀 `decode`·`READY`, 사실 키 `None`, 입력 사실 불변, 다시 호출 시 `True`·스풀 `==`(`created_ms` 포함), 1 ms 어긋남 `ArtifactSpoolError`와 monkeypatch `RuntimeError`(메시지에 키·`source_id`·`segments`를 넣어도) 경고 정확히 한 줄·종료 사건 1개·스풀 없음·`caplog.text`에 원문 없음, `artifacts` 없음 099 결과·로그 없음, `fail_on` 스풀 INSERT 실패 → `False`·`analysis_finished skipped: IntegrityError`·사건·스풀 모두 없음(원자성)을 본다.
    탐침(임시 디렉터리 합성 사실, salt `b"z" * 32`, 제품 미수정, 42건 모두 통과): 세 사실 모두 salt 키 묶음이 `build_artifact_bundle(사실.model_copy(키=salt 키))`와 `==`, 중복 호출을 `artifacts` 있이·없이 해도 스풀 불변·종료 사건 1개. 5 ms 어긋남과 다른 사실(backfill 사실을 live 종료에) 모두 `True`·종료만·경고 한 줄이고 로그에 salt 키·사실 키·`source_id` 없음. naive `started_at`·`ended_at`도 UTC로 맞춰져 스풀된다. 빈 salt는 `False`와 바깥 경고 `analysis_finished skipped: AnalysisKeyError` 한 줄(안쪽 경고 없음). `recorder.py` `ast` import에 `httpx`·`rest`·`sender` 없음, 새 `setlister.*` 이름은 계약 1절 세 개뿐, `spool.py` import는 1절 허용 목록과 정확히 같다.
  - 사소한 점(수용): `import setlister.tracking.recorder`가 실행 중에 `httpx`·`setlister.tracking.rest`를 불러오지만 `outbox.py`가 099부터 `rest`를 import한 결과이고(T6 전 `outbox` import만으로도 같음) 계약은 `recorder.py`의 직접 import만 금지하므로 위반 아님. `mypy tests/test_tracking_spool_outbox.py`를 따로 돌리면 T5에서 들어온 `tracking_spool_fixtures` 재노출(`backfill_artifacts` 등) attr-defined 3건이 나온다 — 기본 mypy 대상은 `setlister` 패키지라 게이트 밖이고 T6 범위 밖이다(T5 기록의 "mypy 통과"는 게이트 기준). 재호출 테스트는 같은 `now_ms`라 `created_ms` 비교가 덮어쓰기를 구별하지 못하지만 T2 테스트가 중복 보존을 이미 본다.
