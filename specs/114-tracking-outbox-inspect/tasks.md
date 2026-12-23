# 114 태스크

이 스펙의 태스크는 T1~T4이다. 제품 파일은 새 모듈 `src/setlister/tracking/outbox_inspect.py` 하나만,
테스트는 `tests/outbox_inspect_fixtures.py`(새)·`tests/test_outbox_inspect_open.py`(새, integration)·`tests/test_outbox_inspect_report.py`(새, unit)·`tests/test_outbox_inspect_read.py`(새, integration)·`tests/test_outbox_inspect_cli.py`(새, integration)만 바꾼다.
요청 단위 `requeue`·폐기·정리·보존 기한·Dev·문서 정리는 spec.md "범위 밖" FO-1~FO-7이다. **114는 outbox를 바꾸지 않고, 환경·시계·네트워크를 읽지 않는다.**

## 공통

- **시작 조건: 충족.** spec.md "결정" D1~D11·K1~K7이 2026-12-23 권고 그대로 총괄 승인됐다(`57405e5` 기준, 오프라인 조회 한정, spec `status: Planned`). T1부터 순서대로 시작한다.
  106 C2(멈춘 행 폐기 방침)는 시작 조건이 아니고 사용자 결정 대기다. 114는 C2를 추정하지 않는다. 활성화·삭제·`requeue`·전송자·실제 데이터·네트워크·Dev는 승인 범위 밖이다.
- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처·SQL 열 목록은 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다.
- 기준: `c0c5cc4`(113 Done) 위 114 설계 `57405e5`와 그 승인 기록 커밋.
- **수정 파일이 아닌 것**: 새 파일 밖의 `src/setlister/tracking/*`(`outbox.py`·`spool.py`·`sender.py`·`lifecycle.py`·`rest.py`·`artifacts.py` 포함), `src/setlister/pipeline/*`(113 `backfill.py` 포함), `api/*`·`ingest/*`·`db/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
  기존 테스트와 도우미(`tests/tracking_spool_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_spool_outbox.py tests/test_tracking_upload_outbox.py tests/test_tracking_lifecycle.py tests/test_backfill_read_only.py`를 고치지 않은 채 통과시킨다.
- 테스트 티어: `test_outbox_inspect_report.py`는 `pytestmark = pytest.mark.unit`(DB·파일 없음, 모델 직접 생성). 나머지 셋은 `pytestmark = pytest.mark.integration`(임시 **파일** DB — CONTRIBUTING 5.2).
  임시 파일은 `tmp_path` 아래만. 실제 outbox·DB·`data/`·`.env`·네트워크·서브프로세스·`TestClient`·`time.sleep` 없음. 공통 입력은 `tests/outbox_inspect_fixtures.py`에서만(`from outbox_inspect_fixtures import …`, 테스트 파일 사이 import 금지). 원문 자리에는 합성 `SECRET`·`PATH_TOKEN`만.
- 백엔드 VERIFY: `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`만 pyproject 제외). 새 pydantic 모델은 `SpoolSummary`·`StoppedRow`·`OutboxInspection` 셋, 새 Protocol·추상 클래스 없음. 로그 없음.
- 쓰기 금지 확인: 제품 모듈은 `make_outbox_engine`·`ensure_outbox_schema`·`TrackingOutbox`·`resolve_outbox_path`를 부르지 않는다. 테스트는 반례·시드에서만 쓴다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |

## 태스크

### T1 outbox를 바꾸지 않는 읽기 전용 연결로 연다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_outbox_inspect_open.py::test_read_only_uri_escapes_the_path, tests/test_outbox_inspect_open.py::test_closed_wal_outbox_reads_without_changing_the_main_file, tests/test_outbox_inspect_open.py::test_unavailable_outboxes_are_not_created, tests/test_outbox_inspect_open.py::test_unescaped_uri_counterexample_creates_a_file, tests/test_outbox_inspect_open.py::test_product_engine_counterexamples_write, tests/test_outbox_inspect_open.py::test_open_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_open.py
- 메모:
  - contract 2절 `INSPECT_BUSY_TIMEOUT_SECONDS`·`OutboxUnavailableError`·`outbox_read_only_uri`·`open_outbox_read_only`. 6.2절 표 전부.
  - 도우미(contract 6.1): 다시 내보내기, 키 상수 셋, `seed_inspection_outbox`·`closed_outbox`(T1이 만듦 — 6.1 표 그대로), `inject_on`·`traced`는 T3 몫.
  - 반례 테스트(6.2 "제품 엔진" (a)~(d))는 제품 엔진이 왜 금지인지 고정한다. 제품 엔진 동작이 표와 다르면 고치지 말고 멈추고 보고한다.
  - 닫힌 WAL 보조 파일(`-shm`·`-wal` 0 B)은 D2 부작용으로 **기대값**이다. `fingerprint`는 폴더 전체를 보므로 본 파일 항목 같음 + 새 항목 이름·크기를 따로 확인한다.
  - RED: 모듈 없음 → `ImportError`. GREEN 뒤 기존 테스트 보존 목록.
- 커밋: feat(tracking): open the outbox read-only without touching it
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 멈춘 행 보고서는 허용된 필드만 결정적으로 렌더링한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_outbox_inspect_report.py::test_known_error_formats_pass_through, tests/test_outbox_inspect_report.py::test_other_errors_are_unrecognized, tests/test_outbox_inspect_report.py::test_error_allowlist_matches_the_writers, tests/test_outbox_inspect_report.py::test_unknown_enum_values_are_unrecognized, tests/test_outbox_inspect_report.py::test_models_refuse_unprintable_values, tests/test_outbox_inspect_report.py::test_report_has_exactly_the_contract_keys, tests/test_outbox_inspect_report.py::test_report_carries_no_private_text, tests/test_outbox_inspect_report.py::test_empty_report, tests/test_outbox_inspect_report.py::test_refusal_report_is_the_reason_only, tests/test_outbox_inspect_report.py::test_report_module_imports
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_report.py
- 메모:
  - contract 3절 상수·`InspectRefusal`·`InspectRefused`·`known_value`(PEP 695)·`classify_last_error`·모델 셋·모델 검사 표·`render_inspection`·`render_refusal`. 6.3절 표 전부.
  - 허용 목록 일치 테스트만 `setlister.tracking.rest`(`Operation`·`FailureKind`)·`setlister.tracking.sender`(`UNCONFIRMED_ERROR`)를 import한다. 제품 모듈은 import하지 않는다.
  - unit이므로 DB·파일을 쓰지 않는다. 6.1 기대값(순서·합계·행 값)을 모델로 직접 만드는 도우미 `expected_inspection()`을 fixtures에 더한다(T3가 실제 읽기 결과와 `==`로 비교).
  - D5·D6·D9가 권고와 다르게 승인되면 멈추고 보고한다.
- 커밋: feat(tracking): render a privacy-safe stopped outbox report
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 한 읽기 트랜잭션에서 멈춘 행·합계·스풀 크기를 읽는다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_outbox_inspect_read.py::test_reads_stopped_rows_with_reason_and_spool, tests/test_outbox_inspect_read.py::test_limit_truncates_but_totals_cover_all_rows, tests/test_outbox_inspect_read.py::test_invalid_limit_reads_nothing, tests/test_outbox_inspect_read.py::test_v1_outbox_has_no_spool_and_is_not_migrated, tests/test_outbox_inspect_read.py::test_unsupported_schemas_are_refused, tests/test_outbox_inspect_read.py::test_invalid_stored_values_are_refused, tests/test_outbox_inspect_read.py::test_stored_spool_columns_are_reported_as_stored, tests/test_outbox_inspect_read.py::test_one_transaction_reads_one_snapshot, tests/test_outbox_inspect_read.py::test_open_writer_does_not_block_the_read, tests/test_outbox_inspect_read.py::test_read_selects_only_contract_columns, tests/test_outbox_inspect_read.py::test_read_module_imports
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_read.py
- 메모:
  - contract 4절 상수·`READ_COLUMNS`·`read_outbox_inspection` 규칙 1~11, SQL 열 순서·필터·정렬 그대로. 6.4절 표 전부. 첫 테스트는 T2 `expected_inspection()`과 `==`.
  - 도우미: `inject_on`·`traced`(contract 6.1). 끼우기는 **두 번째 문장**(`SELECT r.analysis_key`)에서 한다(spec 관찰 5).
  - 변조 입력은 `tmp_path` 파일에 별도 연결로 SQL을 써서 만든다. INTEGER 친화성 때문에 `'3'`은 변조가 아니다(spec 관찰 8) — 표의 값(`'abc'`·`-1`·`1.5`)을 쓴다.
  - `sqlite3.Error`는 이 함수에서 잡지 않는다(T4가 바꿈).
- 커밋: feat(tracking): read stopped outbox rows in one read-only snapshot
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 CLI는 명시한 outbox 하나만 읽어 JSON 하나를 쓰고 종료 코드로 거절한다
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_outbox_inspect_cli.py::test_cli_prints_the_report_and_changes_nothing, tests/test_outbox_inspect_cli.py::test_cli_output_is_deterministic, tests/test_outbox_inspect_cli.py::test_cli_limit_truncates, tests/test_outbox_inspect_cli.py::test_refusals_map_to_exit_codes, tests/test_outbox_inspect_cli.py::test_sqlite_errors_while_reading_are_unavailable, tests/test_outbox_inspect_cli.py::test_usage_errors_exit_64_without_opening, tests/test_outbox_inspect_cli.py::test_defaults_use_process_argv_and_stdout, tests/test_outbox_inspect_cli.py::test_cli_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_cli.py
- 메모:
  - contract 5절 `EXIT_CODES`·`main` 단계 1~4·`__main__`. 6.5절 표 전부. 모든 경우 stdout JSON 하나·stderr 빔(`capsys`).
  - 성공 테스트는 `block_network`, 빈 작업 폴더(`monkeypatch.chdir`), 다른 outbox를 가리키는 `SETLISTER_TRACKING_OUTBOX_PATH`·합성 `SETLISTER_TRACKING_SALT`를 둔 채 실행해 환경을 읽지 않음을 보인다.
  - 사용법 경우는 `open_outbox_read_only`를 부르면 실패하도록 monkeypatch해 "파일을 열기 전" 거절을 확인한다.
  - import 집합은 contract 1절과 `==`(최종). `pyproject.toml`·`src/` 다른 곳에 등록하지 않는다(활성화 없음).
- 커밋: feat(tracking): add the read-only stopped outbox inspection command
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 완료 뒤 (Claude)

- spec-verify: test-pipeline 백엔드 1~7, AC-1~4 ↔ 실행 목록, contract 1~5절 ↔ 코드, `c0c5cc4..HEAD`에서 "수정 파일이 아닌 것" `git diff --quiet`, 합성 서브프로세스 스모크(`python -m setlister.tracking.outbox_inspect`, 소켓 차단, 특수 경로, 빈 작업 폴더).
- 총괄 보고: FO-1(요청 단위 `requeue`) 설계 착수 가능 여부, FO-2는 106 C2 사용자 결정 대기, FO-5·FO-7은 총괄 공유 문서.
