---
id: "114"
title: 멈춘 outbox 행 읽기 전용 조회 CLI (이유·스풀 유무·크기, 쓰기·이동·네트워크 없음)
status: Done           # 2026-12-23 spec-verify 통과(Claude). 설계·D1~D11 총괄 승인 `57405e5`(오프라인 조회 한정)
milestone: Post-MVP
domains: [ING]
prd: [NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "099", "101", "105", "106", "113"]
---

# 114 멈춘 outbox 행 읽기 전용 조회 (Z6-Ops 1단계)

> 작성 기준: 통합 브랜치 `integration/backend-tracking`, HEAD `c0c5cc4`(113 Done).
> 정의 출처: 099 contract 3~5·8절(`stopped`·`StopReason`·`requeue`·Z6-Ops "멈춘 행 목록 조회 CLI는 후속"), 101 contract 2절·G-Z6(outbox 경로), 105 contract 3·4절·spec Q5·F3(스풀 보존·크기),
> 106 spec Q2·후속 조건 C2·F3(멈춘 행 보존, 폐기 방침은 사용자 결정), 113 contract 4절·D3·D4(읽기 전용 열기·경로 이스케이프·WAL 보조 파일), 089 2절(salt). 실제 `tracking/outbox.py`·`lifecycle.py`·`sender.py`·`rest.py`.
> 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·`docs/`·선행 스펙 문서는 바꾸지 않았다.
> **114는 아무것도 바꾸지 않는다: 삭제·`requeue`·`finalize`·자동 정리·활성화·전송자·실제 운영 없음.** 106 C2(멈춘 행 폐기 방침, 사용자 결정 대기)를 추정하지 않고, C2와 무관하게 쓸 수 있다.

## 배경

099는 48번 실패·영구 오류·생성 미확인 한도에서 행을 `stopped`로 멈추고, 106은 artifact 스풀이 없거나 깨진 행도 `stopped`로 멈춘다. 멈춘 행은 스풀(최대 8 MiB)과 함께 남는다(105 Q5·106 Q2).
지금 운영자가 멈춘 행을 보려면 outbox 파일을 직접 열어야 한다. 그러면 원문 태그·스풀 본문·오류 문구가 그대로 보이고, 제품 엔진으로 열면 파일이 바뀔 수 있다(아래 관찰 1~3).
114는 **멈춘 행만, 정해진 필드만, 파일을 바꾸지 않고** 보여 주는 CLI 하나를 만든다. 요청 단위 `requeue`(FO-1)와 폐기(FO-2, C2 뒤)는 이 출력을 근거로 쓰는 후속이다.

### 실제 코드 대조 (읽기 전용 probe, 제품 미수정, 합성 임시 파일만)

저장소 밖 임시 스크립트(scratchpad `p114/probe_outbox.py`·`probe_more.py`·`probe_reader.py`, 로그 같은 폴더)로 확인했다. 실제 DB·outbox·`data/`·`.env`·네트워크 없음. Python 3.12.10, SQLite 3.49.1.

1. **제품 엔진으로 여는 것 자체가 쓰기다.** `make_outbox_engine(path)`의 연결 훅이 매번 `PRAGMA journal_mode=WAL`·`synchronous=FULL`을 걸고, 엔진의 `begin`은 `BEGIN IMMEDIATE`다.
   - 없는 경로: 첫 연결만으로 `new.db`(4 KiB)·`-shm`·`-wal`이 생긴다(스키마 호출 전).
   - delete 모드 사본(백업을 되돌린 파일 등): `TrackingOutbox(engine).snapshot(...)` 하나로 파일 바이트가 바뀐다(WAL 헤더로 변환).
   - 쓰는 쪽이 쓰기 트랜잭션을 잡고 있으면 `snapshot()`이 `database is locked`로 실패한다(읽기인데 쓰기 잠금을 기다림). 같은 상황에서 `mode=ro` + `BEGIN`(deferred) 읽기는 바로 성공하고 커밋된 상태만 본다.
2. **스키마 함수는 이전(migration)한다.** `ensure_outbox_schema`는 `create_all` + `PRAGMA user_version=2`다. v1 파일(`tracking_outbox_artifacts` 없음)에 부르면 표가 생기고 버전이 2가 된다. 조회가 이것을 부르면 안 된다.
   수명주기의 `resolve_outbox_path`는 기본 경로일 때 `tracking/` 폴더를 `mkdir`한다(101). 조회는 이 함수도 쓰지 않는다.
3. **outbox는 늘 WAL이다(113 D4와 다른 점).** 쓰는 쪽이 닫힌 WAL 파일을 `mode=ro`로 열면 SQLite가 `-shm`(32 KiB)·`-wal`(0 B)을 만들고 닫은 뒤에도 남긴다. 본 파일 바이트는 그대로다.
   본 파일 크기·mtime·바이트 모두 그대로이고(`probe_mtime.py`), 같은 연결의 `PRAGMA journal_mode=DELETE`는 `disk I/O error`(`sqlite3.OperationalError`)로 거절된다.
   113 앱 DB는 delete 모드라 드문 경우였지만, outbox는 `make_outbox_engine`이 WAL을 영구 설정하므로 **앱이 멈춘 상태에서 조회할 때마다** 이 보조 파일이 생긴다(D2).
   반례: `immutable=1`은 보조 파일을 만들지 않지만 `-wal`에만 커밋된 행을 놓친다(쓰는 쪽 열림·체크포인트 전: `mode=ro` 멈춘 행 2개, `immutable=1` 1개).
4. **경로 이스케이프(113 관찰 1 재확인).** `sp ace #q&mode=rw %25 한글.db`를 `file:<경로>?mode=ro`로 그대로 열면 `#`에서 끊겨 `sp ace`라는 빈 파일이 생긴다. 퍼센트 인코딩 URI는 같은 파일을 읽고 쓰기는 `attempt to write a readonly database`다.
   없는 경로는 `unable to open database file`(파일 안 생김), DB가 아닌 파일은 `file is not a database`, 빈 SQLite 파일은 `user_version` 0·표 0개, 다른 버전 파일은 `user_version` 3.
5. **스냅샷 일관성.** 한 `BEGIN`(deferred) 안에서 첫 SELECT가 끝난 뒤 다른 연결이 멈춘 행 하나를 `pending`으로 커밋해도 두 번째 SELECT는 멈춘 행 3개를 그대로 보고, 트랜잭션 뒤에는 2개다(WAL). SQLite 추적 콜백은 문장 **실행 전에** 불리므로 끼워 넣기 시험은 두 번째 문장에서 해야 한다(첫 문장에서 끼우면 스냅샷 시작 전이라 바뀐 값이 보인다).
6. **스풀 크기는 열에서 읽는다.** `tracking_outbox_artifacts.size_bytes`는 `add_terminal`이 `len(body)`로 쓴다(105 3절). 8 MiB 행 40개 합: `sum(size_bytes)` 0.001초, `sum(octet_length(body))` 0.001초, `sum(length(body))` 2.66초(본문을 읽음).
   `octet_length`는 SQLite 3.43부터다. 배포 이미지는 `python:3.12-slim-bookworm`이고 Debian bookworm의 SQLite는 3.40 계열로 알려져 있다(네트워크 없이 이미지 확인 안 함). 그래서 열 값을 쓴다(D7).
   반례: 열을 `1`로 고치면 열은 `1`, 본문은 4857 B다 — 열은 검증되지 않은 저장값이다. 099/105의 `artifact_spool(key)`는 본문 전체(최대 8 MiB)를 읽으므로 쓰지 않는다.
7. **`last_error`를 그대로 찍으면 안 된다.** 099 `_sanitize_error`는 `://`·`@`·제어 문자만 막아 `C:\Users\someone\secret.db`가 그대로 저장된다. 실제로 저장되는 문구는 송신기·REST의 고정 형식뿐이다:
   `MLflow <operation> failed: <kind>[ (HTTP <status>)][ <ERROR_CODE>]`, `unexpected <예외 클래스 이름>`, `run creation unconfirmed`, `BatchLimitError`, `StopReason` 값, `error_redacted`. 이 형식만 통과시키고 나머지는 `unrecognized`로 바꾼다(D6). 테스트 도우미의 `"x"`도 `unrecognized`다.
8. **저장값은 검증되지 않은 문자열이다.** SQLite는 `String(16)` 길이·열거형을 강제하지 않는다. `stop_reason='future_reason'`이 그대로 저장되고 읽힌다. INTEGER 친화성 때문에 `attempts='3'`은 정수 3으로 저장되지만 `'abc'`는 `text`로 남고, `size_bytes='abc'`의 `sum`은 실수 `0.0`이다. 출력에 그대로 옮기는 값은 모두 다시 검사한다(D9).
9. **조회 쿼리 원형.** 계약 4절의 SQL을 합성 outbox(멈춘 행 셋: 영구·시도 소진·스풀 손상)에 돌리면 정렬(`updated_ms`, 키)·대기 사건 수·종료 사건 상태·스풀 유무·크기(4857 B·3434 B)가 나오고, 실행된 SQL 문장 어디에도 `opening_tags`·`body`·`artifact_uri`가 없다.
   v1 파일은 스풀 표가 없어(`PRAGMA table_info` 빈 결과) 같은 쿼리의 스풀 열을 상수로 바꿔 읽는다. `state`에 색인이 없어 표 전체를 훑지만 열 몇 개만 읽는다(색인 추가는 쓰기라 하지 않는다).
10. **의존 방향.** `setlister.tracking.*`는 `setlister.pipeline`을 import하지 않는다(102 10절·110 R9). 113의 `read_only_uri`·`open_read_only`는 `setlister.pipeline.backfill`에 있어 재사용할 수 없다 — 같은 규칙을 114 모듈에 둔다(D1, 공통화는 FO-4).
    `setlister.tracking.outbox`는 `rest`를 거쳐 `httpx`를 적재한다(113 T1 검토 관찰 5와 같은 구조). 직접 import를 막고 실행 시점 무네트워크는 소켓 차단으로 확인한다.

## 범위와 완료 조건

T1~T4로 끝난다. 바꾸는 제품 파일은 새 모듈 하나다.

- `src/setlister/tracking/outbox_inspect.py` — 읽기 전용 열기, 보고서 모델·분류·렌더링, 스냅샷 읽기, CLI(`python -m setlister.tracking.outbox_inspect`).

테스트는 새 파일 `tests/outbox_inspect_fixtures.py`(도우미)·`tests/test_outbox_inspect_open.py`(integration)·`tests/test_outbox_inspect_report.py`(unit)·`tests/test_outbox_inspect_read.py`(integration)·`tests/test_outbox_inspect_cli.py`(integration)다.
합성 outbox만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.

바꾸지 않는 것: `src/setlister/tracking/*` 중 새 파일 밖(`outbox.py`·`spool.py`·`sender.py`·`lifecycle.py`·`rest.py` 포함), `src/setlister/pipeline/*`(113 `backfill.py` 포함), `api/*`·`ingest/*`·`db/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
기존 테스트·도우미(`tests/tracking_spool_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`(진입점 추가 없음)·`uv.lock`·`deploy/`·`docs/`·`specs/README.md`.

## 사용자 스토리

- 운영자로서 멈춘 추적 행이 몇 개이고 **왜** 멈췄는지(이유·시도 횟수·스풀 유무·크기)를 파일을 바꾸지 않고 보고 싶다.
- 운영자로서 나중에 특정 행만 다시 보내거나(FO-1) 폐기 방침(C2)을 정할 때 근거가 될 **안정된 키와 총 스풀 크기**를 얻고 싶다.
- 사용자로서 내 영상·트랙 정보가 담긴 태그·스풀 본문·오류 원문·경로·salt가 조회 출력에도 나오지 않길 원한다.

## 요구사항

- R1 (읽기 전용, D2·D3). `open_outbox_read_only(path)`는 실제 파일만 받아 퍼센트 인코딩 `file:` URI를 `mode=ro`로 열고 `PRAGMA query_only=ON`을 건다. 없는 경로·폴더·DB 아닌 파일은 `OutboxUnavailableError`이고 파일을 만들지 않는다.
  `immutable`·`nolock`·`journal_mode` 변경·`make_outbox_engine`·`ensure_outbox_schema`·`TrackingOutbox`·`resolve_outbox_path`를 쓰지 않는다. 닫힌 WAL 파일의 `-shm`·`-wal` 보조 파일은 문서화된 부작용이다.
- R2 (스키마, D4). `user_version`이 1 또는 2인 파일만 읽는다. 필요한 표·열(계약 4절 `READ_COLUMNS`)이 없거나 다른 버전이면 `unsupported_schema`다. 어떤 경우에도 이전·생성하지 않는다. v1은 스풀이 없는 것으로 보고한다.
- R3 (일관성, D11). 모든 읽기는 연결 하나의 `BEGIN`(deferred) 트랜잭션 하나 안에서 하고 끝에 `ROLLBACK`한다. 쓰는 쪽을 기다리게 하지 않는다(WAL).
- R4 (최소 읽기, D7·D8). SELECT는 계약 4절 열만 읽는다. `opening_tags`·`run_name`·`artifact_uri`·`lease_owner`·사건 `body`·스풀 `body`·`sha256`은 읽지 않는다(`run_id`는 `IS NOT NULL`로만). 목록은 `--limit`(기본 100, 1..1000) 행이고 합계는 전체 행 기준이다.
- R5 (출력, D5·D6·D9). 성공 출력은 계약 3절의 정확한 JSON 하나(정렬 키, 들여쓰기 2, ASCII)다. 출력에 그대로 옮기는 값은 모두 검사한다: 키는 `[0-9a-f]{32}`, 정수는 음 아닌 정수, 열거형은 아는 값 또는 `unrecognized`, `last_error`는 허용 형식 또는 `unrecognized`.
  경로·salt·태그·스풀 본문·예외 문구는 없다. 거절 출력도 이유 코드만 있는 JSON 하나다. stderr는 비어 있다.
- R6 (CLI, D3·D10). `--outbox PATH`(필수, 파일 경로만)와 `--limit N`만 받는다. 환경 변수·추적 설정·시계를 읽지 않는다. 바꾸는 옵션(`--requeue`·`--delete`·`--finalize` 등)은 없고 모르는 옵션은 사용법 오류(64)다.
- R7 (무변경·무네트워크). 새 모듈은 계약 1절 import만 쓴다. 실행 뒤 outbox 본 파일의 바이트·mtime이 그대로이고, 새로 생기는 것은 닫힌 WAL 파일의 `-shm`·`-wal`(0 B)뿐이다. 소켓을 막아도 성공한다.

## 수용 기준

- AC-1 (R1, R7). 특수 문자 경로(공백·`#`·`&`·`%`·한글·`PATHTOKEN`)의 닫힌 v2 outbox를 열어 읽고, 쓰기·`journal_mode=DELETE`가 거절되며, 본 파일 바이트·mtime이 그대로이고 새 항목은 `-shm`·`-wal`(0 B)뿐이다.
  없는 경로·폴더·DB 아닌 파일은 `OutboxUnavailableError`이고 파일이 생기지 않는다. 이스케이프하지 않은 URI 반례가 다른 파일을 만들고, 제품 엔진 반례(없는 경로 생성·delete 사본 변환·v1 이전·쓰기 잠금 대기)가 관찰 1·2대로 재현된다(이유 고정).
- AC-2 (R5). `classify_last_error`가 허용 형식만 통과시키고(송신기·REST 형식, `StopReason` 값) 경로·`SECRET`·`"x"`·201자 이상은 `unrecognized`다. 허용 목록이 `Operation`·`FailureKind`·`StopReason`·`UNCONFIRMED_ERROR`와 일치한다.
  `render_inspection`이 계약 3절 모양과 같고 `canonical_json` 바이트로 결정적이며, 모델이 잘못된 키·음수·비정수·모르는 문자열을 거절한다. 거절 JSON은 키 셋 `{report_schema, status, reason}`이다.
- AC-3 (R2, R3, R4, R5). 합성 v2 outbox에서 멈춘 행만 계약 6.4절 순서·값으로 나오고(이유·식별 상태·시도·대기 사건·종료 사건 상태·스풀 유무·크기·버전), 상태·이유 합계·스풀 합계가 전체 기준이며 `--limit`이 자르고 `truncated`를 켠다.
  v1은 스풀 없음·파일 그대로(이전 없음), 버전 0·3·표/열 없음은 `unsupported_schema`, 잘못된 키·정수·합계는 `invalid_stored_data`, 모르는 열거값·버전 문자열은 `unrecognized`·`invalid`다.
  두 번째 SELECT 전에 끼운 커밋이 결과에 보이지 않고, 쓰기 트랜잭션이 열려 있어도 읽기가 성공한다. 실행된 SQL에 금지 열이 없다.
- AC-4 (R5, R6, R7). CLI가 계약 5절 종료 코드표대로 끝나고, 성공·거절 모두 stdout에 JSON 하나·stderr 빔이다. 소켓을 막아도 성공하고, 실행 뒤 본 파일 지문이 같으며 작업 폴더가 빈 채다.
  `SETLISTER_TRACKING_OUTBOX_PATH`가 다른 outbox를 가리켜도 `--outbox`만 읽는다. 바꾸는 옵션·`--help`·URL 형식·범위 밖 `--limit`는 64이고 파일을 열지 않는다. 새 모듈 import가 계약 1절 집합과 같다(`ast`).

## 결정 (2026-12-23 총괄 승인 — `57405e5` 권고 그대로, 오프라인 조회 한정)

| ID | 질문 | 권고(이 설계의 기본값) | 대안 | 영향 태스크 |
|---|---|---|---|---|
| D1 | 모듈 위치·구현 | **`setlister.tracking.outbox_inspect` 하나**, `sqlite3`만(SQLAlchemy 엔진 없음). 113의 열기 규칙을 같은 문구로 옮긴다(관찰 10) | (a) `setlister.pipeline`에 두고 113 `open_read_only` 재사용 — 조회는 파이프라인과 무관하고 `db.database` 엔진 생성이 따라옴 · (b) 공통 모듈로 추출 — 113 제품 수정(FO-4) | T1~T4 |
| D2 | 닫힌 WAL outbox의 `-shm`·`-wal` 보조 파일 | **문서화된 부작용으로 받아들인다**(113 D4와 같음, 본 파일은 그대로). `immutable`·`nolock` 금지 | (a) `immutable=1`: `-wal` 커밋 행을 놓침(관찰 3 반례) · (b) `-wal`이 없으면 거절: 앱이 멈춘 평상시에 조회할 수 없음 · (c) 임시 복사본에서 읽기: 복사 자체가 같은 잠금·일관성 문제 | T1·T4 |
| D3 | outbox 경로 출처 | **`--outbox PATH` 필수, 파일 경로만**(`sqlite:`·`file:`·`://` 거절). 환경 변수·`resolve_outbox_path`(기본 경로 `mkdir`)를 쓰지 않는다 | `SETLISTER_TRACKING_OUTBOX_PATH`·기본 경로로 채움 — `mkdir` 부작용과 잘못된 파일을 열 위험 | T4 |
| D4 | 지원 스키마 | **`user_version` 1·2만**, 필요한 열이 있는지 확인, 이전 없음. v1은 스풀 없음 | v2만 — 105 전 파일을 앱이 다시 열기 전까지 볼 수 없음 | T3 |
| D5 | 출력 필드 | **계약 3절 허용 목록만**: 전체 `analysis_key`(32자 HMAC 별칭, MLflow 태그에 이미 있음, salt 없이 되돌릴 수 없음), `run_kind`·`stop_reason`·`identity`, `run_id` 유무, 시도 셋, `created_ms`·`updated_ms`, 대기 사건 수, 종료 사건 상태, 스풀 유무·크기·버전 | (a) 키 앞 8자만 — FO-1 요청 단위 `requeue`가 키를 다시 찾아야 함 · (b) `run_id`·`run_name` 포함 — 필요 없음 | T2·T3 |
| D6 | `last_error` | **허용 형식이면 그대로, 아니면 `unrecognized`**(관찰 7) | (a) 빼기 — HTTP 상태·오류 코드 같은 운영 단서가 사라짐 · (b) 그대로 — 경로가 새어 나감(반례) | T2 |
| D7 | 스풀 크기 | **저장 열 `size_bytes`**(본문을 읽지 않음). 변조는 못 잡는다(FO-6) | (a) `octet_length(body)` — 배포 SQLite 3.40에 없음 · (b) `length(body)`·`artifact_spool(key)` — 행마다 최대 8 MiB를 읽음 | T3 |
| D8 | 한도·정렬 | **`--limit` 기본 100, 1..1000**, `updated_ms`·`analysis_key` 오름차순(오래 멈춘 것 먼저). 상태·이유·스풀 합계는 전체 행 | 한도 없음 — 출력 크기 무한 | T3·T4 |
| D9 | 잘못된 저장값 | **키·정수·합계가 잘못되면 보고서 전체를 `invalid_stored_data`(4)로 거절**, 모르는 열거 문자열은 `unrecognized`, 스풀 버전 형식 위반은 `invalid` | 행마다 건너뛰기 — 합계와 목록이 어긋나고 출력 규칙이 복잡해짐 | T2·T3 |
| D10 | 종료 코드 | **0 성공(멈춘 행 0개 포함), 4 `invalid_stored_data`, 5 `unsupported_schema`, 6 `outbox_unavailable`(열기 실패·잠김·읽기 중 SQLite 오류), 64 `usage`**. 시계·환경 없음(출력이 같은 파일에 대해 결정적) | 멈춘 행이 있으면 0 아닌 코드 — 감시 스크립트용은 FO-3에서 | T4 |
| D11 | 읽기 트랜잭션 | **연결 하나에 `BEGIN`(deferred) 하나, 대기 2초, 끝에 `ROLLBACK`** | 트랜잭션 없음 — 합계와 목록이 서로 다른 순간을 볼 수 있음 | T3 |

## 계약 충돌 (선행 문서는 고치지 않음 — 총괄이 정리. 아래 114 처리는 오프라인 조회에 한해 총괄 승인됨)

| ID | 충돌 | 근거 | 114의 처리(제안) |
|---|---|---|---|
| K1 | 105 F3·106 F3 "멈춘 행 **조회·정리** CLI(C2 결정 뒤)" ↔ 이 배정 "조회는 C2와 무관" | 106 spec 후속 F3 | 조회(114)와 정리(FO-2)를 나눈다. 114는 C2 전에도 쓸 수 있고, 정리는 C2 뒤 별도 관문 |
| K2 | 099 8절 Z6-Ops가 `TrackingOutbox.snapshot`·`events`를 쓴다고 적음 ↔ 그 경로가 파일을 만들고 바꾸고 잠금을 기다림 | 관찰 1 | 쓰지 않는다. 같은 표를 `mode=ro` 연결로 읽는다(D1) |
| K3 | 105 contract 8절·spec Z6 "`artifact_spool(key)`로 스풀 크기" ↔ 본문 전체(최대 8 MiB)를 읽음 | 관찰 6 | 저장 열 `size_bytes`만(D7) |
| K4 | 101 G-Z6 outbox 경로 규칙(`SETLISTER_TRACKING_OUTBOX_PATH`·기본 경로 `mkdir`) ↔ 조회의 무변경 | 관찰 2 | 명시 경로만(D3). `deploy/README.md` 안내는 G-Z6(총괄) |
| K5 | 099 `_sanitize_error`("오류 문구는 정리됨") ↔ 출력 개인정보 | 관찰 7 | 허용 형식만(D6). 099 저장 규칙은 바꾸지 않는다 |
| K6 | 113 D4("WAL 보조 파일은 드문 부작용") ↔ outbox는 늘 WAL | 관찰 3 | D2에서 outbox에 대해 다시 승인받는다 |
| K7 | 089 contract 7절 CLI 형식(`sqlite:///…` URL) ↔ 경로 이스케이프 | 관찰 4, 113 C2 | 113과 같이 파일 경로만(D3) |

## 범위 밖 (후속)

| ID | 내용 | 114와의 접점 | 막는 것 |
|---|---|---|---|
| FO-1 요청 단위 `requeue` | `outbox_requeue --outbox PATH --key KEY --confirm`(별도 명령·별도 스펙). 114 출력의 키 하나만, `state=stopped`일 때만 099 `TrackingOutbox.requeue`. 쓰기 엔진은 없는 파일을 만들지 않게 존재·`user_version==2`를 먼저 확인하고 `ensure_outbox_schema`를 부르지 않는다. 실행 전 `.backup` 사본. `artifacts_absent`·`artifacts_corrupt`는 원인을 고치지 않으면 다시 멈추므로(106 AC-7) 기본 거절, `artifacts_unsupported_version`은 디코더 배포 뒤만 | `analysis_key`, `stop_reason`, `spool` | 총괄 배정. 운영 중 실행은 G-Z6 |
| FO-2 폐기·"artifact 없이 끝내기" | 멈춘 행·사건·스풀 삭제 또는 artifact 없는 종료, MLflow Run `FAILED`/`KILLED` 처리. 키 단위·명시 확인·백업·감사 기록, 자동 정리 없음 | `stopped_spool_bytes`, 이유별 합계 | **106 C2 사용자 결정**, 별도 관문(G-Z5 조건) |
| FO-3 보존 기한·경보 | 105 F3 보존 기한, 멈춘 행·스풀 합계 경보(종료 코드 또는 지표) | 합계 필드 | 사용자·총괄 |
| FO-4 읽기 전용 열기 공통화 | 113 `backfill.open_read_only`와 114 `open_outbox_read_only`를 `tracking` 밖 공통 모듈로 | 계약 2절 | 세 번째 사용처가 생길 때, 총괄 |
| FO-5 운영 안내·Dev 실행 | `deploy/README.md`에 명령·경로·보조 파일 안내, Dev 컨테이너에서 실행 | CLI | G-Z6, 총괄 |
| FO-6 스풀 무결성 확인 | `--verify-spool`: 상한(총 바이트) 안에서 본문을 읽어 105 `decode_artifact_facts` 상태(`ready`·`corrupt`·`unsupported_version`)를 보임 | `spool` | 총괄 |
| FO-7 선행 문서 정리 | 099 8절·105 8절·106 F3·101 G-Z6 표에 114 링크와 K1~K7 반영, `specs/README.md` 현황 | — | 총괄(공유 문서) |

## 결정 기록

- 2026-12-23 설계(Claude, 이 스펙): 조회는 `sqlite3` 읽기 전용 연결 하나, 트랜잭션 하나, 모듈 하나. 새 pydantic 모델은 `SpoolSummary`·`StoppedRow`·`OutboxInspection` 셋, 새 Protocol·추상 클래스 없음.
- 2026-12-23 설계: 출력은 104 `canonical_json`을 그대로 쓴다. 시계를 읽지 않아 같은 파일은 같은 바이트를 낸다. 거절 이유는 열거형 하나(`InspectRefusal`)와 종료 코드표 하나, 예외 문구·입력값은 출력하지 않는다.
- 2026-12-23 설계: 이 스펙은 106 C2를 결정하지 않는다. 조회는 C2의 어느 선택(보존·폐기·끝내기)에서도 같은 모양으로 쓰인다.
- 2026-12-23 총괄 승인(`57405e5` 기준): D1~D11을 권고 그대로, K1~K7은 위 표의 114 처리대로 승인. **오프라인 조회에만 해당한다.** 지켜야 할 것:
  - D1·D3: `sqlite3`만 쓰는 모듈 하나. 명시한 파일 경로(`--outbox`)만 받아 내부에서 퍼센트 이스케이프한 `mode=ro` URI로 연다. 환경 변수·`resolve_outbox_path` 없음.
  - D2·D11: 읽기는 `sqlite3` 읽기 전용 연결 하나의 `BEGIN`(deferred) 스냅샷 하나, 끝에 `ROLLBACK`. `immutable`·`nolock` 없음. 닫힌 WAL 파일의 `-shm`·`-wal` 보조 파일은 문서화된 부작용이다.
  - D4: 이전·스키마 생성 없음(`ensure_outbox_schema`·제품 엔진 없음). `user_version` 1·2만 읽는다.
  - D5·D7: 스풀 본문을 읽지 않고 저장 열 `size_bytes`만 보고한다.
  - D6: `last_error`는 엄격한 허용 형식만 통과하고 나머지(Windows 경로 회귀 `C:\Users\…` 포함)는 `unrecognized`다.
  - D8·D9: 목록은 `--limit`(1..1000)로 묶고, 합계는 전체 행 기준으로 목록과 같은 스냅샷에서 일관되게 낸다. 잘못된 저장값은 보고서 전체를 거절한다.
  - D10: 종료 코드표 그대로, 시계·환경 없음.
  - 이 승인은 **106 C2 승인이 아니다**(C2는 사용자 결정 대기). 활성화·삭제·`requeue`·전송자·실제 데이터·`.env`·네트워크·Dev 실행은 승인되지 않았다(FO-1~FO-7).
- 2026-12-23 설계 정정(총괄 승인, T2 STOPPED 편집 전 — T1 `fb4a487`·검토 기록 `ffc496f`는 그대로): T1 테스트가 모듈 import 집합을 T1 시점 4개와 `==`로 고정해, T2가 늘리는 import(`pydantic` 등)를 T2 수정 파일 밖 테스트가 막았다.
  정확한 비교와 쓰지 않는 이름 검사는 유지하고, 단계별 정확한 집합(T1 4·T2 20·T3 22·T4 27)을 contract 1절 표로 정했다. 집합은 도우미 상수 `INSPECT_MODULE_IMPORTS` 한 곳에 두고 각 태스크가 그 상수만 바꾼다.
  T2만 `test_outbox_inspect_open.py`의 집합 줄과 import 목록 두 곳을 상수로 바꾼다(T2 수정 파일에 추가). T3·T4는 앞 태스크 테스트 파일을 고치지 않아 `agent_scope.py` 범위가 각 태스크 목록 그대로 맞는다. 제품 동작·AC·D1~D11은 바뀌지 않는다.

## 검증 기록 (2026-12-23, Claude spec-verify)

- 커밋 범위: `5a1b9c9..d425f38`(첫 구현 `fb4a487`의 부모 ~ T4 검토 기록). 구현 커밋 `fb4a487`(T1)·`38ec26f`(T2)·`cbb9fc8`(T3)·`b730248`(T4). 검증 시 작업 트리 깨끗함, 제품·테스트 변경 없음.
- **첫 단계 문서 정정(총괄 승인)**: contract 5절 1단계에 "`--outbox`가 두 번 이상이면(같은·다른 경로) `USAGE`, 열기 전"을, 6.5 표에 그 항목을 적었다. `b730248`의 `action="append"`·`len(args.outbox) != 1` 동작을 문서화한 것이며 제품은 바꾸지 않았다. 커밋된 테스트는 없고(6.5 표에 명시) 아래 탐침 A로 확인했다.
- 백엔드 게이트(`.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync`, 설치·sync 없음): `ruff check .` All checks passed · `ruff format --check .` 838 files already formatted · `mypy` Success: no issues found in 117 source files ·
  `pytest -q` **2531 passed, 13 deselected**, 8 warnings(143.77s), Required test coverage of 100% reached — TOTAL 8101문 0 누락·1812분기 0 부분, `src/setlister/tracking/outbox_inspect.py` 214문·64분기 100%. 보존 회귀 목록(`test_architecture`·`test_tracking_outbox`·`test_tracking_spool_outbox`·`test_tracking_upload_outbox`·`test_tracking_lifecycle`·`test_backfill_read_only`) `--no-cov` 179 passed.
  E2E·프론트엔드는 이 스펙이 건드리지 않아(백엔드 CLI 모듈 하나, UI 없음) 총괄 지시대로 실행하지 않았다.
- 114 테스트 넷 `pytest --no-cov -v`: **114 passed**. tasks.md에 적힌 테스트 이름 35개 + T3 추가 테스트 1개가 모두 실행 목록에 있고 PASSED(실패·건너뜀 0).

| AC | 테스트(실행된 경우 수) | 결과 |
|---|---|---|
| AC-1 | `test_outbox_inspect_open.py`: `test_read_only_uri_escapes_the_path`·`test_closed_wal_outbox_reads_without_changing_the_main_file`·`test_unavailable_outboxes_are_not_created`·`test_unescaped_uri_counterexample_creates_a_file`·`test_product_engine_counterexamples_write`·`test_open_module_imports_and_dependency_direction` (6) | 통과 |
| AC-2 | `test_outbox_inspect_report.py`: `test_known_error_formats_pass_through`(14)·`test_other_errors_are_unrecognized`(11)·`test_error_allowlist_matches_the_writers`·`test_unknown_enum_values_are_unrecognized`(5)·`test_models_refuse_unprintable_values`(21)·`test_report_has_exactly_the_contract_keys`·`test_report_carries_no_private_text`·`test_empty_report`·`test_refusal_report_is_the_reason_only`(4)·`test_report_module_imports` (60) | 통과 |
| AC-3 | `test_outbox_inspect_read.py`: `test_reads_stopped_rows_with_reason_and_spool`·`test_limit_truncates_but_totals_cover_all_rows`·`test_invalid_limit_reads_nothing`(4)·`test_v1_outbox_has_no_spool_and_is_not_migrated`·`test_unsupported_schemas_are_refused`(4)·`test_invalid_stored_values_are_refused`(5)·`test_stored_spool_columns_are_reported_as_stored`·`test_one_transaction_reads_one_snapshot`·`test_open_writer_does_not_block_the_read`·`test_read_selects_only_contract_columns`·`test_read_module_imports` + T3 추가 `test_schema_refusal_survives_an_already_rolled_back_transaction`(규칙 2 `finally` 분기, tasks.md T3 문서 정정) (22) | 통과 |
| AC-4 | `test_outbox_inspect_cli.py`: `test_cli_prints_the_report_and_changes_nothing`·`test_cli_output_is_deterministic`·`test_cli_limit_truncates`·`test_refusals_map_to_exit_codes`(6)·`test_sqlite_errors_while_reading_are_unavailable`·`test_usage_errors_exit_64_without_opening`(14)·`test_defaults_use_process_argv_and_stdout`·`test_cli_module_imports_and_dependency_direction` (26) | 통과 |

- 계약 대조(contract 1~5절 ↔ `outbox_inspect.py` 전체 읽음): 1절 import 27개 == 도우미 상수 == 실제(테스트), 쓰지 않는 이름·`immutable`/`nolock`·`os`/`environ`/`print`/`stderr`/`logging`/시계 원문 0건, `src/`·`pyproject.toml` 역방향 참조 0건. 2절 URI·열기 순서·오류 문구 하나, 3절 상수·모델 셋·검사·렌더링, 4절 규칙 1~11·SQL 열·필터·정렬·v1 상수 열, 5절 `EXIT_CODES`·파서(`add_help=False`·`allow_abbrev=False`·`error` → `USAGE`)·1~4단계 — 위 정정 뒤 모두 일치.
  D1~D11은 T1~T4 검토 기록과 이 대조로 코드에 반영됨을 확인했다(D1 모듈 하나·`sqlite3`만, D2 보조 파일만, D3 `--outbox`만·환경 없음, D4 버전 1·2·이전 없음, D5 허용 필드, D6 `last_error` 허용 형식, D7 `size_bytes` 열, D8 limit 100·1..1000·정렬·전체 합계, D9 보고서 전체 거절, D10 종료 코드표, D11 `BEGIN`/`ROLLBACK` 하나).
  CONTRIBUTING 3.1: `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `pragma` 0건, 새 Protocol·추상 클래스 없음, 문자열 상태는 `StrEnum`·`Literal`. `git diff --quiet c0c5cc4..HEAD`(114 스펙 폴더·새 모듈·도우미·114 테스트 넷 제외) rc=0 — "수정 파일이 아닌 것" 변경 없음, 활성화(진입점·등록) 없음.
- 탐침(커밋된 테스트와 별개, 저장소 밖 scratchpad `v114/probe_cli.py`·`audit_run.py`·로그 `probe_cli.log`·`probe_cli_result.json`; 합성 `closed_outbox` 두 개(`SPECIAL_NAME`·`plain.db`)를 임시 폴더에만, 빈 작업 폴더, `SETLISTER_TRACKING_OUTBOX_PATH`=다른 빈 파일·salt=`SECRET`, 실제 데이터·네트워크·포트 없음). 각 경우를 `python -m setlister.tracking.outbox_inspect` 별도 프로세스와 감사 훅 래퍼(소켓 생성 차단, `sqlite3.connect`·`socket.*`·`subprocess.*`·임시 폴더 `open` 기록) 두 방식으로 돌렸다.
  - **A. `--outbox` 반복**: 같은 경로 두 번, 다른 두 outbox, `--outbox=A --outbox=B`, 없는 두 경로, 사이에 `--limit 1`이 낀 경우 — 10회 모두 종료 64, stdout JSON 하나 `{"reason":"usage","report_schema":"1","status":"refused"}`, stderr 0 B, `sqlite3.connect` 0건, 두 outbox 폴더 지문(보조 파일 포함) 그대로, 없는 경로 파일 안 생김, 작업 폴더 빈 채.
  - B. 스모크: 특수 경로 성공 0(두 프로세스 출력 바이트 같음, 프로세스 내 `render_inspection`과 `\r\n` 변환만 다름 — 5절 메모), `sqlite3.connect`는 퍼센트 이스케이프 `…?mode=ro` URI 하나, 처음 연 뒤 새 항목은 D2 `-shm`(32768)·`-wal`(0)뿐, 본 파일 그대로, 출력에 `SECRET`·`PATH_TOKEN`·`\` 없음. `--limit 1` 0, 없는 경로 6, `file:x.db` 64(연결 0건).
  - 관찰(결함 아님): 감사 훅이 모든 실행에서 `socket.gethostname` 1건을 본다. import 시 `setlister.tracking.outbox` → SQLAlchemy `util/compat.py`의 `platform.machine()` → `platform.uname()`이 부르는 로컬 호출이고 소켓을 만들지 않는다(래퍼가 소켓 생성을 막아도 성공). spec 관찰 10의 전이 import 구조와 같다. T4 검토 탐침의 "`socket.*` 0건"은 import 뒤에 건 훅 기준이었다.
- 화면 확인: 해당 없음(UI 없음).
- 남은 것(114 밖): `--outbox` 반복 회귀 테스트 추가는 후속 선택. T3 관찰 1(SUM 오버플로 → 6)·버전 정규식 중복은 정리 후보(계약 변경 먼저). FO-1~FO-7, `specs/README.md` 현황 반영(FO-7)은 총괄.

## 미결 사항

- 114 안의 미결 없음(D1~D11·K1~K7 2026-12-23 승인). 106 C2(멈춘 행 폐기 방침)는 사용자 결정으로 남지만 114의 시작 조건이 아니다. FO-5·FO-7 공유 문서 정리는 총괄 몫.
- T1 착수 확인(2026-12-23, `57405e5` — `c0c5cc4` 뒤 제품 변경 없음): 계약이 쓰는 099 `OUTBOX_METADATA`·`OUTBOX_SCHEMA_VERSION`·`RowState`·`StopReason`·`RunIdentity`·`RunKind`·`EventKind`·`EventState`, 094 `rest.Operation`·`FailureKind`·`MlflowRun`, 099 `sender.UNCONFIRMED_ERROR`(테스트만),
  104 `canonical_json`(bytes), 105 `spool.encode_artifact_facts`, 도우미 `tracking_spool_fixtures.outbox_at`·`make_v1_outbox`·`seed_v1_rows`·`opening_and_terminal`, `tracking_artifact_fixtures.live_full_artifacts`·`backfill_artifacts`·`LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`, `backfill_fixtures.SECRET`·`PATH_TOKEN`·`SPECIAL_NAME`·`fingerprint`·`block_network`가 모두 있다.
  scratchpad probe(`p114t1/seed.py`, 합성 임시 파일만)로 6.1 시드를 `SPECIAL_NAME` 경로에 그대로 만들어 2절 규칙으로 열었다: 상태·이유·식별·시도·`updated_ms` 순서와 스풀 4857·3434 B·`"1"`이 6.1과 같고, `INSERT`·`PRAGMA journal_mode=DELETE`가 `OperationalError`, 닫은 뒤 본 파일 지문이 같고 새 항목은 `-shm`(32768 B)·`-wal`(0 B)뿐이다.
  계약 보충 두 가지(6.1): `claim_next`의 리스 소유자는 32자 소문자 hex여야 하므로 `CLAIM_OWNER = "9" * 32`를 쓴다, `BACKFILL_KEY`의 시도는 0이다. `fingerprint(path)`는 파일 경로를 받아 그 폴더 전체를 본다. 선행 변경 없이 T1을 시작할 수 있다.
- T2 재착수 확인(2026-12-23, `ffc496f` 위 정정): scratchpad probe(합성, DB·파일 없음)로 `StopReason` 7개·`rest.Operation` 8개·`FailureKind` 3개가 `LAST_ERROR_PATTERN` 원문과 같고 `UNCONFIRMED_ERROR == "run creation unconfirmed"`, `OUTBOX_SCHEMA_VERSION == 2`임을 확인했다.
  `strict` 모델은 `"3"`·`3.0`·`True`·`-1`·끝 줄바꿈 키·열거 값 문자열을 거절하고 열거 멤버·`"unrecognized"`를 받으며, `canonical_json`은 정렬·들여쓰기 2·끝 `\n` bytes를 낸다. 단계별 import 표의 각 이름은 그 단계 계약 코드에서 쓰인다(F401 없음). `agent_scope.allowed_paths`는 `- 수정 파일:` 줄의 경로만 모으므로 T2 목록에 더한 `tests/test_outbox_inspect_open.py`가 허용되고, T3·T4는 앞 태스크 테스트 파일이 목록에 없어 막힌다. T2를 시작할 수 있다.
