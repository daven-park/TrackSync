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
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 스키마·자격 판정(읽기만)
- 담당: Codex
- AC: AC-2
- 테스트: integration — tests/test_outbox_requeue_policy.py::test_allowed_rows_return_their_guard, tests/test_outbox_requeue_policy.py::test_reason_identity_spool_matrix, tests/test_outbox_requeue_policy.py::test_unknown_and_missing_rows_are_refused, tests/test_outbox_requeue_policy.py::test_inconsistent_stored_values_are_refused, tests/test_outbox_requeue_policy.py::test_unsupported_schemas_are_refused, tests/test_outbox_requeue_policy.py::test_refusals_write_nothing
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_policy.py
- 메모: contract 3절, 6.3 표(42 조합 parametrize). 판정 순서 고정. 본문 열을 읽지 않음을 추적 콜백으로. 열거 필드는 `StopReason(...)`·`RunIdentity(...)`로 바꿔 넣음(E8).
  도우미 `REQUEUE_MODULE_IMPORTS`를 contract 1절 **T2 행 19개**로 바꾼다(`test_outbox_requeue_open.py`는 고치지 않음 — 그 테스트가 상수와 비교하므로 그대로 통과해야 함).
- 커밋: `feat(tracking): decide which stopped outbox rows are safe to requeue`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 WAL을 포함한 검증된 백업
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_outbox_requeue_backup.py::test_backup_includes_wal_commits_and_is_one_file, tests/test_outbox_requeue_backup.py::test_file_copy_counterexample_misses_wal, tests/test_outbox_requeue_backup.py::test_existing_names_are_never_overwritten, tests/test_outbox_requeue_backup.py::test_backup_errors_keep_the_outbox, tests/test_outbox_requeue_backup.py::test_incomplete_backups_fail_verification, tests/test_outbox_requeue_backup.py::test_link_failure_leaves_no_final_name, tests/test_outbox_requeue_backup.py::test_backup_name_carries_no_path, tests/test_outbox_requeue_backup.py::test_stale_sidecars_are_removed_by_sqlite_counterexample, tests/test_outbox_requeue_backup.py::test_locked_source_fails_closed_in_bounded_time, tests/test_outbox_requeue_backup.py::test_stop_on_busy_statuses, tests/test_outbox_requeue_backup.py::test_backup_is_owner_only_on_posix
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_backup.py
- 메모: contract 4절 `BACKUP_FILE_MODE`·`BACKUP_SIDECAR_SUFFIXES`·`backup_name`·`stop_on_busy`·`write_verified_backup`, 6.4 표. 쓰기 연결로 `backup`하지 않는다(spec 관찰 3 — 시험하지 않음, 끝나지 않음). 검증 연결은 `finally`로 닫는다(관찰 9).
  `backup`은 반드시 `progress=stop_on_busy`(E1, 관찰 11 — 콜백 없는 백업은 잠금에서 끝나지 않음). `.partial`은 `touch(mode=BACKUP_FILE_MODE, exist_ok=False)`(E3). 미리 있는 이름은 건드리지 않음(E5). import 집합 변경 없음(19개) — 새 이름이 필요하면 멈추고 보고.
- 커밋: `feat(tracking): write a verified SQLite backup before an outbox requeue`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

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
