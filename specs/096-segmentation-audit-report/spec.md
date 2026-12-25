---
status: Done
milestone: Post-MVP
domains: [SEG]
prd: [FR-14]
depends_on: [092]
---

# 096 — 저장된 분석의 구간 집계 리포트 (읽기 전용)

092는 구간 목록과 영상 길이에서 원본·합집합·배타·미분류 시간을 계산하는 순수 함수(`src/setlister/segmentation/coverage.py`)를
만들었다. 이 스펙은 092 후속 X3의 로컬 부분이다. **명시적으로 넘겨받은 SQLite 사본**에서 저장된 분석을 읽기 전용으로 읽고, 092 함수로
소스마다 집계해 결정적 JSON 리포트를 낸다. 이 리포트로 092의 가설 H1~H3 가운데 **저장 행으로 판정할 수 있는 사실**과
**앞으로의 기록(telemetry)이 있어야 알 수 있는 사실**을 나눠 적는다.

이 스펙은 Dev 접속, 원격 작업, 운영 데이터 조회를 하지 않는다. 실제 Dev 사본으로 리포트를 돌리는 일은 총괄이 따로 승인하는
운영 작업이며 이 스펙의 완료 조건이 아니다. 모델·임계값·병합 간격·`_union`·DB 스키마·API·파이프라인·프런트엔드는 바꾸지 않는다.

## 조사 결과 (기준 `aed5371`)

| 위치 | 관측 | 리포트에 미치는 영향 |
| --- | --- | --- |
| `src/setlister/db/database.py:22` `make_engine` | URL이 없으면 `SETLISTER_DATABASE_URL`, 그것도 없으면 `sqlite:///data/setlister.db`를 쓴다. 읽기 전용 열기 수단이 없다 | 리포트는 `make_engine`·환경 변수·기본 경로를 쓰지 않는다. 경로를 인자로만 받고 표준 `sqlite3`를 `mode=ro`로 연다 |
| 저장소 전체 | `mode=ro`·`query_only`·`set_authorizer`를 쓰는 기존 도우미가 없다(`src`·`scripts` 검색) | 읽기 전용 열기를 이 스펙의 새 모듈에 둔다 |
| `src/setlister/db/models.py:224-238` `SegmentRecord` | `chunk_index`는 청크 분류기가 만든 행이면 그 청크 번호, 끝 상태의 병합 뒤 행이면 NULL | 행의 `chunk_index`로 측정 시점(병합 전/후)을 판정할 수 있다 |
| `src/setlister/segmentation/store.py:58-80` `merge_stored_segments` | 병합 전 행을 지우고 병합 결과만 NULL 청크로 남긴다 | 끝난 분석은 **병합 뒤 행만** 남는다. 병합 전 집계는 저장 행으로 복원할 수 없다 |
| `src/setlister/ingest/pipeline.py:151-183` `finalize_source` | 병합·후보·상태·음량을 한 트랜잭션으로 커밋하고, 커밋 뒤 오디오 디렉터리를 지운다. 청크 행은 남는다 | 청크의 시작·끝·상태는 끝난 분석에도 남는다. 오디오 파일은 없거나 있어도 리포트가 열 이유가 없다 |
| `src/setlister/ingest/pipeline.py:106-107` | 업로드는 D를 마지막 청크 끝으로 채운다. 과거 작업은 D가 NULL일 수 있다 | D 출처는 저장 행으로 단정할 수 없다. "마지막 청크 끝과 같은가"만 사실로 낸다 |
| `src/setlister/segmentation/frames.py:12` | 한 청크 안의 구간은 빈틈·겹침이 없다 | 병합 전 행에서 서로 다른 라벨의 겹침은 **청크 겹침 창 안에서만** 생긴다. 창 밖의 다른 라벨 겹침은 병합의 빈틈 메움에서만 나온다 |
| `src/setlister/ingest/ffmpeg.py:67` | 청크는 뒤 청크와 15초 겹친다 | 청크 행의 `[start_time, end_time)` 쌍에서 겹침 창을 직접 구한다(상수 600·15를 가정하지 않음) |
| `src/setlister/db/models.py:202-208` `SourceLoudnessRecord` | 음량은 JSON 배열 한 행 | 길이만 필요하다. SQLite `json_array_length`로 길이만 읽는다 |
| `src/setlister/db/models.py:114-134` `SourceRecord` | `title`·`source_url`·`thumbnail_url`·`channel_name`·`user_id`가 같은 표에 있다 | 리포트는 이 열을 읽지 못하게 막는다(허용 열 목록) |
| `tests/test_architecture.py:171` | api·ingest·db는 `setlister.pipeline`을 import하지 못한다 | 새 모듈을 `setlister.pipeline` 아래에 두면 서버·수집 경로와 분리된다 |
| SQLite 3.49.1(096-T1 시제품) | 옆 파일 없이 WAL 형식으로 저장된 사본을 `mode=ro`로 열고 SELECT하자 `-shm`·`-wal`이 생겼다(SHA-256은 불변). WAL 원본을 백업 API로 복사하면 사본 헤더도 2·2이고, 사본에서 `PRAGMA journal_mode=DELETE` 뒤 1·1이 되며 그 사본은 열린 동안에도 옆 파일이 생기지 않았다 | 연결 전에 헤더 18·19바이트로 WAL 형식을 거부하고, 운영자 사본 절차를 계약에 둔다 |
| SQLite 3.49.1(로컬 확인, 롤백 저널 형식) | `mode=ro` + `PRAGMA query_only=ON` + 허용 목록 authorizer에서 INSERT·CREATE TEMP·ATTACH·`VACUUM INTO`·`PRAGMA query_only=OFF`·`load_extension`이 모두 거부되고 파일이 생기지 않았다. 금지 열을 읽는 `SELECT *`도 거부됐다 | 이 세 겹을 계약으로 고정한다 |

## 요구사항

- R1. **읽기 전용 열기.** 리포트 경로의 DB 연결은 `file:<절대경로>?mode=ro` URI, `PRAGMA query_only=ON`, 허용 목록 authorizer 세 겹으로 연다.
  스키마·데이터 쓰기, 다른 파일 붙이기(ATTACH), 파일로 내보내기(`VACUUM INTO`), 확장 로드가 불가능하다. 입력 파일의 바이트가 바뀌지 않는다.
- R2. **입력은 롤백 저널 형식의 명시적 로컬 사본뿐.** 경로 인자가 필수이고 환경 변수·기본 경로로 대체하지 않는다. 없는 파일, 디렉터리,
  `-wal`·`-shm`·`-journal` 동반 파일, `SETLISTER_DATABASE_URL`이나 기본 `data/setlister.db`와 같은 파일은 열지 않고 거부한다. 활성 DB 검사를 통과한
  파일만 고정 100바이트 헤더를 `rb`로 읽어, 서명이 SQLite가 아니거나 짧은 파일, **WAL 형식(헤더 18·19바이트 중 2) 파일 — 옆 파일이 없어도**, 그 밖의
  형식 버전을 SQLite 연결 전에 거부한다. 운영자는 원본을 바꾸지 않고 SQLite 백업을 만든 뒤 그 사본에서만 `journal_mode=DELETE`로 바꿔 넘긴다(contract.md 1절).
- R3. **원본 매체·개인 정보 차단.** `chunks.audio_path`, `sources.title`·`source_url`·`thumbnail_url`·`channel_name`·`user_id`와 허용 목록 밖의
  모든 표·열은 읽을 수 없다. 모듈은 파일 시스템의 매체를 열지 않고 `setlister.ingest`·`setlister.api`·네트워크·서브프로세스 모듈을 import하지 않는다.
- R4. **092 재사용.** 집계는 `coverage.py`의 `segment_coverage`·`compare_shares`·`span_statistics`·`score_histogram`·`loudness_alignment`만으로
  계산한다. 같은 정의를 새로 구현하지 않는다.
- R5. **과거 값의 구분.** 소스마다 원본 합(raw), 분류별 합집합(union), 배타(exclusive), 결측을 따로 낸다. 측정 시점(`post_merge`·`pre_merge`·`mixed`·`empty`),
  모델 이름별 행 수, 거부된 행 수를 함께 낸다. 결측은 0으로 채우지 않고 `null`과 사유 코드로 적는다.
- R6. **H1~H3 증거.** 저장 행으로 판정되는 값(원본 합, 범위 밖, 청크 겹침 창 안·밖의 다른 라벨 겹침, 실패 청크 시간, 음량 길이와 `ceil(D)`, D의 소수부)을
  내고, 저장 행으로 판정할 수 없는 항목을 리포트 안 고정 표(`determinability`)에 적는다.
- R7. **결정적 출력.** 같은 입력 파일과 같은 인자에서 리포트 바이트가 같다. 생성 시각·절대 경로·호스트 정보를 넣지 않는다. 출처로 입력 파일 이름,
  SHA-256, 크기, 스키마 지문, 리포트 스키마 버전을 넣는다.

## 수용 기준

| AC | Given / When / Then | 티어 |
| --- | --- | --- |
| AC-1 | 임시 SQLite 파일 / 읽기 전용 연결로 쓰기·ATTACH·`VACUUM INTO`·`query_only` 해제·`load_extension`·임시 표 생성 시도 / 모두 `sqlite3.DatabaseError`류로 거부되고, 새 파일이 생기지 않으며 입력 파일 SHA-256이 그대로다 | integration |
| AC-2 | 없는 경로, 디렉터리, `-wal`·`-shm`·`-journal`이 옆에 있는 파일, `SETLISTER_DATABASE_URL`·기본 `data/setlister.db`가 가리키는 파일, 짧거나 서명이 틀린 헤더, 옆 파일 없는 WAL 형식 파일, 그 밖의 형식 버전 / 열기 / `AuditInputError`(메시지는 파일 이름과 고정 사유뿐)로 거부하고 디렉터리 목록과 입력 SHA-256이 그대로다. WAL 원본을 백업해 사본에서만 DELETE 모드로 바꾼 롤백 형식 사본은 열리고, 연결이 열린 동안과 닫은 뒤 디렉터리 목록·SHA-256이 그대로다 | integration |
| AC-3 | 금지 열(`chunks.audio_path`, `sources.title` 등)과 허용 목록 밖 표(`users`) / 읽기 / 거부된다. 모듈 import에 `setlister.ingest`·`setlister.api`·`subprocess`·`socket`·`urllib`·`httpx`·`shutil`이 없다 | integration |
| AC-4 | 고정 입력 F096(contract.md 4절) 파일 / 소스 행 읽기 / 소스 6개의 상태·플랫폼·D·측정 시점·모델 행 수·거부 행·청크·음량 길이가 계약 값과 같고, 금지 열의 값이 결과 어디에도 없다 | integration |
| AC-5 | F096 소스 행 / 소스 집계 / coverage·shares·통계·히스토그램이 092 함수의 결과와 같고 S1은 092 F1 값이다. D가 없는 S2는 범위 의존 값이 `null`이고 사유 코드가 계약과 같다 | unit |
| AC-6 | F096 소스 행 / 청크 근거 / 겹침 창, 실패 청크 시간, 창 안·밖 다른 라벨·같은 라벨 겹침, 음량 대조가 계약 값과 같다(S1 창 안 7.0·밖 1.5, S3 실패 5.0, S4 창 안 2.0) | unit |
| AC-7 | F096 파일 / CLI 두 번 실행 / 바이트가 같은 JSON. 최상위 출처·`determinability` 표가 계약과 같고, 절대 경로·생성 시각·금지 열 값이 없다. `--source-id` 필터가 동작한다 | integration |
| AC-8 | 이미 있는 출력 파일 또는 입력과 같은 출력 경로 / CLI / 종료 코드 2, 기존 파일과 입력 파일이 그대로다 | integration |

티어는 CONTRIBUTING.md 5.2를 따른다. 파일 기반 SQLite를 여는 테스트는 integration, 메모리의 값만 다루는 테스트는 unit이다.

## 범위 밖과 후속

| ID | 내용 | 담당 |
| --- | --- | --- |
| Y1-Run | 총괄이 승인한 Dev 사본으로 리포트를 한 번 실행하고 H1~H3 판정을 기록 | 총괄(운영) |
| Y2-A | 병합 전 측정·실패 청크 시간·스키마 태그를 MLflow에 기록(092 X1-A). 병합 빈틈 메움과 청크 겹침을 완전히 나누는 유일한 방법 | A |
| Y3-BC | 화면 비율 분모·배타 색·겹침 표시(092 X2-BC) | B/C |
| Y4-Doc | `docs/contracts/domains/segmentation.md:5` 정정(092 X4-Doc), 공용 `specs/README.md` 096 등록 | 총괄 |

## H1~H3에서 저장 행으로 알 수 있는 것과 없는 것

| 가설 | 저장 행으로 판정 가능 | 앞으로의 기록이 있어야 함 |
| --- | --- | --- |
| H1 원본 합 27,968초 = 병합 뒤 행의 `raw_seconds` | 병합 뒤 행의 원본 합과 분류별 원본 합, 측정 시점이 `post_merge`인지 | 인계서 합계를 만든 조회 방식 자체, 끝난 분석의 병합 전 원본 합 |
| H2 초과의 주원인은 병합 빈틈 메움 | 범위 밖 시간, 청크 겹침 창 **밖**의 다른 라벨 겹침(빈틈 메움의 하한), 창 **안**의 겹침(미판정 몫), 실패 청크 시간 | 창 안 겹침을 청크 겹침과 빈틈 메움으로 나누는 값 — `finalize_source`에서 병합 전 집계를 기록해야 한다(Y2-A) |
| H3 음량 21,846개 = `ceil(D)` | 음량 길이, `ceil(D)`, 차이, D의 소수부, D가 마지막 청크 끝과 같은지 | D가 탐지 값인지 마지막 청크 끝에서 채운 값인지(출처 기록 없음) |

리포트는 판정을 내리지 않고 위 값만 낸다. 인계서 수치와의 대조와 결론은 Y1-Run에서 사람이 기록한다.

## 결정 기록

- 2026-12-22 총괄 배정: 096은 092 X3의 로컬 읽기 전용 리포트다. 입력은 명시적 SQLite 사본 또는 합성 고정 입력이고 네트워크·Dev가 없다.
- 2026-12-22 설계: 읽기 전용은 표준 `sqlite3`의 `mode=ro` URI, `PRAGMA query_only`, `Connection.set_authorizer` 허용 목록으로 강제한다.
  SQLAlchemy 엔진은 쓰지 않는다(쓰기 가능한 기본 연결과 환경 변수 대체를 피하려고).
- 2026-12-22 설계: 새 의존성·DB 모델·마이그레이션·API·파이프라인 변경이 없다.
- 2026-12-22 총괄 정정(096-T1 STOPPED): 옆 파일 없는 WAL 형식 사본을 `mode=ro`로 열면 `-shm`·`-wal`이 생겨 AC-1 디렉터리 보존이 깨진다.
  입력은 **롤백 저널 형식(헤더 18·19 = 1·1) 단일 파일 사본만** 받고, WAL 형식은 옆 파일이 없어도 연결 전에 거부한다. 순서는 일반 파일 → 옆 파일
  (`-wal`·`-shm`·`-journal`, 입력·해석 경로) → 활성 DB → 고정 헤더 `rb` 읽기 → 헤더 검사 → 연결. `immutable=1`은 쓰지 않는다. 운영자는 SQLite 백업 뒤
  사본에서만 DELETE 모드로 바꾼다. 근거: https://sqlite.org/wal.html#read_only_databases, https://sqlite.org/fileformat.html#file_format_version_numbers.
  AC-1과 T1 수정 파일 목록은 그대로다.

## 미결 사항

없음.

## 검증 기록

태스크별 독립 검토(spec-verify 전). 기준 계약 `f230754`.

| 태스크 | 커밋 | 독립 검토 | 결과 |
| --- | --- | --- | --- |
| T1 (AC-1~AC-3) | `adc1f07` | 변경 경로 2개(`src/setlister/pipeline/segment_audit.py`, `tests/test_segment_audit_readonly.py`)가 T1 허용 목록과 정확히 같고 `agent_scope --range f230754..adc1f07` 종료 0·트레일러 2개(`Task: 096-T1`, `Co-Authored-By: Codex`). `open_readonly` 순서(일반 파일 → 옆 파일 입력·해석 경로 6개 → 설정·기본 활성 DB → `rb` 100바이트 → 헤더 → `mode=ro` → `query_only` → authorizer)와 사유 문자열·`from None`·`READABLE_*`·`_authorize`가 계약 1절과 같음. 활성 DB(WAL 형식 하드 링크 포함)는 `Path.open`·`sqlite3.connect` 전에, 옆 파일 없는 WAL은 `sqlite3.connect` 전에 거부. 롤백 저널 백업 사본은 열린 동안·닫은 뒤 디렉터리 목록·SHA-256 불변. 거부 메시지에 절대 경로 없음(`unreadable`의 원인 `OSError` 경로 포함), 설정 실패 2종에서 연결 닫음 | 통과 |
| T2 (AC-4) | `3bd29f0` | 변경 경로 3개(`src/setlister/pipeline/segment_audit.py`, `tests/segment_audit_fixture.py`, `tests/test_segment_audit_rows.py`)가 T2 허용 목록과 정확히 같고 `agent_scope --range b6f41ff..3bd29f0` 종료 0·트레일러 2개(`Task: 096-T2`, `Co-Authored-By: Codex`). `StoredSegment`·`ChunkRow`·`Stage`·`SourceRows`(frozen, `extra="forbid"`)·`load_sources` 시그니처와 고정 SQL 4개(열 나열, `*` 없음, 허용 열만)가 계약 2절과 같음. 정렬은 SQL `ORDER BY`(소스 id, 구간 `(start_time, id)`, 청크 `chunk_index`)이고 `source_ids`는 SQL을 바꾸지 않고 결과만 거른다(없는 id 무시·중복 무시·오름차순). 라벨 검사가 `SegmentSpan` 검증보다 먼저라 `"music"`은 `unknown_label`, 길이 0 구간은 `invalid_span`이며 `models`·`stage`는 거부 행도 센다. `sqlite3.OperationalError` → `AuditInputError("unsupported schema")` `from None`. 음량은 배열이면 길이, 행은 있는데 배열이 아니면 `None`·`loudness_unreadable`. F096 도우미가 계약 5절 표(S1 = 092 F1 8개, 사적 값·`users` 행, `"music"`만 표준 `sqlite3`)와 같음. 결과 JSON에 사적 값 없음, 읽기 뒤 입력 바이트·디렉터리 목록 불변. 이 모듈은 DB에 쓰지 않는다(T1 연결 안전성 승계) | 통과 |
| T3 (AC-5, AC-6) | `c0e464f` | 변경 경로 2개(`src/setlister/pipeline/segment_audit.py`, `tests/test_segment_audit_report.py`)가 T3 허용 목록과 정확히 같고 `agent_scope --range 1aaa465..c0e464f` 종료 0·트레일러 2개(`Task: 096-T3`, `Co-Authored-By: Codex`). `DurationEvidence`·`ChunkEvidence`·`Attribution`·`SourceAudit`(frozen)·`audit_source` 시그니처가 계약 3절과 같음. coverage·shares·통계·히스토그램·음량은 092 함수 호출 그대로이고(새 스윕 없음), D 유효성은 `segment_coverage`의 `duration_seconds`로 판정(None → missing, ≤0·±inf·NaN → invalid). 창은 `[0, D)`로 자른 청크 쌍 교집합의 합집합(맞닿으면 합침·길이 0 제외), `failed_only`는 failed 합집합 − done 합집합(각 합집합이 서로소라 겹침 한 번만 뺌, 다른 상태 무시), 창 안 집계는 창마다 잘라 당긴 `SegmentSpan`으로 `segment_coverage`를 다시 부르고 outside = 전체 − inside. `matches_last_chunk_end`는 잘리지 않은 `max(end_time)`과 비교(S4 12.5 → False). 청크 없음·시각 하나라도 없음·D 무효면 창·실패·attribution 전부 None. `missing`·`by_status` 오름차순, 같은 입력 두 번 `model_dump_json` 동일, 새 필드에 사적 열 없음·새 import는 `itertools`·`math`뿐 | 통과 |
| T4 (AC-7, AC-8) | `4944f8a` | 변경 경로 2개(`src/setlister/pipeline/segment_audit.py`, `tests/test_segment_audit_cli.py`)가 T4 허용 목록과 같고 `agent_scope --range 1c12862..4944f8a` 종료 0·트레일러 2개(`Task: 096-T4`, `Co-Authored-By: Codex`). `InputProvenance`·`Determinability`·`AuditReport`(frozen, `extra="forbid"`)·`REPORT_SCHEMA` `"096.1"`·`build_report`·`render_report`·`main` 시그니처와 `DETERMINABILITY` 문자열 9+5개가 계약 4절 표와 같음. `build_report`는 `_validate_snapshot`(T1 검사 그대로 분리) → `hashlib.file_digest` SHA-256·`fstat` 크기 → `with closing(open_readonly(...))` 순서이고, `schema_sha256`은 `sqlite_master`를 `ORDER BY type, name`·`\t`/`\n` 연결한 UTF-8 해시. `source_ids`는 오름차순·중복 제거, 없으면 `None`, `source_ids_not_found`는 선택 중 행 없는 id. `render_report`는 `sort_keys=True, indent=2, ensure_ascii=False` + `\n`, 생성 시각·호스트·절대 경로 없음(`file_name`은 `path.name`). `--out`은 `open("x", encoding="utf-8", newline="\n")`라 이미 있는 파일·입력 자신은 쓰지 않고 2, `AuditInputError`·`OSError`는 파일 이름만 표준 오류에 쓰고 2, 해시 실패 `OSError`는 `unreadable`(경로 숨김), 설정 DB는 해시 전에 거부. `__main__`만 `# pragma: no cover` | 통과 |

Claude T1 독립 재검증(HEAD `adc1f07`, `PYTHONUTF8=1 UV_OFFLINE=1`, `uv run --no-sync`, SQLite 3.49.1, `tmp_path` 합성 DB만):
`pytest tests/test_segment_audit_readonly.py --no-cov` → `35 passed`, `ruff check .` 통과, `ruff format --check .` → `696 files already formatted`
(`--preview`로 `contract.md` Markdown 예시도 정형), `mypy` → `93 source files` 통과. 전체 `pytest`는 다시 돌리지 않았고 Codex 보고
(`1266 passed, 8 deselected`, `TOTAL 4583 Stmts / 936 Branch, 100%`, `segment_audit.py` 52 / 24, 100%)를 근거로 둔다.
참고(차단 아님): 해석 경로 쪽 옆 파일(심볼릭 링크 입력) 분기는 코드에 있으나 전용 테스트는 없다. 브랜치 커버리지는 100%다.

Claude T2 독립 재검증(HEAD `3bd29f0`, `PYTHONUTF8=1 UV_OFFLINE=1`, `uv run --no-sync`, `tmp_path` 합성 DB만):
`pytest tests/test_segment_audit_rows.py tests/test_segment_audit_readonly.py --no-cov` → `41 passed`, 같은 범위 `--cov-branch`에서 `segment_audit.py` 135 / 40, 100%,
변경 3파일 `ruff check`·`ruff format --check` 통과, `mypy` → `93 source files` 통과, `Any`·`# type: ignore` 없음. 전체 `pytest`는 다시 돌리지 않았고
Codex 보고(`1272 passed`, 커버리지 100%)를 근거로 둔다. T3 착수 가능: `SourceRows`·`StoredSegment`·`ChunkRow`와 `write_f096`가 계약 그대로다.

Claude T3 독립 재검증(HEAD `c0e464f`, `PYTHONUTF8=1 UV_OFFLINE=1`, `uv run --no-sync`, 메모리 합성 입력만):
`pytest tests/test_segment_audit_report.py tests/test_segment_audit_rows.py --no-cov` → `29 passed`, T1~T3 세 파일 `--cov-branch`에서 `segment_audit.py` 238 / 62, 100%,
변경 2파일 `ruff check`·`ruff format --check` 통과, `mypy` → `93 source files` 통과, `Any`·`# type: ignore` 없음. 합성 프로브(테스트 밖, 저장 안 함)로
D 0·−1·inf·NaN → invalid·창 None, D 밖·역순 청크 제외(`[5,15)` failed·D 10 → failed 2.0, 실패가 done 안에 있으면 0), 세 청크 겹침 한 번만(8.0), 맞닿은 두 청크 창 `()`,
창을 걸친 구간의 다른 라벨 안 3.0·밖 2.0·같은 라벨 안 1.0·밖 1.0(합 = 전체 5.0·2.0), 빈 소스 사유 3개, 결정적 JSON을 확인했다. 전체 `pytest`는 총괄 B 몫이라 돌리지 않았다.
참고(차단 아님): 음량 expected·actual·delta는 092 `loudness_alignment` 결과와 `==`로만 확인하고 계약 5절 숫자를 직접 단언하지 않는다. T4 착수 가능: `audit_source`·`SourceAudit`가 계약 3절 그대로다.

Claude T4 독립 재검증(HEAD `4944f8a`, `PYTHONUTF8=1 UV_OFFLINE=1`, `uv run --no-sync`, `tmp_path`·스크래치 합성 F096 DB만, 실데이터·Dev 없음):
T1~T4 네 파일 `pytest -m "integration or not integration" --no-cov` → `71 passed`, 같은 범위 `--cov-branch`에서 `segment_audit.py` 304 / 64, 100%,
변경 2파일 `ruff check`·`ruff format --check` 통과, `mypy` → `93 source files` 통과, `Any`·`# type: ignore` 없음. 합성 프로브(테스트 밖, 끝나고 지움)로
`python -m setlister.pipeline.segment_audit` `--out` 성공 0, 이미 있는 출력·없는 상위 디렉터리·디렉터리 출력 → 2(`<이름>: cannot create output`), 헤더 아닌 파일·빈 파일 → 2(`not a SQLite database header`),
`--source-id x` → argparse 2, `--source-id 2 --source-id 2 --source-id 1` → `[1, 2]`, 출력에 `PRIVATE-`·`example.invalid`·사용자·임시 경로 없음, 입력 SHA-256과 디렉터리 목록 불변을 확인했다.
전체 `pytest`는 다시 돌리지 않았고 Codex 보고(`1302 passed`, 커버리지 100%)를 근거로 둔다. 최종 spec-verify(전체 파이프라인·AC 매핑)는 아직이다.
참고(차단 아님): `--out` 없이 표준 출력으로 내면 Windows 텍스트 모드가 `\n`을 `\r\n`으로 바꿔 `--out` 파일과 바이트가 다르다(CR 제거 뒤 동일). 계약은 `--out`만 LF를 정하므로 위반은 아니나,
결정적 바이트가 필요하면 `--out`을 쓴다. 쓰기 도중 `OSError`면 부분 파일이 남을 수 있다(만든 뒤 실패, 실사용 가능성 낮음).

### 최종 spec-verify (2026-12-23)

커밋 범위 `f230754..1e8a9e4`(구현 `adc1f07`·`3bd29f0`·`c0e464f`·`4944f8a`, 독립 검토 기록 포함). `PYTHONUTF8=1 UV_OFFLINE=1`, `uv run --no-sync`,
설치·체크포인트 내려받기·새 코드 없음. 입력은 `tmp_path` 합성 DB와 F096 도우미뿐이고 실제 감사 데이터·Dev 사본은 열지 않았다.
원문 출력은 무시 경로 `.agent-reports/096-verify/`(`4-unit.txt`·`5-integration.txt`·`6-coverage.txt`·`7-e2e.txt`)에 남겼다.

| 단계 | 명령 | 결과 |
| --- | --- | --- |
| 1 | `ruff check .` | `All checks passed!` |
| 2 | `ruff format --check .` | `700 files already formatted` |
| 3 | `mypy` | `Success: no issues found in 93 source files` |
| 4 | `pytest -m unit --no-cov -v` | `938 passed, 372 deselected` |
| 5 | `pytest -m integration --no-cov -v` | `371 passed, 939 deselected` |
| 6 | `pytest -q` | `1302 passed, 8 deselected`, `TOTAL 4835 / 0 / 976 / 0 100%`, `segment_audit.py 304 / 0 / 64 / 0 100%`, `coverage.py 174 / 0 / 50 / 0 100%` |
| 7 | `pytest -m e2e --no-cov -v -rs` | `7 passed, 1 skipped` — `test_panns_classifier_runs_on_the_real_checkpoint` SKIPPED(`no PANNs checkpoint`, 096과 무관, 내려받지 않음) |

4·5단계 합(1309)이 6단계(1302)보다 7 많은 것은 `test_email_login.py` 1개와 `test_upload_pipeline.py` 6개가 두 마커 실행에 모두 잡히기 때문이다(096 이전부터, 096 테스트는 한 티어에만 있음).

E2E 사전·사후 점검: 실행 전 3000·8000·8099 LISTENING 없음. 기존 로컬 `data/setlister.db`를 `mode=ro`·`query_only`로 읽어 `sources`·`chunks` 상태별 행이
모두 0(대기 행 없음), 점검 전후 SHA-256 `75b9193b…9387` 동일·옆 파일 없음. E2E 프로세스에만 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`,
`SETLISTER_DATA_ROOT=data/e2e-sources`를 줬다. 끝난 뒤 세 포트 LISTENING 없음, 이 작업 트리의 `uvicorn` 프로세스 없음, `data/setlister.db` SHA-256 그대로.

| AC | 테스트(실행 목록에서 확인) | 티어 | 결과 |
| --- | --- | --- | --- |
| AC-1 | `test_open_readonly_refuses_every_write`(10), `test_open_readonly_reads_allowed_columns`, `test_open_readonly_closes_connection_on_setup_error`(2) | integration | 통과 |
| AC-2 | `test_open_readonly_rejects_unsafe_inputs`(15), `test_open_readonly_accepts_rollback_backup_of_wal_source` | integration | 통과 |
| AC-3 | `test_open_readonly_refuses_private_columns`(5), `test_segment_audit_imports_no_media_or_network_modules` | integration | 통과 |
| AC-4 | `test_load_sources_reads_fixture_f096`, `test_load_sources_filters_by_source_id`(3), `test_load_sources_never_returns_private_values`, `test_load_sources_rejects_unsupported_schema` | integration | 통과 |
| AC-5 | `test_audit_source_reuses_coverage_functions`, `test_audit_source_reports_missing_reasons`(11) | unit | 통과 |
| AC-6 | `test_audit_source_chunk_evidence_and_attribution`(8), `test_overlap_windows_merge_touching_and_clip_to_duration`(3) | unit | 통과 |
| AC-7 | `test_main_writes_identical_bytes_twice`, `test_report_carries_provenance_and_determinability`, `test_main_filters_sources_and_reports_unknown_ids`, `test_main_prints_to_stdout_without_out` | integration | 통과 |
| AC-8 | `test_main_refuses_existing_or_input_output`, `test_configured_database_is_rejected_before_hashing`, `test_hash_error_hides_path` | integration | 통과 |

096 테스트 71개(unit 23, integration 48) 모두 PASSED, 실패·스킵 없음.

계약 대조: `aed5371..HEAD`의 코드 변경은 `src/setlister/pipeline/segment_audit.py`와 테스트 5파일뿐(모델·마이그레이션·API·파이프라인·프런트엔드·의존성 변경 없음).
`Any`·`# type: ignore`·`setlister.api` import 없음, `dict[...]` 필드(`models`·`rejected`·`by_status`·`span_statistics`)는 contract.md 2·3절 그대로다. 이름·시그니처·SQL·
사유 문자열은 태스크별 독립 검토(위 표)에서 계약과 대조했다. 화면 영역 없음(SEG 백엔드 전용).

남은 것과 한계(완료 조건 아님): Y1-Run(총괄 승인 Dev 사본 실행과 H1~H3 판정)은 하지 않았고 별도 대기다. Y2-A·Y3-BC·Y4-Doc(공용 `specs/README.md` 096 등록 포함)은
담당자 몫이라 이 커밋에서 건드리지 않았다. 표준 출력 모드의 Windows CRLF와 쓰기 도중 `OSError` 시 부분 파일 가능성(T4 참고)은 그대로다.
