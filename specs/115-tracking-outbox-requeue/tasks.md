# 115 태스크 (제안 — 승인 전 시작 금지)

이 스펙의 태스크는 T1~T5이다. 제품 파일은 새 모듈 `src/setlister/tracking/outbox_requeue.py` 하나만,
테스트는 `tests/outbox_requeue_fixtures.py`(새)와 `tests/test_outbox_requeue_{open,policy,backup,apply,cli}.py`(새, 모두 integration)만 바꾼다. 앞 태스크의 테스트 파일은 고치지 않는다(import 집합은 도우미 상수 하나만 바뀜 — contract 1절).
**115는 행 하나의 `stopped → pending`만 한다.** 삭제·`finalize`·스풀 수정·전송자·네트워크·앱 시작·활성화·운영 outbox 실행(G-Z6)은 범위 밖이다(spec FO-1~FO-7).

## 공통

- **시작 조건: 미충족.** spec.md "결정" D1~D12·K1~K8 총괄 승인이 먼저다(spec `status: Draft`). 승인 뒤 Claude가 contract 1절 단계별 import 표를 확정하고 `status: Planned`로 바꾼다.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·SQL은 [contract.md](contract.md) 2~6절에서 그대로 복사한다.
- 기준: `fd28878`(114 Done) 위 115 설계 커밋.
- **수정 파일이 아닌 것**: 새 파일 밖의 `src/setlister/tracking/*`(`outbox.py`·`outbox_inspect.py`·`sender.py`·`lifecycle.py` 포함), `src/setlister/pipeline/*`·`api/*`·`ingest/*`·`db/*`, `scripts/*`,
  기존 테스트·도우미(`tests/outbox_inspect_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_spool_outbox.py tests/test_tracking_upload_outbox.py tests/test_outbox_inspect_open.py tests/test_outbox_inspect_cli.py`를 고치지 않은 채 통과(114 역방향 import 검사가 새 모듈에도 걸린다 — K6).
- 테스트는 `tmp_path` 아래 합성 파일만. 실제 outbox·DB·`data/`·`.env`·네트워크·서브프로세스·`time.sleep` 없음. 잠금·끼우기는 같은 프로세스의 두 번째 연결과 monkeypatch로. 제품 엔진·`TrackingOutbox`는 시드·쌍둥이·반례에서만.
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
- 테스트: integration — tests/test_outbox_requeue_open.py::test_usage_errors_touch_nothing, tests/test_outbox_requeue_open.py::test_read_write_uri_escapes_the_path, tests/test_outbox_requeue_open.py::test_unavailable_outboxes_are_not_created, tests/test_outbox_requeue_open.py::test_aliased_outboxes_are_refused, tests/test_outbox_requeue_open.py::test_open_keeps_the_file_and_its_journal_mode, tests/test_outbox_requeue_open.py::test_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_open.py
- 메모: contract 2절 전부, 6.2 표. RED: 모듈 없음. 반복 인자는 값 비교 없이 거절(D2). `mode=rwc` 금지. 하드 링크 반례는 `os.link`(테스트만).
- 커밋: `feat(tracking): gate the outbox requeue arguments and path without creating files`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 스키마·자격 판정(읽기만)
- 담당: Codex
- AC: AC-2
- 테스트: integration — tests/test_outbox_requeue_policy.py::test_allowed_rows_return_their_guard, tests/test_outbox_requeue_policy.py::test_reason_identity_spool_matrix, tests/test_outbox_requeue_policy.py::test_unknown_and_missing_rows_are_refused, tests/test_outbox_requeue_policy.py::test_inconsistent_stored_values_are_refused, tests/test_outbox_requeue_policy.py::test_unsupported_schemas_are_refused, tests/test_outbox_requeue_policy.py::test_refusals_write_nothing
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_policy.py
- 메모: contract 3절, 6.3 표(42 조합 parametrize). 판정 순서 고정. 본문 열을 읽지 않음을 추적 콜백으로.
- 커밋: `feat(tracking): decide which stopped outbox rows are safe to requeue`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 WAL을 포함한 검증된 백업
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_outbox_requeue_backup.py::test_backup_includes_wal_commits_and_is_one_file, tests/test_outbox_requeue_backup.py::test_file_copy_counterexample_misses_wal, tests/test_outbox_requeue_backup.py::test_existing_names_are_never_overwritten, tests/test_outbox_requeue_backup.py::test_backup_errors_keep_the_outbox, tests/test_outbox_requeue_backup.py::test_incomplete_backups_fail_verification, tests/test_outbox_requeue_backup.py::test_link_failure_leaves_no_final_name, tests/test_outbox_requeue_backup.py::test_backup_name_carries_no_path
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_backup.py
- 메모: contract 4절 `backup_name`·`write_verified_backup`, 6.4 표. 쓰기 연결로 `backup`하지 않는다(spec 관찰 3 — 시험하지 않음, 끝나지 않음). 검증 연결은 `finally`로 닫는다(관찰 9).
- 커밋: `feat(tracking): write a verified SQLite backup before an outbox requeue`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 잠금 안 재확인과 조건부 requeue
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_outbox_requeue_apply.py::test_requeue_matches_the_tracking_outbox_twin, tests/test_outbox_requeue_apply.py::test_backup_keeps_the_stopped_row, tests/test_outbox_requeue_apply.py::test_changes_after_backup_are_stale, tests/test_outbox_requeue_apply.py::test_other_rows_may_change, tests/test_outbox_requeue_apply.py::test_busy_writer_and_blocked_commit_change_nothing, tests/test_outbox_requeue_apply.py::test_set_clause_matches_the_outbox_requeue
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_apply.py
- 메모: contract 4절 `apply_requeue`·`requeue_one`, 6.5 표. 잠금 구간은 5~8단계뿐(D6). delete 모드 커밋 잠김은 `probe_commit.py` 관찰대로 `ROLLBACK` 필요.
- 커밋: `feat(tracking): requeue one stopped outbox row under a guarded write`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 CLI·보고서·종료 코드
- 담당: Codex
- AC: AC-5 (AC-1 CLI 경로)
- 테스트: integration — tests/test_outbox_requeue_cli.py::test_cli_requeues_and_reports_without_paths, tests/test_outbox_requeue_cli.py::test_second_run_is_refused_without_a_new_backup, tests/test_outbox_requeue_cli.py::test_refusals_map_to_exit_codes, tests/test_outbox_requeue_cli.py::test_cli_ignores_the_tracking_environment, tests/test_outbox_requeue_cli.py::test_defaults_use_process_argv_stdout_and_clock, tests/test_outbox_requeue_cli.py::test_cli_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_requeue.py, tests/outbox_requeue_fixtures.py, tests/test_outbox_requeue_cli.py
- 메모: contract 5절, 6.6 표. `block_network`로 소켓 차단. 최종 import 23개.
- 커밋: `feat(tracking): add the offline single-row outbox requeue command`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 의존

- 선행: 114 Done(`fd28878`), 099 `requeue` 값(contract 5절)·`StopReason`·`RunIdentity`·`RowState`·`OUTBOX_SCHEMA_VERSION`, 104 `canonical_json`, 114 도우미(`seed_inspection_outbox` 등), 113 도우미(`fingerprint`·`block_network`·`SPECIAL_NAME`).
- 후속을 막는 것: 운영 실행은 G-Z6, 스풀 행·폐기는 106 C2·G-Z5, `create_unconfirmed` 복구는 FO-5.
