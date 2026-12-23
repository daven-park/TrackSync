---
id: "113"
title: 소급 등록 dry-run (읽기 전용 앱 DB → 재사용 가능한 Run·artifact 조립 → 개인정보 없는 JSON, 쓰기·네트워크 없음)
status: Done           # 2026-12-23 설계·D1~D8 총괄 승인(offline dry-run 한정)·T1~T5 구현·spec-verify 통과
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099", "101", "102", "104", "105", "106", "108", "109", "110", "111", "112"]
---

# 113 소급 등록 dry-run (089 X5-Backfill 1단계, 110 B5)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `922600a`(112 Done).
> 정의 출처: 089 3·7절(소급 CLI), 102 3~10절(사실·결측·허용 목록), 104 3·4·11절(artifact), 105 7절(기록기가 `analysis_key`를 salt 키로 바꿈), 110 1~5절·B5(스냅샷·소급 인자·stub 정책),
> 099 outbox 타입(`RunOpening`·`TerminalEvent`), 094 `keys.analysis_key`, 089 2절 `load_tracking_config`, 실제 `tests/test_architecture.py`·`db/database.py`·`ingest/orchestrator.py`(stub 처리기).
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다. **실제 등록·쓰기·네트워크·G-Z5는 113 범위가 아니다(C2 미결).**

## 배경

089 7절은 "이미 끝난 분석을 재분석 없이 읽기 전용 DB에서 MLflow에 등록하는 CLI"를 약속했고, 110은 그 읽기·사실 조립을 만들었다(B5: `run_kind=backfill` 인자로 110 그대로).
남은 일은 (1) 앱 DB를 **정말로** 읽기 전용으로 여는 것, (2) 110 사실을 102 페이로드·104 artifact로 **실제 등록과 같은 모양**으로 조립하는 것, (3) 그 결과를 네트워크 없이 사람이 대조할 수 있게 보여 주는 것이다.
113은 이 셋을 dry-run 하나로 만든다. 실제 등록(중복 검색·생성·멱등)은 조립 결과를 **그대로 재사용**하는 후속 스펙(FB-1)이다.

### 실제 코드 대조 (읽기 전용 probe, 제품 미수정, 합성 값만)

저장소 밖 임시 스크립트(scratchpad `p113/probe_*.py`)로 확인했다. 실제 DB·`data/`·`.env`·네트워크 없음.

1. **경로를 그대로 URI에 넣으면 읽기 전용이 깨진다.** 경로 `…/sp ace #q&mode=rw %25 한글.db`를 `file:<경로>?mode=ro`로 그대로 열면 `#`에서 URI가 끊겨 `mode=ro`가 사라지고, SQLite가 **`sp ace`라는 빈 파일을 새로 만든 뒤** `no such table`로 실패했다(쓰기 발생).
   퍼센트 인코딩(`quote(posix, safe="/:")`) URI로 열면 같은 파일을 읽고(행 `[1, 2]`), `INSERT`는 `attempt to write a readonly database`, 파일 바이트는 그대로였다. 089 7절의 `sqlite:///file:<path>?mode=ro&uri=true` 형태는 경로를 이스케이프하지 않는다(계약 충돌 C2).
2. **없는 파일·DB가 아닌 파일.** `mode=ro`는 없는 경로를 만들지 않고 `unable to open database file`, 아무 바이트 파일은 `file is not a database`다. 기본(`rwc`) 모드였다면 없는 경로에 빈 DB가 생긴다.
3. **WAL.** 쓰는 쪽이 열려 있고(커밋 행은 `-wal`에만, 커밋 안 한 행 하나 진행 중) 읽기 전용으로 읽으면 커밋 행만 보이고 본 파일·`-wal` 바이트·`-shm` 크기·mtime이 바뀌지 않는다.
   **단, 쓰는 쪽이 닫혀 `-wal`·`-shm`이 없는 WAL DB를 읽기 전용으로 열면 SQLite가 `-shm`(32 KiB)·`-wal`(0 B) 보조 파일을 만들고 닫은 뒤에도 남긴다**(본 파일 바이트는 그대로). `immutable=1`만 이를 피하지만 동시 쓰기를 무시해 찢어진 읽기를 허용하므로 쓰지 않는다(D4).
   지금 앱 DB는 WAL이 아니다(`db/database.py`에 `journal_mode` 없음, `PRAGMA journal_mode` = `delete`). delete 모드에서는 보조 파일·바이트·mtime 모두 그대로이고 `PRAGMA journal_mode=WAL`도 읽기 전용이라 거절된다.
4. **읽는 동안의 일관성(110 O4).** 110 읽기는 SELECT 5개다. pysqlite는 SELECT만으로 트랜잭션을 열지 않으므로 그 사이 앱이 쓰면 섞인 스냅샷이 될 수 있다. 읽기 전용 연결에서 `BEGIN`(deferred)은 허용된다.
   WAL: 트랜잭션 안 두 번째 SELECT는 사이에 커밋된 행을 보지 않고 쓰는 쪽도 막히지 않는다. delete: 일관되지만 **읽는 동안 쓰는 쪽이 `database is locked`까지 기다린다**(앱 기본 대기 5초, 읽기는 SELECT 5개) — D7.
5. **조립이 재사용된다.** 파일 DB에 110 S1·S2를 넣고 위 방식으로 연 엔진 → 110 `read_analysis_snapshot` → `snapshot_analysis_facts(run_kind=BACKFILL, …)` → 102 `build_run_payload` → 110 `snapshot_artifact_facts` → 104 `build_artifact_bundle`이 그대로 돈다.
   S1: 결측 32개 모두 `not_recorded_at_analysis_time`, 지표 66개, artifact 11개(합 31,353 B, `manifest.json` 포함), artifact 부분 결측은 `plots/distributions.svg#chunk_wall` 하나. 출력 JSON에 합성 `SECRET` 없음, DB 바이트 그대로, 소켓을 막아도 성공.
   같은 묶음으로 만든 `RunOpening`(`start_time_ms=created_ms`)·`TerminalEvent`가 099 `_validate_opening`·`_validate_record`와 105 `encode_artifact_facts`(종료 기록 일치 검사)를 통과한다 — 실제 등록이 같은 값을 그대로 큐에 넣을 수 있다.
   **artifact 크기는 salt와 무관하다**(키가 늘 32자). 서로 다른 salt 둘의 11개 파일 크기가 같고 sha256만 다르다.
6. **stub 여부는 DB에서 알 수 없다(110 B5).** `stub_processor`는 구간을 돌려주지 않으므로(`orchestrator.py`) stub 분석과 "PANNs가 돌았지만 찾은 것 없음"·"분류 전에 실패"는 모두 `segments` 0행 = `models == ()`다.
   반례: 같은 S1에 `classifier_is_stub=True`를 주면 지표가 66 → 16개로 줄고 `classifier_stub` 결측 11개가 생긴다. 반대로 0행 분석에 `False`를 주면 "PANNs가 아무것도 못 찾음"이라는 **측정된 0**처럼 보인다. 어느 쪽도 추정이다(D1).
7. **102는 시계 역전을 막지 않는다.** `registered_ms=0`(종료 시각보다 앞)도 그대로 `tracksync.registered_at=1970-…`이 된다. 113이 거절한다(D6).
8. **Git SHA.** 089 3절은 `tracksync.git_sha = SETLISTER_GIT_SHA`다. 소급에서 이 값은 **등록하는 CLI의 코드**이지 원래 분석을 돌린 코드가 아니다(110도 `git_sha`를 호출자 인자로 남김). 그대로 쓰면 S1 Run에 `0123abc`가 원래 분석의 코드처럼 붙는다(C3, D5).
9. **의존 방향.** 089 7절은 `python -m setlister.tracking.backfill`이지만 102 10절·110 R9가 "`tracking`은 `pipeline`을 import하지 않는다"고 확정했고 110 T1 테스트가 `tracking/**`의 `analysis_snapshot` import를 `ast`로 막는다. 소급 CLI는 110을 써야 하므로 `setlister.pipeline`에 둔다(C1).
   `tests/test_architecture.py`는 `api`·`ingest`·`db`가 `setlister.pipeline`을 import하지 못하게 할 뿐이라, 새 모듈이 `setlister.db.models`·`setlister.tracking.*`를 import하는 것은 허용된다.
10. **`setlister.db.models` import는 앱 엔진을 만든다.** `db/database.py`가 import 때 `make_engine()`(환경 변수 `SETLISTER_DATABASE_URL`, 기본 `sqlite:///data/setlister.db`)을 만든다. `create_engine`은 연결하지 않으므로 파일이 생기지 않지만, CLI는 그 엔진·`SessionLocal`을 **쓰지 않고** 자기 엔진만 쓴다(T5가 임시 작업 폴더에 `data/`가 생기지 않음을 확인).
11. **argparse의 사용법 오류는 종료 코드 2다.** 089 7절의 "종료 상태가 아니면 2"와 겹친다(C4).

## 범위와 완료 조건

T1~T5로 끝난다. 바꾸는 제품 파일은 새 모듈 둘이다.

- `src/setlister/pipeline/backfill_plan.py` — 순수 조립(스냅샷·사실 → `RunPlan`, 소급 정책, dry-run JSON). 시계·환경 변수·파일·DB·네트워크 없음.
- `src/setlister/pipeline/backfill.py` — CLI(`python -m setlister.pipeline.backfill`): 인자, 읽기 전용 열기, 시계 한 번, 설정에서 salt, 출력.

테스트는 새 파일 `tests/backfill_fixtures.py`(도우미)·`tests/test_backfill_plan.py`(unit, in-memory)·`tests/test_backfill_read_only.py`(integration, 임시 파일 DB)·`tests/test_backfill_cli.py`(integration, 임시 파일 DB)다.
합성 행만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: `src/setlister/tracking/*`(089·094·099·102·104·105·106), `src/setlister/pipeline/*` 중 새 두 파일 밖(110 `analysis_snapshot.py`·111 `live_facts.py`·108·109 어댑터 포함), `ingest/*`·`api/*`·`db/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
기존 테스트·도우미(`tests/analysis_snapshot_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/segment_facts_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, 의존성·락파일·`docs/`·`specs/README.md`.

**113은 아무것도 등록하지 않는다.** `--dry-run`이 없는 실행은 DB를 열기 전에 `registration_not_enabled`(종료 코드 10)로 거절하고, dry-run으로 바꿔 실행하지 않는다.
outbox·REST·업로더·기록기를 import하지 않으며, 앱 DB·outbox·`analysis_tracking`에 쓰지 않는다. G-Z5는 닫힌 채고 C2(멈춘 행 폐기 방침)를 추정하지 않는다.

## 사용자 스토리

- 운영자로서 끝난 분석 하나가 MLflow에 **정확히 어떤 Run·artifact로 들어갈지**를 재분석·전송 없이 미리 보고 싶다.
- 운영자로서 그때 측정하지 않은 값이 0이나 현재 코드 상수가 아니라 **결측 이유**로 보이고, 판단할 수 없는 분석(stub 여부 불명)은 추정 대신 **거절**되길 원한다.
- 사용자로서 내 영상 제목·URL·채널·트랙 제목·메모·추천 곡명·DB 경로가 미리보기 출력에도 나오지 않길 원한다.
- 운영자로서 미리보기가 운영 DB를 바꾸거나 새 파일을 만들지 않길 원한다.

## 요구사항

- R1 (089 7절, D3·D4). `open_read_only(path)`는 실제 파일만 받아 퍼센트 인코딩한 `file:` URI를 `mode=ro`로 열고 `PRAGMA query_only=ON`을 건다. 없는 경로·폴더·DB 아닌 파일은 `DatabaseUnavailableError`이고 파일을 만들지 않는다. `immutable`·`nolock`을 쓰지 않는다.
- R2 (110 O4, D7). 스냅샷 읽기는 읽기 전용 연결의 트랜잭션 하나(`BEGIN` deferred) 안에서 한다. 쓰기·`commit`을 하지 않는다(세션 종료의 rollback은 읽기 트랜잭션 해제다).
- R3 (089 7절). 종료 상태가 아니거나 없는 분석은 `not_terminal`(종료 코드 2)로 거절한다. 재분석·병합·계측을 하지 않는다.
- R4 (110 B5, D1). 구간이 0행이면(`models == ()`) stub인지 측정된 0인지 정할 수 없으므로 `classifier_undetermined`(3)로 거절한다. 구간 행이 있으면 그 행을 쓴 분류기는 stub이 아니다(stub은 행을 쓰지 않는다) — `classifier_is_stub=False`.
- R5 (089 3절, 110 4절, D5·D6). 소급 사실은 `run_kind=BACKFILL`, `terminal_ms = epoch_ms(updated_at)`, `registered_ms = as_of_ms =` 실행 시각(한 번 읽음), `git_sha=None`, `resource_supported=False`다. `registered_ms < terminal_ms`면 `clock_before_terminal`(8)로 거절한다.
- R6 (재사용). `assemble_run(snapshot, facts, *, analysis_key, start_time_ms)`는 run_kind와 무관하게 102 페이로드에서 `RunOpening`·`TerminalEvent`·결측을, 110·104에서 artifact 묶음을 만든다. 이 값은 105 `encode_artifact_facts`의 일치 검사를 통과한다(실제 등록·Z2-Live가 그대로 쓸 수 있다).
  artifact 조립 실패(`ValidationError`·`ArtifactPrivacyError`)는 Run을 막지 않고 `artifact_status`로 드러낸다(기록기와 같은 규칙). 페이로드 실패는 막는다.
- R7 (094, D2). `analysis_key`는 089 2절 설정의 salt로 094 `analysis_key(salt, source_id, created_at)`다. 추적 설정이 없으면 `tracking_disabled`, 잘못되면 `tracking_config_invalid`(둘 다 7)다. salt·URI는 출력에 없다.
- R8 (NFR-04, 출력). 성공 출력은 계약 3.3절의 정확한 JSON 하나(정렬 키, ASCII)다: Run 열기·종료 기록 전부, 결측 목록, artifact 경로·형식·크기·sha256, 시각 넷. artifact 내용·`source_id`·DB 경로·salt·예외 문구는 없다. 거절 출력도 이유 코드만 있는 JSON 하나다.
- R9 (no network, no writes). 새 모듈은 계약 1절 import만 쓴다(`httpx`·`socket`·`urllib.request`·`setlister.tracking.{rest,sender,uploader,lifecycle,recorder,spool,batch}`·`setlister.ingest`·`setlister.api`·`logging` 금지). 실행 뒤 DB 파일 바이트·mtime·폴더 목록이 그대로다.
- R10 (거절은 거절). `--dry-run`이 없으면 DB·환경 변수를 읽기 전에 `registration_not_enabled`(10)다. 사용법 오류는 64다(argparse의 2와 분리). `--source-id`는 `1..9223372036854775807`(SQLite INTEGER, 양끝 포함)이고 범위 밖은 환경·DB·시계 전에 64다(F1).

## 수용 기준

- AC-1 (R6). 110 S1(실시간 `live_facts`·소급 사실)·S2(`upload_live_facts`)의 `assemble_run`이 102·104를 직접 부른 결과와 같다(`opening.tags`·`terminal.record`·`missing`·`bundle`). 105 `encode_artifact_facts(plan.artifacts, opening=plan.opening, terminal=plan.terminal)`가 성공한다.
  음량 `[50, 101]`은 `artifact_status=invalid_input`이고 Run 부분은 남는다. 잘못된 키는 `ValueError`다.
- AC-2 (R4, R5). S1 소급 계획은 결측 32개 모두 `not_recorded_at_analysis_time`, 지표 66개, `tracksync.git_sha=unknown`, `start_time_ms=T0`, `end_time_ms=T0+270000`이다. S2·S0(구간 0행)은 `classifier_undetermined`, `pre_merge`·`mixed`는 `unmerged_segments`, 잘못된 모델 이름은 `invalid_stored_data`, `registered_ms=T0+269999`는 `clock_before_terminal`이다.
- AC-3 (R8). dry-run JSON이 계약 3.3절 모양과 같고 `canonical_json` 바이트로 결정적이다. 합성 `SECRET`·salt·`source_id`·경로 토큰이 없다. 거절 JSON은 키 셋 `{report_schema, status, reason}`이다.
- AC-4 (R1, R2, R9). 특수 문자 경로(공백·`#`·`&`·`%`·한글)를 읽기 전용으로 읽고, 쓰기·`journal_mode=WAL`이 거절되며, delete 모드 DB의 바이트·mtime·폴더 목록이 그대로다. WAL(쓰는 쪽 열림)은 커밋 행만 보이고 본 파일·`-wal` 바이트가 그대로다. 없는 경로·폴더·DB 아닌 파일은 `DatabaseUnavailableError`이고 파일이 생기지 않는다.
  같은 세션의 두 SELECT 사이에 커밋된 행이 보이지 않는다(WAL). 이스케이프하지 않은 URI 반례가 다른 파일을 만든다(이유 고정).
- AC-5 (R3, R7, R8, R9, R10). CLI가 계약 5절 종료 코드표대로 끝나고, 성공·거절 모두 stdout에 JSON 하나·stderr 빔이다. 소켓을 막아도 S1이 성공하고, 실행 뒤 DB 바이트·폴더 목록이 같고 작업 폴더에 `data/`가 생기지 않는다.
  `--dry-run` 없음은 없는 DB 경로·접근하면 실패하는 환경으로도 10이다. 새 모듈 import가 계약 1절 집합과 같다(`ast`).

## 결정 (2026-12-23 총괄 승인 — `79ac9de` 권고 그대로, offline dry-run 한정)

| ID | 질문 | 권고(이 설계의 기본값) | 대안 | 영향 태스크 |
|---|---|---|---|---|
| D1 | 구간 0행 분석의 stub 여부(110 B5) | **승인: 거절** `classifier_undetermined`(3). 구간 행이 있으면 `is_stub=False`(stub은 행을 쓰지 않음, 행의 `model`이 근거) | (b) 102 v2: `is_stub: bool \| None` + 결측 이유 `classifier_unknown`(102 계약 변경, 총괄) · (c) 운영자 선언 플래그(출처 태그가 없어 102 변경 필요) | T2 |
| D2 | dry-run의 키 출처 | **승인:** 실제 등록과 같은 salt 키(089 2절 설정 필수). 설정이 없으면 7 | salt 없이 자리 키(크기는 같고 sha256만 다름) — "정확한 미리보기"가 아님 | T5 |
| D3 | DB 인자 | **승인:** `--database PATH` 필수, 파일 경로만(`sqlite:`·`file:`로 시작하면 사용법 오류). 환경 변수 `SETLISTER_DATABASE_URL`로 기본값을 채우지 않음 | 089 7절 URL 형식 해석(이스케이프 문제, 관찰 1) | T4·T5 |
| D4 | WAL 보조 파일 | **승인:** `immutable` 금지. 닫힌 WAL DB에서 SQLite가 만드는 `-shm`·`-wal` 보조 파일은 DB 내용 쓰기가 아닌 남는 부작용으로 문서화(지금 앱 DB는 delete 모드) | `immutable=1`(동시 쓰기 무시, 찢어진 읽기) · WAL DB 거절 | T4 |
| D5 | 소급 Run의 `git_sha` | **승인:** `None` → `tracksync.git_sha=unknown`(원래 분석의 코드는 기록되지 않음) | 089 3절대로 `SETLISTER_GIT_SHA`(등록 CLI의 코드가 원래 분석 코드처럼 보임) · 새 태그 `tracksync.registered_by_git_sha`(102 허용 목록 변경) | T2 |
| D6 | Run 시각 | **승인:** `start_time_ms = created_ms`(원래), `end_time_ms = epoch_ms(updated_at)`, `registered_at = as_of =` 실행 시각 한 번. 시계가 종료보다 앞이면 거절(8) | `start_time_ms = registered_ms`(MLflow에서 시작 > 종료) | T2 |
| D7 | 읽기 일관성 | **승인:** 짧은 읽기 트랜잭션 하나(`BEGIN` deferred, 대기 2초)가 스냅샷 SELECT 5개만 감싸고 키·조립·렌더링 **전에** 끝난다(세션 닫음). delete 모드에서는 그 짧은 동안 앱 쓰기가 기다린다(문서화된 경합) | 트랜잭션 없음(110 O4 섞인 스냅샷 위험) | T4 |
| D8 | 모듈 위치 | **승인:** `setlister.pipeline.backfill`·`backfill_plan`(102 10절·110 R9 강제) | 089 7절 `setlister.tracking.backfill`(110 T1 테스트 실패) | T1~T5 |

## 계약 충돌 (선행 문서는 고치지 않음 — 총괄이 089 7절·3절을 정리. 아래 113 처리는 총괄 승인됨)

| ID | 충돌 | 근거 | 113의 처리 |
|---|---|---|---|
| C1 | 089 7절 모듈 `setlister.tracking.backfill` ↔ 102 10절·110 R9 "`tracking`은 `pipeline`을 import하지 않음" | 관찰 9 | D8. 명령은 `python -m setlister.pipeline.backfill` |
| C2 | 089 7절 `--database sqlite:////…` · `sqlite:///file:<path>?mode=ro&uri=true` ↔ 경로 이스케이프 | 관찰 1(반례가 파일을 만듦) | D3. 경로를 받아 내부에서 인코딩한 URI를 `creator`로 연다 |
| C3 | 089 3절 `tracksync.git_sha = SETLISTER_GIT_SHA`(live·backfill 구분 없음) ↔ "측정하지 않은 값은 추정하지 않음"(R9) | 관찰 8 | D5 |
| C4 | 089 7절 "종료 상태가 아니면 2" ↔ argparse 사용법 오류 2 | 관찰 11 | 사용법 64, 2는 `not_terminal`만 |
| C5 | 089 3절 파라미터 `recognizer` ↔ 102 v1 `recognition.*` | 102가 나중 확정 | 102 `build_run_payload`를 따른다(변경 없음) |
| C6 | 110 B5 stub 정책 미결 | 관찰 6 | D1(거절). 추정하지 않음 |

## 범위 밖 (후속)

| ID | 내용 | 113과의 접점 | 막는 것 |
|---|---|---|---|
| FB-1 실제 등록(089 7절·옛 T13) | `--register`(별도 명시 플래그). `RunPlan`을 그대로 099 outbox `register`·`add_terminal(..., artifact_spool=encode_artifact_facts(...))`에 넣고 099 송신기의 검색 후 생성을 재사용. 쓰기 대상은 outbox DB뿐(앱 DB 아님) | `assemble_run`·`backfill_plan`·`RunPlan` | **G-Z5(C2 사용자 결정)**, 총괄 배정 |
| FB-2 중복 키 검사 | (1) 로컬: outbox에 같은 키 행 → `DUPLICATE`(같은 사실)·`CONFLICT`(다른 사실, 첫 기록 유지, 102 10절). 실시간으로 이미 기록된 분석은 키가 같아(094) 소급이 새 Run을 만들지 않음. (2) 원격: `runs/search` 태그 검색(099 송신기), 2개 이상이면 가장 이른 Run. 출력 `{"status":"exists","run_id":…}` | `analysis_key`가 실시간과 같음 | FB-1 |
| FB-3 멱등 | 같은 분석 두 번 등록 → outbox `DUPLICATE`, Run 1개. 사용자가 트랙을 바꾼 뒤면 `as_of`가 달라 `CONFLICT`(첫 기록 유지, 110 O5) — 소급을 "갱신"으로 쓰지 않음 | `as_of_ms` | FB-1 |
| FB-4 Z2-Live 재사용(112 F1) | F1 `finished`가 111 `live_analysis_facts` 뒤 `assemble_run(..., start_time_ms=registered_ms)`로 같은 묶음을 만듦 | `assemble_run` | 112 F1·F2 배정, G-Z5 |
| FB-5 102 v2 | D1 (b) 또는 D5 새 태그를 택하면 102 계약·허용 목록 변경 | — | 총괄 |
| FB-6 분석 1 대조(089 옛 T17) | Dev 컨테이너에서 `--dry-run` 실행·DB 대조 | CLI | Dev 금지(이 배정), G-Z6 |

그 밖: Z6 멈춘 행 CLI, 인식(109·B6, `recognition=None`), 자원 계측, 실제 DB·Dev·MLflow·e2e.

## 결정 기록

- 2026-12-23 정정 F1(T5 검토 `2415802` → 총괄 승인): `--source-id 2^63`이 SELECT 바인딩 `OverflowError`로 종료 코드 1·stderr traceback이 됐다(AC-5 위반, 쓰기·노출 없음). `--source-id`를 `1..9223372036854775807`로 정하고 범위 밖은 1단계 `USAGE`(64)로 막는다(계약 5절·6.5절). 6단계에서 `OverflowError`를 `NOT_TERMINAL`로 바꾸는 대안은 DB를 연 뒤라 택하지 않았다. 수정은 T5 `--fix`(새 태스크 없음).
- 2026-12-23 설계(Claude, 이 스펙): 조립(`backfill_plan`)과 입출력(`backfill`)을 나눈다. 조립은 run_kind를 받지 않고 사실에서 읽어 FB-1·FB-4가 그대로 쓴다. 새 pydantic 모델은 `RunPlan` 하나, 새 Protocol·추상 클래스 없음.
- 2026-12-23 설계: 출력은 `canonical_json`(104, 정렬 키·ASCII·`allow_nan=False`)을 그대로 쓴다. 시각 넷은 페이로드 태그 값을 옮길 뿐 다시 계산하지 않는다.
- 2026-12-23 설계: 거절 이유는 열거형 하나(`BackfillRefusal`)와 종료 코드표 하나다. 예외 문구·입력값을 출력하지 않는다(경로·SQL 오류에 사용자 경로가 섞일 수 있음).
- 2026-12-23 총괄 승인(`79ac9de` 기준): D1~D8을 권고 그대로, C1~C6은 위 표의 113 처리대로 승인. **offline dry-run에만 해당한다.**
  - D1: 구간 0행은 분류기를 추정하지 않고 `classifier_undetermined`로 거절한다.
  - D2: 설정된 salt가 필수이고 salt는 어떤 출력에도 찍지 않는다.
  - D3: 명시적 파일 경로만 받아 내부에서 이스케이프한 URI로 연다(환경 변수 기본값 없음).
  - D4: `immutable` 없음. 닫힌 WAL DB의 `-shm`·`-wal` 보조 파일 생성은 문서화된 부작용으로 남긴다.
  - D5: 원래 분석의 Git SHA는 알 수 없으므로 `unknown`.
  - D6: 시각은 위 표 D6 그대로.
  - D7: 읽기 트랜잭션은 스냅샷 읽기만 감싸고 비싼 조립·렌더링 전에 끝난다. delete 모드 쓰는 쪽 대기는 문서화된 경합으로 남긴다.
  - D8: 모듈은 `setlister.pipeline`.
  - 이 승인은 **106 C2 승인이 아니다.** 실제 등록·활성화(FB-1, G-Z5)는 여전히 범위 밖이고 승인되지 않았다.

## 미결 사항

- 113 안의 미결 없음(D1~D8·C1~C6 2026-12-23 승인). 089 7절·3절 문서 정리는 총괄 몫(공유 문서), 실제 등록은 106 C2·G-Z5 결정 뒤 FB-1.
- T1 착수 확인(2026-12-23, `79ac9de`): contract 2절이 쓰는 110 `AnalysisSnapshot`·`snapshot_artifact_facts(…, analysis_key=)`, 104 `ArtifactBundle`·`ArtifactFacts`·`ArtifactPrivacyError`·`build_artifact_bundle`, 099 `RunKind.BACKFILL`·`RunOpening`·`TerminalEvent`, 102 `AnalysisFacts`·`MissingReason`·`build_run_payload`(`RunPayload.opening_tags`·`outcome`·`end_time_ms`·`record`·`missing`), 105 `encode_artifact_facts(facts, *, opening, terminal)`, 도우미 110 `seed_s1`·`seed_s2`·`live_facts`·`backfill_facts`·`upload_live_facts`·`SECRET`·`CREATED`·`UPDATED`, 104 `LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`, 102 `T0`가 모두 있다. T1은 선행 변경 없이 시작할 수 있다.

## 검증 기록

- 2026-12-23 spec-verify(Claude, 총괄 배정 독점 계산). 커밋 범위 `c0bef62..9470806`(구현 `cccf3ee`·`e941f76`·`396912e`·`5cb00f3`·`07ea193`·`82da513`). 합성 입력만, `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`. 설치·모델·실제 OS 자원 수집·네트워크·`.env`·실제 데이터·Dev·포트·E2E·push 없음.
- 백엔드 VERIFY 원문(`.agent-reports/113-verify-*.log`): `ruff check .` "All checks passed!", `ruff format --check .` "829 files already formatted", `mypy` "Success: no issues found in 116 source files", `pytest -q` **2417 passed, 13 deselected**(e2e 마커, 이 배정 범위 밖), 8 warnings(서드파티 deprecation·librosa, 113 무관) — "Required test coverage of 100% reached", TOTAL 7887문·0 누락·1748분기·0 부분, `backfill.py` 95문·12분기 100%, `backfill_plan.py` 78문·8분기 100%.
- 기존 테스트 보존 목록(`test_architecture.py`·`test_analysis_snapshot*.py`·`test_live_facts.py`·`test_tracking_*.py`, `--no-cov`): **755 passed**. 113 세 테스트 파일 `-v`: **66 passed**(실패·건너뜀 0; tasks.md 목록 28개 이름 65건 + 보조 1건).
- 프론트엔드: 113은 백엔드만 바꾼다(`922600a..HEAD`에 `frontend/` 변경 0건) — 실행 대상 아님. 화면 확인: UI 도메인 없음(해당 없음).

| AC | 테스트 (tasks.md, `-v` 실행 목록에서 확인) | 결과 |
|---|---|---|
| AC-1 | `test_backfill_plan.py::test_assemble_run_matches_the_payload_and_bundle`(3)·`test_assembled_run_passes_the_spool_consistency_check`(3)·`test_artifact_failures_keep_the_run`(2)·`test_invalid_analysis_key_is_refused`(3)·`test_plan_module_imports_and_dependency_direction` (+ 목록 밖 보조 `test_invalid_model_is_refused_before_assembly` — 6.2절 `PANNs@1.0`) | 12(+1) passed |
| AC-2 | `test_backfill_plan_marks_unrecorded_measurements`·`test_empty_segments_are_classifier_undetermined`·`test_unmerged_and_invalid_rows_are_refused`·`test_clock_before_terminal_is_refused`·`test_policy_never_claims_stub_or_a_current_git_sha` | 5 passed |
| AC-3 | `test_dry_run_report_has_exactly_the_contract_keys`·`test_dry_run_report_lists_artifact_paths_and_sizes`·`test_dry_run_report_carries_no_private_text`·`test_report_without_artifacts`·`test_refusal_report_is_the_reason_only`(10) | 14 passed |
| AC-4 | `test_backfill_read_only.py::test_read_only_uri_escapes_the_path`·`test_special_path_reads_without_writing`·`test_unescaped_uri_counterexample_creates_a_file`·`test_wal_reader_sees_only_committed_rows_and_changes_no_bytes`·`test_one_session_reads_one_snapshot`(2)·`test_unavailable_databases_are_not_created` | 7 passed |
| AC-5 | `test_backfill_cli.py::test_dry_run_prints_the_plan_and_changes_nothing`·`test_refusals_map_to_exit_codes`(11)·`test_without_dry_run_nothing_is_read`·`test_usage_errors_exit_64_without_stderr`(10)·`test_defaults_read_the_process_environment`·`test_cli_module_imports_and_dependency_direction`·`test_source_id_beyond_sqlite_integer_is_usage`(2) | 27 passed |

- 계약 대조(contract 1~5절 ↔ 코드, 통과): 1절 import 집합은 두 모듈의 `ast` 테스트가 `==`로 고정(통과), 금지 import(`httpx`·`socket`·`logging`·`setlister.api`·`ingest`·`db.database`·`tracking.{rest,sender,uploader,lifecycle,recorder,spool,batch}`) 제품 코드에 없음(`socket`은 테스트 도우미 `block_network`에만). 4절 `read_only_uri`·`open_read_only` 규칙 1~5와 오류 문구 하나, 5절 `EXIT_CODES` 표·`main` 단계 1~9(F1 범위 `1..9223372036854775807`가 1단계, `--dry-run` 없음 10이 환경·DB·시계 전, 세션이 `read_analysis_snapshot` 직후 닫히고 키·조립·렌더링은 그 밖, 4~9 `finally: engine.dispose()`)가 문구 그대로다.
  D1~D8: D1 0행 거절(AC-2), D2 설정 salt 필수·출력 없음(AC-3·AC-5), D3 `--database` 파일 경로만(`sqlite:`·`file:`·`://` 64), D4 `immutable`·`nolock` 없음, D5 `git_sha=unknown`, D6 시각(AC-2), D7 짧은 읽기 트랜잭션(AC-4·AC-5), D8 `setlister.pipeline` — 모두 코드·테스트와 일치. CONTRIBUTING 3.1: diff에 `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `pragma: no cover` 없음, 새 pydantic 모델은 `RunPlan` 하나, 새 Protocol·추상 없음.
- 범위 확인: `922600a..HEAD`의 113 스펙 폴더 밖 변경은 새 여섯 파일(`backfill.py`·`backfill_plan.py`·`backfill_fixtures.py`·`test_backfill_{plan,read_only,cli}.py`)뿐이고, "수정 파일이 아닌 것"(`tracking/*`·`ingest`·`api`·`db`·`segmentation`·`recognition`·`scripts`·`docs/`·`specs/README.md`·`pyproject.toml`·`uv.lock`·`test_architecture.py`·`conftest.py`·기존 도우미·`analysis_snapshot.py`·`live_facts.py`)은 `git diff --quiet` rc=0. `src/`에서 두 새 모듈을 부르는 곳 0곳, `pyproject` 진입점 없음 — **등록·활성화 없음**.
- 합성 서브프로세스 CLI 스모크(추적 테스트 아님, scratchpad `p113/smoke_cli.py`, `.agent-reports/113-verify-smoke.log`, **22/22**): 새 임시 폴더에 합성 S1·S2 delete 모드 DB(`SPECIAL_NAME` 특수 문자 경로), 빈 임시 cwd, `SETLISTER_*` 없는 기본 환경에서 `python -m setlister.pipeline.backfill`을 실제 자식 프로세스로 실행(그대로 11경우 + 소켓 `connect`·`connect_ex`·`create_connection`·`getaddrinfo`를 import 전에 막은 `runpy` 11경우).
  S1 0 `ready`(`git_sha=unknown`·`run_kind=backfill`·artifact 11개), S2 3, 없는 id·`2^63-1` 2, `--dry-run` 없음(없는 DB) 10, 없는 DB 6, 추적 환경 없음 7, `2^63`·`0`·`sqlite:///…`·`--help` 64. 모든 경우 stdout JSON 문서 하나(정렬 키·`indent=2`·ASCII), stderr 빔, 거절 키 셋 `{report_schema, status, reason}`, `SECRET`·salt·`PATH_TOKEN`·임시 경로·`missing.db`·추적 URI·`"source_id"` 없음, DB `fingerprint` 같음, cwd 빈 채(`data/` 없음), 없는 DB 미생성, 네트워크 시도 없음.
- 추가 탐침(`.agent-reports/113-verify-probe-salt.log`): 같은 S1·같은 시계에서 salt 둘의 artifact 경로·크기는 같고 sha256·Run 태그(키)는 다르다 — 크기가 salt에 의존하지 않는다.
- 관찰(결함 아님, 고치지 않음): Windows 텍스트 모드 stdout이 `\n`을 `\r\n`으로 바꿔 자식 프로세스 출력 바이트는 CRLF다(계약 5절 9단계가 `str`을 텍스트 stdout에 쓰게 정함). `\r\n`을 `\n`으로 되돌리면 `canonical_json` 바이트와 같다. 운영 대상(Linux 컨테이너)에서는 변환이 없다. 바이트 그대로가 필요해지면 FB-1에서 `sys.stdout.buffer` 사용을 계약으로 정한다.
- 결과: test-pipeline 백엔드 전 단계 통과(E2E·프론트 범위 밖), AC-1~5 모두 실행된 테스트로 통과, 계약 1~5절·D1~D8과 코드 일치 → **Done**. `specs/README.md` 현황 갱신은 총괄 몫(공유 문서).
- 후속 의존(범위 밖 표 그대로): FB-1 실제 등록은 **G-Z5(106 C2 사용자 결정)**·총괄 배정 뒤, FB-2 중복 검사·FB-3 멱등은 FB-1 뒤, FB-4 Z2-Live 재사용은 112 F1·F2 배정과 G-Z5 뒤, FB-5 102 v2는 총괄 결정, FB-6 분석 1 대조는 Dev 허용·G-Z6 뒤. 089 7절·3절 문서 정리(C1~C4)는 총괄 몫.
