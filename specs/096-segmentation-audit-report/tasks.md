# 096 태스크

T1~T4는 모두 새 모듈 `src/setlister/pipeline/segment_audit.py` 하나와 태스크별 새 테스트 파일만 바꾼다. 로컬 임시 SQLite 파일과
합성 고정 입력 F096만 쓴다. Dev·원격·네트워크·실제 DB·고정 포트·설치가 없다. 구현 위임은 총괄이 배정한다.

공통

- **구현은 Codex**(codex-relay). 이름·시그니처·SQL·기대값은 [contract.md](contract.md)에서 **그대로 복사**한다.
- 백엔드 VERIFY: `PYTHONUTF8=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest`
  (라인·브랜치 커버리지 100%). e2e는 이 스펙과 무관하다.
- 집계는 `setlister.segmentation.coverage`의 함수만 부른다. `coverage.py`·`spans.py`·`store.py`·`db/models.py`·`db/database.py`·`ingest/**`·`api/**`·
  `frontend/**`·`pyproject.toml`·`uv.lock`·`specs/README.md`는 수정 파일이 아니다. `Any`·맨 컬렉션·`# type: ignore` 금지.
- 모든 테스트는 `tmp_path` 안의 파일만 만든다. 리포트 경로는 `data/`·환경 변수 DB를 열지 않는다.
- 파일 기반 SQLite를 여는 테스트 파일은 `pytestmark = pytest.mark.integration`, 메모리 값만 다루면 `pytest.mark.unit`(CONTRIBUTING.md 5.2).
  실수 비교는 `pytest.approx(abs=1e-9)`.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3 | T1 |
| AC-4 | T2 |
| AC-5, AC-6 | T3 |
| AC-7, AC-8 | T4 |

### T1 사본 SQLite를 쓰기·첨부·금지 열 없이 연다

- 담당: Codex
- AC: AC-1, AC-2, AC-3
- 테스트: integration · `tests/test_segment_audit_readonly.py`
  - `test_open_readonly_reads_allowed_columns` — 표준 `sqlite3`로 `tmp_path`에 `sources`·`chunks` 표를 만든 파일에서 허용 열 SELECT가 값을 낸다
    - (T1 fix) 권한 함수를 직접 단언한다: `segment_audit._authorize(sqlite3.SQLITE_FUNCTION, None, "CURRENT_TIMESTAMP", None, None) == sqlite3.SQLITE_OK`,
      같은 호출에서 `arg2`가 `"current_timestamp"`·`"CURRENT_DATE"`·`"datetime"`이면 `sqlite3.SQLITE_DENY`
    - (T1 fix) 실제 읽기: `sources`에 `created_at TEXT DEFAULT CURRENT_TIMESTAMP` 열이 있고 그 열에 고정 값 `'2026-01-02 03:04:05'`를 명시해 넣은 파일에서
      `open_readonly`로 `SELECT id, status, created_at FROM sources`가 `[(1, "done", "2026-01-02 03:04:05")]`이다(SQLite 버전과 무관하게 통과).
      이 스키마는 이 테스트의 입력에만 쓰고(도우미에 기본값 `False`인 키워드를 더하거나 테스트 안에서 직접 만든다), 다른 T1 테스트의 입력 스키마는 바꾸지 않는다
  - `test_open_readonly_refuses_every_write` — `INSERT`·`UPDATE`·`DELETE`·`CREATE TABLE`·`CREATE TEMP TABLE`·`DROP TABLE`·`ATTACH`·`VACUUM INTO`·
    `PRAGMA query_only = OFF`·`SELECT load_extension('x')`가 모두 `sqlite3.DatabaseError`이고, 실행 뒤 입력 SHA-256이 같고 `tmp_path`에 새 파일이 없다
    (`pytest.mark.parametrize`)
  - `test_open_readonly_refuses_private_columns` — `SELECT audio_path FROM chunks`, `SELECT title FROM sources`, `SELECT * FROM sources`, `users` 표 읽기가 거부된다
  - `test_open_readonly_rejects_unsafe_inputs` — 아래 경우마다(`parametrize`) `AuditInputError`이고 메시지가 정확히 `f"{이름}: {사유}"`(contract.md 1절 사유 문자열)이며
    `tmp_path` 절대 경로가 없고, 호출 전후 `tmp_path` 재귀 파일 목록과 (입력이 파일이면) 입력 SHA-256이 같다:
    없는 경로, 디렉터리(`not a regular file`); 롤백 형식 DB 옆의 `-wal`·`-shm`·`-journal` 각각(빈 파일로 만듦, `sidecar file present`);
    `SETLISTER_DATABASE_URL`이 가리키는 파일(`monkeypatch.setenv`, `configured database`); `monkeypatch.chdir`한 디렉터리의 `data/setlister.db`(`default database`);
    0바이트 파일·99바이트 파일·서명 첫 바이트만 바꾼 100바이트 이상 파일(`not a SQLite database header`);
    **옆 파일 없는 WAL 형식 DB**(합성: 연결 → `PRAGMA journal_mode=WAL` → 표·행 → 커밋 → 닫기 뒤 디렉터리에 `audit.db`만 있고 헤더 18·19 = 2·2임을 먼저 단언,
    `WAL-mode database; make a rollback-journal backup`); 롤백 형식 DB 사본의 18·19바이트를 `(1, 2)`·`(2, 1)`로 바꾼 파일(WAL 사유)과 `(3, 3)`(`unsupported file format version`); 롤백 형식 DB에서 `monkeypatch`로 `pathlib.Path.open`이 절대 경로를 담은 `OSError`를 내게 한 경우(`unreadable`, `__cause__`·`__suppress_context__`로 연결 끊김 확인).
    활성 DB 경우는 그 파일이 WAL 형식이어도 사유가 `configured database`·`default database`다(헤더보다 먼저 검사)
  - `test_open_readonly_accepts_rollback_backup_of_wal_source` — 합성 WAL DB(디렉터리 A)를 `source.backup(copy)`로 디렉터리 B에 백업하고 사본에서만
    `PRAGMA journal_mode=DELETE`(→ `('delete',)`)한 뒤 닫는다. A의 원본 SHA-256 불변·A 목록 `['audit.db']`, B 헤더 18·19 = 1·1. `open_readonly(B/audit.db)`의
    연결이 **열린 채로** 허용 열 SELECT가 값을 내고 그 시점 B 목록 `['audit.db']`·SHA-256 불변, `close()` 뒤에도 같다(테스트 쓰기는 백업 단계뿐)
  - `test_segment_audit_imports_no_media_or_network_modules` — `ast`로 모듈 import를 읽어 `setlister.ingest`·`setlister.api`·`setlister.db.database`·
    `subprocess`·`socket`·`urllib`·`httpx`·`shutil`·`numpy`가 없다
- 수정 파일: `src/setlister/pipeline/segment_audit.py`
- 커밋: `feat(pipeline): open segment audit databases read-only` (트레일러 `Task: 096-T1`)
- 메모: contract.md 1절만 만든다(`AuditInputError`, `READABLE_COLUMNS`, `READABLE_FUNCTIONS`, `open_readonly`, 비공개 `_authorize`). 순서
  일반 파일 → 옆 파일(`-wal`·`-shm`·`-journal`, 입력·해석 경로) → 활성 DB → 고정 헤더 100바이트 `rb` 읽기 → 헤더 검사 → `mode=ro` URI(해석 경로) →
  `PRAGMA query_only = ON` → `set_authorizer`를 바꾸지 않는다. `immutable=1`을 쓰지 않는다. 거부는 `from None`. 2~4절은 만들지 않는다.
  `test_open_readonly_refuses_every_write`·`reads_allowed_columns`·`refuses_private_columns`의 입력은 기본(롤백) 저널 모드로 만든 합성 DB다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT (`adc1f07`, 독립 검토 통과 — spec.md 검증 기록)
- T1 fix (PR #5 CI, SQLite 3.55.0 — contract.md 1절 `CURRENT_TIMESTAMP` 예외): `READABLE_FUNCTIONS`에 정확한 문자열 `"CURRENT_TIMESTAMP"` 하나만 더하고
  `test_open_readonly_reads_allowed_columns`에 위 (T1 fix) 단언 두 개를 더한다. 다른 권한 규칙·열 목록·열기 순서·테스트는 바꾸지 않는다.
  수정 파일은 T1과 같다(`src/setlister/pipeline/segment_audit.py`, `tests/test_segment_audit_readonly.py`). VERIFY는 공통과 같다(커버리지 100%).
  커밋: `fix(pipeline): allow the CURRENT_TIMESTAMP column default in audit reads` (트레일러 `Task: 096-T1`)
  - [x] RED
  - [x] GREEN
  - [x] VERIFY
  - [x] COMMIT (`7f13bed`, 설계 검토 통과 — `READABLE_FUNCTIONS`에 정확한 `"CURRENT_TIMESTAMP"`만 추가, 권한 직접 단언·고정 값 기본값 열 읽기 테스트, `agent_scope --range 47117c4..7f13bed` 종료 0, 전체 pytest 2892 passed·라인·브랜치 100%)

### T2 소스별 저장 행과 측정 시점·출처를 읽는다

- 담당: Codex
- AC: AC-4
- 테스트: integration · `tests/test_segment_audit_rows.py`
  - `test_load_sources_reads_fixture_f096` — `write_f096`로 만든 파일에서 S1~S6의 status·platform·D·created_at 텍스트·stage·models·rejected·
    segments 수·chunks·loudness_length·loudness_unreadable가 contract.md 5절과 같다
  - `test_load_sources_filters_by_source_id` — `source_ids=[4, 1, 99]` → id 1, 4만 오름차순
  - `test_load_sources_never_returns_private_values` — 결과 `model_dump_json()`에 `PRIVATE-`·`private-096`·`example.invalid`가 없다
  - `test_load_sources_rejects_unsupported_schema` — `segments` 표가 없는 파일이 `AuditInputError`
- 수정 파일: `src/setlister/pipeline/segment_audit.py`, `tests/segment_audit_fixture.py`
- 커밋: `feat(pipeline): load stored segment rows for the audit report` (트레일러 `Task: 096-T2`)
- 메모: contract.md 2절과 5절 고정 입력. `tests/segment_audit_fixture.py`는 테스트 도우미라 `make_engine`·`Base`·ORM을 써도 된다(쓰기는 `tmp_path` 파일에만).
  `"music"` 행만 표준 `sqlite3`로 넣는다. 도우미는 `pytestmark`가 없는 일반 모듈이다(`test_`로 시작하지 않음). `tests/`에 `__init__.py`가 없고
  pytest 기본 import 방식(prepend)이라 테스트에서 `from segment_audit_fixture import write_f096`로 가져온다(mypy는 `setlister`만 검사).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT (`3bd29f0`, 독립 검토 통과 — spec.md 검증 기록)

### T3 소스마다 092 집계와 청크 근거를 낸다

- 담당: Codex
- AC: AC-5, AC-6
- 테스트: unit · `tests/test_segment_audit_report.py`
  - `test_audit_source_reuses_coverage_functions` — S1~S6의 `SourceRows`를 코드로 만들어(파일 없음) `coverage`·`shares`·`span_statistics`·
    `singing_score_histogram`·`loudness`가 같은 입력의 092 함수 결과와 `==`이고, S1이 092 F1 값이다
  - `test_audit_source_reports_missing_reasons` — S1~S6의 `duration`·`missing`이 contract.md 5절과 같다(`parametrize`)
  - `test_audit_source_chunk_evidence_and_attribution` — S1~S6의 overlap_windows·overlap_seconds·failed_only_seconds·네 attribution 값
  - `test_overlap_windows_merge_touching_and_clip_to_duration` — 청크 `[0,10)`·`[5,20)`·`[10,25)`·`[18,30)`, D 22 → 창 `((5.0, 22.0),)`;
    청크 하나에 시각이 없으면 창·attribution 모두 None이고 `chunk_times_missing`
- 수정 파일: `src/setlister/pipeline/segment_audit.py`
- 커밋: `feat(pipeline): audit stored segments with coverage and chunk evidence` (트레일러 `Task: 096-T3`)
- 메모: contract.md 3절. 창 안 집계는 창마다 구간을 잘라 당긴 `SegmentSpan`으로 `segment_coverage`를 다시 부른다(새 스윕을 만들지 않는다).
  outside = 전체 − inside. 메모리 값만 쓰므로 unit이다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT (`c0e464f`, 독립 검토 통과 — spec.md 검증 기록)

### T4 결정적 JSON 리포트와 CLI를 낸다

- 담당: Codex
- AC: AC-7, AC-8
- 테스트: integration · `tests/test_segment_audit_cli.py`
  - `test_main_writes_identical_bytes_twice` — F096 파일로 `main([db, "--out", a])`, `main([db, "--out", b])` → 둘 다 0이고 바이트가 같다. 입력 SHA-256 불변
  - `test_report_carries_provenance_and_determinability` — `report_schema` `"096.1"`, `coverage_contract` `"092"`, `input.file_name`·`sha256`·`size_bytes`·
    `read_mode`, `determinability`가 contract.md 4절 표와 같고, 출력 문자열에 `str(tmp_path)`·`PRIVATE-`·`example.invalid`가 없다
  - `test_main_filters_sources_and_reports_unknown_ids` — `--source-id 3 --source-id 99` → sources는 S3 하나, `source_ids` `[3, 99]`, `source_ids_not_found` `[99]`
  - `test_main_prints_to_stdout_without_out` — `capsys`로 표준 출력이 `render_report(build_report(db))`와 같다
  - `test_main_refuses_existing_or_input_output` — 이미 있는 `--out`, `--out`이 입력 자신, 없는 입력 → 각각 2. 기존 파일 내용과 입력 SHA-256이 그대로다
- 수정 파일: `src/setlister/pipeline/segment_audit.py`
- 커밋: `feat(pipeline): write the read-only segment audit report` (트레일러 `Task: 096-T4`)
- 메모: contract.md 4절. 생성 시각·절대 경로·호스트를 넣지 않는다. `if __name__ == "__main__": raise SystemExit(main())`만 `# pragma: no cover`.
  T2의 `tests/segment_audit_fixture.py`를 import만 한다(수정 금지).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT (`4944f8a`, 독립 검토 통과 — spec.md 검증 기록)

### 검증

- [x] spec-verify (2026-12-23, `f230754..1e8a9e4`): 백엔드 고정 7단계 통과(`1302 passed`, 라인·브랜치 100%, e2e `7 passed, 1 skipped` — PANNs 체크포인트 없음),
  AC-1~AC-8 실행 테스트 71개 통과. 기록은 spec.md "최종 spec-verify". Y1-Run(Dev 사본 실행)은 별도 대기.
