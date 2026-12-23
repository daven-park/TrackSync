# 115 태스크 (확정 — 2026-12-23 총괄 승인, T1부터)

이 스펙의 태스크는 T1~T5이다. 제품 파일은 새 모듈 `src/setlister/tracking/outbox_requeue.py` 하나만,
테스트는 `tests/outbox_requeue_fixtures.py`(새)와 `tests/test_outbox_requeue_{open,policy,backup,apply,cli}.py`(새, 모두 integration)만 바꾼다. 앞 태스크의 테스트 파일은 고치지 않는다(import 집합은 도우미 상수 `REQUEUE_MODULE_IMPORTS` 하나만 바뀜 — contract 1절 단계별 표·검사 방식).
**115는 행 하나의 `stopped → pending`만 한다.** 삭제·`finalize`·스풀 수정·전송자·네트워크·앱 시작·활성화·운영 outbox 실행(G-Z6)은 범위 밖이다(spec FO-1~FO-7).

## 공통

- **시작 조건: 충족(2026-12-23).** D1~D12·K1~K8 총괄 승인(K8은 스풀 없는 허용 `permanent` requeue만, 106 C2 결정 아님), spec 관찰 11~15 probe·명확화 E1~E8 반영, contract 1절 단계별 import 표 확정, spec `status: Planned`. T1부터 하나씩.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·SQL은 [contract.md](contract.md) 2~6절에서 그대로 복사한다.
- 기준: `fd28878`(114 Done) 위 115 설계 커밋들(`372eca9`·`d2d6600`·이 Planned 커밋).
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크의 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다 — 모든 태스크가 `src/setlister/tracking/outbox_requeue.py`·`tests/outbox_requeue_fixtures.py`·그 태스크의 새 테스트 파일 하나, 셋뿐이다.
  114 파일(`outbox_inspect.py`·`tests/outbox_inspect_fixtures.py`·`tests/test_outbox_inspect_*.py`)은 어느 태스크의 줄에도 없다(import만). 새 모듈은 `outbox_inspect`를 import하지 않고, 이름에 `outbox_inspect`를 담은 import도 없다 — 114 T1·T4의 `src/` 역방향 검사가 그대로 통과해야 한다(K6).
- **수정 파일이 아닌 것**: 새 파일 밖의 `src/setlister/tracking/*`(`outbox.py`·`outbox_inspect.py`·`sender.py`·`lifecycle.py` 포함), `src/setlister/pipeline/*`·`api/*`·`ingest/*`·`db/*`, `scripts/*`,
  기존 테스트·도우미(`tests/outbox_inspect_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_spool_outbox.py tests/test_tracking_upload_outbox.py tests/test_outbox_inspect_open.py tests/test_outbox_inspect_cli.py`를 고치지 않은 채 통과(114 역방향 import 검사가 새 모듈에도 걸린다 — K6).
- 테스트는 `tmp_path` 아래 합성 파일만. 실제 outbox·DB·`data/`·`.env`·네트워크·서브프로세스·`time.sleep` 없음. 잠금·끼우기는 같은 프로세스의 두 번째 연결과 monkeypatch로.
  잠금 시한 테스트(T1·T3)는 도우미 `hold_exclusive(release_after=10.0)`의 `threading.Timer`가 잠금을 스스로 풀어, 잘못된 구현도 멈추지 않고 실패한다(contract 6.1). 테스트 하나가 6초를 넘으면 그것이 결함이다. 제품 엔진·`TrackingOutbox`는 시드·쌍둥이·반례에서만.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 설치·sync 없음.
  Windows에서 만들 수 없는 심볼릭 링크 테스트는 `pytest.skip`이고, 그 분기를 제품 코드 쪽에 두지 않는다(링크 검사는 `is_symlink()` 한 줄 — 커버리지는 monkeypatch로).
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 (T5에서 CLI로 다시) |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 인자·경로 관문과 만들지 않는 쓰기 연결
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_outbox_requeue_open.py::test_usage_errors_touch_nothing, tests/test_outbox_requeue_open.py::test_read_write_uri_escapes_the_path, tests/test_outbox_requeue_open.py::test_unavailable_outboxes_are_not_created, tests/test_outbox_requeue_open.py::test_aliased_outboxes_are_refused, tests/test_outbox_requeue_open.py::test_open_keeps_the_file_and_its_journal_mode, tests/test_outbox_requeue_open.py::test_locked_outbox_open_is_bounded, tests/test_outbox_requeue_open.py::test_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_open.py
- 메모: contract 2절 전부, 6.2 표. RED: 모듈 없음. 반복 인자는 값 비교 없이 거절(D2). `mode=rwc` 금지. 하드 링크 반례는 `os.link`(테스트만).
  도우미는 6.1의 `requeue_outbox`·`delete_mode_outbox`·`hold_exclusive`·`REQUEUE_MODULE_IMPORTS`(contract 1절 **T1 행 12개**)·`requeue_module_imports()`를 만든다. import 단언은 상수 비교뿐(문자 집합을 테스트에 적지 않음). 잠금 아래 열기는 E2대로 `OUTBOX_UNAVAILABLE`.
- 커밋: `feat(tracking): gate the outbox requeue arguments and path without creating files`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`67c642a`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_requeue_open.py` 29 passed·1 skipped(`--no-cov`, 가장 긴 테스트 3.31초) + 기존 보존 목록 174 passed, 변경 세 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range f0cc281..67c642a` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로), `fd28878..HEAD`에서 이 셋과 115 스펙 폴더 밖 변경 0건, 트레일러 `Task: 115-T1`·`Co-Authored-By: Codex`. RED(`ImportError`) → GREEN 29 passed·1 skipped → 회귀 174 passed → 전체 VERIFY 2560 passed·100%(TOTAL 8183문·1828분기, `outbox_requeue.py` 82문·16분기)·mypy 118 files·훅 5개 통과는 Codex 원문 로그(`.agent-reports/115-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 2절 — `REQUEUE_BUSY_TIMEOUT_SECONDS = 2.0`·`ANALYSIS_KEY_PATTERN`·`RequeueRefusal` 13값·`RequeueRefused(reason, *, backup_name=None)` 문자 그대로. 파서는 `error`가 `USAGE`를 던지는 하위 클래스, `add_help=False`·`allow_abbrev=False`, `--outbox`·`--key` `append`·`--confirm` `count`, 목록 길이·`confirm != 1`을 값 비교 없이 거절(D2), 빈 값·`sqlite:`·`file:`·`://` 거절, 키는 `AfterValidator`의 `fullmatch`(`RequeueArgs` frozen·forbid·strict). URI는 114 `outbox_read_only_uri`와 같은 줄에 `?mode=rw`만(`rwc` 없음). `check_outbox_path`는 `is_symlink()` → `resolve(strict=True)`·`is_file()` → `st_nlink != 1`, `OSError`·`ValueError` → `OUTBOX_UNAVAILABLE`(`from None`). 열기는 `connect(uri=True, isolation_level=None, timeout=2.0)` → `synchronous=FULL` → `sqlite_master` count, 실패 시 닫고 거절, `journal_mode`·`foreign_keys`·`busy_timeout` PRAGMA 없음. import는 도우미 상수(T1 행 12개 문자 그대로)와 비교만, 12개 모두 쓰임, 금지 이름 원문 없음, `src/` 역방향 import 0건, `pyproject.toml`에 없음.
    6.1절 도우미(T1 몫): `requeue_outbox`(114 시드 + 제품 API로 `RESOLVED_KEY` `stopped/permanent/resolved`, 닫힌 WAL·보조 파일 없음 `assert`), `delete_mode_outbox`(헤더 18·19 `[1, 1]` `assert`), `hold_exclusive`(`Timer` 자가 해제, `cancel`·`join`·`rollback`·`close`), 다시 내보내기. 6.2절 표 전부가 테스트에 있다: 사용법 21개 입력(같은 값·대소문자만 다른 값 반복 포함)에서 `check_outbox_path`·`open_outbox_read_write`가 불리지 않고 폴더 빈 채, URI 문자열, 없는 경로·폴더·DB 아닌 파일·NUL 경로 거절과 지문 같음, 하드 링크(`os.link`, 실물)·모의 심볼릭 링크 거절, WAL·delete 두 모드 열기 뒤 본 파일 sha256·헤더 바이트 그대로, delete 모드 `BEGIN EXCLUSIVE` 아래 열기 `OUTBOX_UNAVAILABLE` 3.3초(< 6초).
    탐침(저장소 밖 스크립트, 제품 미수정, 임시 폴더 합성 파일만): (1) 없는 경로를 `check_outbox_path` 없이 바로 열어도 `OUTBOX_UNAVAILABLE`이고 파일이 생기지 않음 — `mode=rwc`로 바꾸면 테스트의 `pytest.raises(…open_outbox_read_write(missing))`가 깨지므로 URI 문자열 밖에서도 고정됨. (2) `--outbox=x` 형식은 통과(계약상 허용), 남는 위치 인자·`--`·`-c`·`-x` 값은 `USAGE`. (3) `RequeueArgs`에 문자열 `outbox`는 strict라 `ValidationError`(파서는 `Path`로 넘김). (4) 0 B 파일은 열린다 — 거절은 T2 `UNSUPPORTED_SCHEMA`(`user_version` 0) 몫, 크기 그대로.
  - 관찰(결함 아님): 1) 심볼릭 링크 실물 테스트의 skip 이유는 `OSError` `WinError 1314`(이 계정에 심볼릭 링크 생성 권한 없음, 개발자 모드 꺼짐) — 권한·시스템 설정은 바꾸지 않았다. 링크 거절 분기는 `Path.is_symlink` monkeypatch(`simulated`)로 커버되고 제품 쪽 분기는 한 줄뿐이다. 남는 한계: 실제 링크에서 `is_symlink()`가 참이 되는지는 POSIX·권한 있는 Windows에서만 확인되고, Windows 디렉터리 정션·기타 재분석 지점은 `is_symlink()`가 거짓이라 이 검사가 잡지 않는다(파일 대상 정션은 없음). 2) `outbox_read_write_uri`는 상대 경로를 루트 기준(`file:/box.db`)으로 만든다 — 114와 같은 규칙이고 `open_outbox_read_write`는 `check_outbox_path`의 절대 경로만 받으므로(4절 1단계) 문제 아님. 3) `hold_exclusive`의 `Timer`가 다른 스레드에서 같은 연결을 `rollback`하는 것은 `check_same_thread=False` 테스트 전용 장치이고 정상 경로에서는 `cancel` 뒤 주 스레드가 푼다. T2 착수 조건 충족.

### T2 스키마·자격 판정(읽기만)
- 담당: Codex
- AC: AC-2
- 테스트: integration — tests/test_outbox_requeue_policy.py::test_allowed_rows_return_their_guard, tests/test_outbox_requeue_policy.py::test_reason_identity_spool_matrix, tests/test_outbox_requeue_policy.py::test_unknown_and_missing_rows_are_refused, tests/test_outbox_requeue_policy.py::test_inconsistent_stored_values_are_refused, tests/test_outbox_requeue_policy.py::test_unsupported_schemas_are_refused, tests/test_outbox_requeue_policy.py::test_refusals_write_nothing
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_policy.py
- 메모: contract 3절, 6.3 표(42 조합 parametrize). 판정 순서 고정. 본문 열을 읽지 않음을 추적 콜백으로. 열거 필드는 `StopReason(...)`·`RunIdentity(...)`로 바꿔 넣음(E8).
  도우미 `REQUEUE_MODULE_IMPORTS`를 contract 1절 **T2 행 19개**로 바꾼다(`test_outbox_requeue_open.py`는 고치지 않음 — 그 테스트가 상수와 비교하므로 그대로 통과해야 함).
- 커밋: `feat(tracking): decide which stopped outbox rows are safe to requeue`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`8066f25`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_requeue_policy.py` 62 passed(42 조합 포함) + `test_outbox_requeue_open.py` 29 passed·1 skipped(`--no-cov`, 가장 긴 정책 테스트 0.24초) + 기존 보존 목록 174 passed, 변경 세 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range a22f2f3..8066f25` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로), `fd28878..HEAD`에서 이 셋·`test_outbox_requeue_open.py`·115 스펙 폴더 밖 변경 0건, 트레일러 `Task: 115-T2`·`Co-Authored-By: Codex`. RED(`ImportError` 수집 오류) → GREEN 62 passed → 회귀 174 passed → 전체 VERIFY 2622 passed·1 skipped·100%(TOTAL 8229문·1846분기, `outbox_requeue.py` 128문·34분기)·mypy 118 files·첫 `format --check` 실패(도우미 한 파일) 뒤 포맷·재검 통과·훅 5개 통과는 Codex 원문 로그(`.agent-reports/115-T2-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 3절 — `REQUEUE_SCHEMA_VERSION = OUTBOX_SCHEMA_VERSION`(2)·`REQUIRED_COLUMNS` 세 표 열 집합·`REQUEUE_ALLOWED_REASONS`·`REQUEUE_ALLOWED_IDENTITIES`·`RowGuard`·`TableCounts`(frozen·forbid·strict, `NonNegativeInt = Annotated[StrictInt, Field(ge=0)]`)·시그니처 문자 그대로. 순서는 `user_version` → 표마다 `table_info` 포함 검사 → 2단계 SQL 문자 그대로(본문 열 없음) → `NOT_FOUND` → `NOT_STOPPED` → 이유 → 식별 → 스풀 → `run_id` 일치 → `RowGuard`(열거는 `StopReason(...)`·`RunIdentity(...)`, `ValidationError` → `INVALID_STORED_DATA` `from None`) → 5단계 행 수. `BEGIN`·`sqlite3.Error` 처리 없음(호출자 몫). import는 `ast` 19개 == 도우미 상수(T2 행 문자 그대로), 모두 쓰임, `test_outbox_requeue_open.py` 안 고침.
    6.3절 표 전부가 테스트에 있다: 허용 두 행의 `RowGuard`·`TableCounts`(실제 시드 값 `RESOLVED_KEY` attempts 1·updated 2103, `UPLOAD_KEY` 48·3000, 세 표 7·2·2를 직접 읽어 일치 확인)와 열거 필드 strict 거절, 42 조합(7 이유 × 3 식별 × 스풀, `run_id`는 식별에 맞춤 — 허용 4개만 통과, 나머지는 첫 이유), `NULL`·`future_reason`·`odd`, `PENDING_KEY`·`FINALIZED_KEY`·`paused`·없는 키, `run_id` 불일치 양쪽·`attempts` `'abc'`·`-1`·`updated_ms` `1.5`(+`create_attempts` `-1`), `user_version` 1·3·스풀 표 삭제·`lease_until_ms` 열 없음. 모든 호출이 `observed_read` 안: 트랜잭션 유지·`total_changes == 0`·지문 같음·`tracking-outbox-requeue-*` 없음·추적 SQL에 `update `·본문 열 6개·`select *` 없음. 순서 교차는 `LIVE_KEY`(스풀 + `run_id NULL` + `attempts -1` → `SPOOL_PRESENT`)와 42 조합이 고정한다.
    탐침(저장소 밖 스크립트, 제품 미수정, 임시 폴더 합성 파일만): (1) 시드 7행 그대로 판정 — `LIVE_KEY` `SPOOL_PRESENT`, `BACKFILL_KEY`·`ODD_KEY` `REASON_NOT_ALLOWED`(`ODD_KEY`는 이유가 식별보다 먼저), `PENDING_KEY`·`FINALIZED_KEY` `NOT_STOPPED`. (2) 스키마 검사가 행 조회보다 먼저(`user_version` 1 + 없는 키 → `UNSUPPORTED_SCHEMA`), runs·events 표 삭제도 `UNSUPPORTED_SCHEMA`. (3) BLOB `'permanent'` → `REASON_NOT_ALLOWED`, `'STOPPED'` → `NOT_STOPPED`, 키 인자 형식 오류는 `NOT_FOUND`(인자 검사는 T1 파서 몫). (4) 변이 8개를 메모리에서 함수만 바꿔(pytest 플러그인 `exec`) 정책 테스트를 돌림 — 스풀·`run_id` 순서 교환, 스풀 검사 제거, `user_version` `<`, 열 포함 검사 약화, 식별을 `create_unconfirmed`만 거절, `StopReason(...)` 생략, SELECT에 `last_error` 추가, `run_id` 일치를 한쪽만 — 모두 1~58개 실패로 잡힘.
  - 관찰(결함 아님): 1) contract 6.1은 `stopped_variant`를 도우미에 둔다고 하지만 이 커밋은 정책 테스트 파일 안에 같은 시그니처로 정의했다. Codex는 1절 "T2·T5는 도우미 상수만 바꾸고"를 근거로 들었다 — 그 문장은 import 검사 방식만을 말하고 6.1은 "T2~T5(덧붙임)"이라 두 문장이 어긋나 보인다. `stopped_variant`는 6.3에서만 쓰이므로 결과에 영향 없음. **T3·T4는 6.1 도우미(`dump_tables`·`twin_requeue`·`hold_write_lock`·`hold_shared_read`·`after_backup`)를 `tests/outbox_requeue_fixtures.py`에 덧붙여야 하므로**, 넘길 때 "1절 문장은 import 상수 한정, 6.1 도우미 추가는 허용"을 명시한다. 2) `attempts=2.0`은 INTEGER 친화성으로 정수 2로 저장되어 통과한다 — 저장 값이 실제로 정수이므로 계약 위반 아님(`1.5`는 REAL로 남아 거절). 3) 빈 문자열 `run_id`는 `IS NOT NULL`이라 있음으로 본다 — 계약 2단계 문장 그대로. T3 착수 조건 충족.

### T3 WAL을 포함한 검증된 백업
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_outbox_requeue_backup.py::test_backup_includes_wal_commits_and_is_one_file, tests/test_outbox_requeue_backup.py::test_file_copy_counterexample_misses_wal, tests/test_outbox_requeue_backup.py::test_existing_names_are_never_overwritten, tests/test_outbox_requeue_backup.py::test_backup_errors_keep_the_outbox, tests/test_outbox_requeue_backup.py::test_incomplete_backups_fail_verification, tests/test_outbox_requeue_backup.py::test_link_failure_leaves_no_final_name, tests/test_outbox_requeue_backup.py::test_backup_name_carries_no_path, tests/test_outbox_requeue_backup.py::test_stale_sidecars_are_removed_by_sqlite_counterexample, tests/test_outbox_requeue_backup.py::test_locked_source_fails_closed_in_bounded_time, tests/test_outbox_requeue_backup.py::test_stop_on_busy_statuses, tests/test_outbox_requeue_backup.py::test_backup_is_owner_only_on_posix
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_backup.py
- 메모: contract 4절 `BACKUP_FILE_MODE`·`BACKUP_SIDECAR_SUFFIXES`·`backup_name`·`stop_on_busy`·`write_verified_backup`, 6.4 표. 쓰기 연결로 `backup`하지 않는다(spec 관찰 3 — 시험하지 않음, 끝나지 않음). 검증 연결은 `finally`로 닫는다(관찰 9).
  `backup`은 반드시 `progress=stop_on_busy`(E1, 관찰 11 — 콜백 없는 백업은 잠금에서 끝나지 않음). `.partial`은 `touch(mode=BACKUP_FILE_MODE, exist_ok=False)`(E3). 미리 있는 이름은 건드리지 않음(E5). import 집합 변경 없음(19개) — 새 이름이 필요하면 멈추고 보고.
- 커밋: `feat(tracking): write a verified SQLite backup before an outbox requeue`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7f5dd71`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_requeue_backup.py` 24 passed·1 skipped(POSIX 권한) + `test_module_imports_and_dependency_direction` 통과(`--no-cov`, 가장 긴 테스트 잠금 시한 3.40초 < 6초), 변경 두 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range a4a39c1..7f5dd71` rc=0, 커밋 변경 파일 2개(`outbox_requeue.py`·`test_outbox_requeue_backup.py`, 도우미 안 바뀜), `fd28878..HEAD`에서 태스크 파일·115 스펙 폴더 밖 변경 0건, 트레일러 `Task: 115-T3`·`Co-Authored-By: Codex`. RED(`ImportError` 수집 오류) → GREEN 23 → 경합 테스트 추가 뒤 24 passed·1 skipped → 회귀 174 passed → 전체 VERIFY 2646 passed·2 skipped·100%(TOTAL 8279문·1862분기, `outbox_requeue.py` 178문·50분기)·mypy 118 files·ruff·format 846 files·훅 5개 통과는 Codex 원문 로그(`.agent-reports/115-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 — `BACKUP_FILE_MODE = 0o600`·`BACKUP_SIDECAR_SUFFIXES`·`backup_name`·`stop_on_busy`(BUSY·LOCKED만 `OperationalError("backup source is busy")`)·`write_verified_backup` 시그니처 문자 그대로. 1단계 8개 이름 `exists() or is_symlink()` → `BACKUP_FAILED`(`backup_name=None`), 2단계 `touch(mode=0o600, exist_ok=False)`의 `OSError`도 `None`(사전 검사 뒤 경합 테스트로 고정, 미리 있던 바이트 보존). 3단계 원본은 별도 `mode=ro` 연결(`timeout=REQUEUE_BUSY_TIMEOUT_SECONDS`), 대상은 `outbox_read_write_uri(partial)`(`rw`, `rwc` 없음), `backup(dst, progress=stop_on_busy)`(테스트가 `progress is stop_on_busy` 단언, `sleep`·`pages` 없음), `journal_mode=DELETE` 결과 확인, 두 연결 `finally` 닫기. 4단계 `mode=ro` 검증 연결에서 `integrity_check == [("ok",)]`·`journal_mode == ("delete",)`·`BEGIN`/`ROLLBACK` 안 `read_requeue_guard == (guard, counts)`, `finally` 닫기. 5단계 `hardlink_to` → `.partial` 해제, 이후 `OSError`·`sqlite3.Error`·`RequeueRefused` → `BACKUP_FAILED`(`backup_name=partial.name`, `.partial` 보존). 쓰기 연결에서 `backup` 없음, 미리 있던 이름을 지우거나 덮어쓰는 코드 없음(E5), 플랫폼 분기·`chmod`·`os` 없음(E3), import 19개 그대로(도우미 상수 불변, 새 이름 없음).
    6.4절 표 전부가 테스트에 있다: `wal_autocheckpoint=0` 쓰는 연결이 열린 채(`BEGIN IMMEDIATE` 유지) `-wal`에만 있는 `updated_ms=8000`이 백업에 담김·단일 파일(`glob`)·`ok`·`delete`·guard·행 수, `shutil.copyfile` 반례는 옛 값, 8개 이름 × `b"stale"` parametrize(폴더 전체 `fingerprint`로 새 이름 0개·outbox 그대로), `.partial` 옆 `-wal`·`-journal`이 SQLite에 지워지는 반례, `hold_exclusive(10.0)` 아래 `.partial` 이름으로 시한 안 거절·최종 이름 없음·outbox 바이트 같음, `stop_on_busy` 네 상태, `backup` 실패 monkeypatch, 검증 실패 6종(자름·행 수·`integrity`·`journal_mode` 조회·`journal_mode=DELETE` 전환·`user_version`), `hardlink_to` 실패, 이름에 경로·`SECRET` 없음. 원본 경로는 `SPECIAL_NAME`(`#`·`&mode=rw`·`%25`·한글)이라 `as_uri()` 이스케이프도 WAL 테스트가 덮는다.
  - 관찰(결함 아님): 1) 원본·검증 URI는 114 도우미 대신 `Path.as_uri() + "?mode=ro"`로 만든다 — import 19개 제약 안이고 특수 이름에서 통과하지만, 상대 경로면 `ValueError`(잡히지 않음)다. 호출자는 4절 1단계 `check_outbox_path`의 절대 경로만 넘기므로(T4 `requeue_one`) 문제 아님. 2) `hardlink_to` 성공 뒤 `partial.unlink()`가 실패하면 최종 이름이 남은 채 `BACKUP_FAILED`(`.partial` 이름)로 거절된다 — 계약이 정하지 않은 경우이고 outbox는 바뀌지 않으며 남는 파일은 검증을 통과한 백업이다. 3) POSIX 권한 테스트는 이 Windows에서 skip — 권한 비트 확인은 POSIX에서만. 4) 태스크 `테스트:` 줄 11개 밖에 `test_partial_created_after_preflight_is_preserved`가 더 있다(2단계 경합 보강, 범위 안 파일). T4 착수 조건 충족 — T4에는 6.1 도우미(`dump_tables`·`twin_requeue`·`hold_write_lock`·`hold_shared_read`·`after_backup`)를 `tests/outbox_requeue_fixtures.py`에 덧붙여도 된다고 명시해 넘긴다.

### T4 잠금 안 재확인과 조건부 requeue
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_outbox_requeue_apply.py::test_requeue_matches_the_tracking_outbox_twin, tests/test_outbox_requeue_apply.py::test_backup_keeps_the_stopped_row, tests/test_outbox_requeue_apply.py::test_changes_after_backup_are_stale, tests/test_outbox_requeue_apply.py::test_other_rows_may_change, tests/test_outbox_requeue_apply.py::test_busy_writer_and_blocked_commit_change_nothing, tests/test_outbox_requeue_apply.py::test_set_clause_matches_the_outbox_requeue, tests/test_outbox_requeue_apply.py::test_commit_outcome_and_close_in_finally
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_apply.py
- 메모: contract 4절 `apply_requeue`·`requeue_one`, 6.5 표. 잠금 구간은 5~8단계뿐(D6). delete 모드 커밋 잠김은 `probe_commit.py`·관찰 15대로 `ROLLBACK` 필요.
  커밋 뒤 결과는 E6 모양(`try`/`except sqlite3.Error`/`finally: db.close()`) 그대로 — `COMMIT` 뒤 거절을 만들지 않는다. import 집합 변경 없음(19개).
- 커밋: `feat(tracking): requeue one stopped outbox row under a guarded write`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 CLI·보고서·종료 코드
- 담당: Codex
- AC: AC-5 (AC-1 CLI 경로)
- 테스트: integration — tests/test_outbox_requeue_cli.py::test_cli_requeues_and_reports_without_paths, tests/test_outbox_requeue_cli.py::test_second_run_is_refused_without_a_new_backup, tests/test_outbox_requeue_cli.py::test_refusals_map_to_exit_codes, tests/test_outbox_requeue_cli.py::test_cli_ignores_the_tracking_environment, tests/test_outbox_requeue_cli.py::test_defaults_use_process_argv_stdout_and_clock, tests/test_outbox_requeue_cli.py::test_cli_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_cli.py
- 메모: contract 5절, 6.6 표. `block_network`로 소켓 차단. 도우미 `REQUEUE_MODULE_IMPORTS`를 contract 1절 **최종 24개**로 바꾸고 이 태스크 테스트만 `len == 24`를 더 본다. 앞 태스크 테스트 파일 넷은 고치지 않는다.
- 커밋: `feat(tracking): add the offline single-row outbox requeue command`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 의존

- 선행: 114 Done(`fd28878`), 099 `requeue` 값(contract 5절)·`StopReason`·`RunIdentity`·`RowState`·`OUTBOX_SCHEMA_VERSION`, 104 `canonical_json`, 114 도우미(`seed_inspection_outbox` 등), 113 도우미(`fingerprint`·`block_network`·`SPECIAL_NAME`).
- 후속을 막는 것: 운영 실행은 G-Z6, 스풀 행·폐기는 106 C2·G-Z5, `create_unconfirmed` 복구는 FO-5.
