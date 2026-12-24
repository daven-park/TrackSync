# 119 태스크 (Planned — 2026-12-24 D1~D9 총괄 확정)

이 스펙의 태스크는 T1·T2·T3다. T1은 099 선택·송신 경로에 선택 키 필터 하나를 더한다(D9, 기본 동작 무변경). T2는 등록 모듈을 만들지만 CLI에 잇지 않는다(어디서도 import하지 않음). T3가 CLI `--register`로 잇는다.

## 공통

- **시작 조건**: T1 — 충족(D1~D9 총괄 확정, `status: Planned`, G-Z5(106 C2) 2026-12-24 결정: 보존·114/115 수동 재시도만 + 경로 분리). 추가 외부 선행 조건 없음. T2 — T1 커밋. T3 — T2 커밋.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~5절에서 그대로 복사한다.
- 기준: `c951896`(116 Done) 위 119 설계 커밋과 그 확정 커밋.
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크의 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것**: `src/setlister/tracking/*` 전부(예외: T1의 `outbox.py`·`sender.py` 선택 키워드만), `pipeline/analysis_snapshot.py`·`live_facts.py`·`live_tracking.py`, `ingest/*`·`api/*`·`db/*`·`segmentation/*`·`recognition/*`·`scripts/*`·`deploy/*`,
  기존 테스트·도우미(`tracking_upload_fixtures.py`·`tracking_spool_fixtures.py`·`analysis_snapshot_fixtures.py`·`tracking_artifact_fixtures.py`·`tracking_payload_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **113 보존(매 GREEN 뒤)**: `pytest --no-cov -q tests/test_backfill_plan.py tests/test_backfill_read_only.py tests/test_backfill_cli.py tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_sender.py tests/test_tracking_upload.py tests/test_outbox_requeue_apply.py` — T1·T2는 무수정 통과(T1은 `test_tracking_sender.py`에 테스트 하나 덧붙임만), T3는 `test_backfill_cli.py`의 import 집합 한 곳만 고친 채 통과.
- 테스트는 contract 5절대로 합성 값만: in-memory·`tmp_path` 파일 DB, `tmp_path` outbox 파일, `FakeClock`, `httpx.MockTransport` 가짜 MLflow(`ArtifactMlflow`). 실제 DB·outbox·`data/`·`.env`·네트워크·포트·서브프로세스·모델·`time.sleep` 없음. 송신기 스레드 없음.
- **C2 경계**: 새 코드에 폐기·자동 삭제·`finalize`·`stop`·`requeue`·Run 상태 변경 호출을 넣지 않는다(contract 1절 금지 호출, T2 `ast` 테스트). 멈춘 행은 보존만 한다. 소급 outbox를 쓰기로 열기 전에 앱 outbox·원본 DB 별칭(같은 경로·심볼릭·하드 링크)을 거절한다(contract 2.3절 1).
- **D9 경계**: 등록 한 번은 지정한 키 행만 잡는다(`drain(..., analysis_key=key)`). 099 변경은 선택 키워드 하나뿐이고 그 밖의 선택 기능을 더하지 않는다.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 설치·sync 없음.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-0 | T1 |
| AC-1 | T2 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |

## 태스크

### T1 099 선택 키 필터 — 지정한 분석 행만 잡아 보냄 (D9)
- 담당: Codex
- AC: AC-0
- 테스트: integration — tests/test_tracking_sender.py::test_drain_for_one_key_leaves_other_due_rows
- 수정 파일: src/setlister/tracking/outbox.py, src/setlister/tracking/sender.py, tests/test_tracking_sender.py
- 메모: contract 2.0절, 5.0 표. RED: `drain()`이 `analysis_key`를 받지 않아 `TypeError`. `claim_next`·`run_once`·`drain`에 키워드 `analysis_key: str | None = None` 하나씩만.
  `None`이면 기존 SQL·정렬·임대·재시도 그대로, 키를 주면 선택 조건에 `_RUNS.c.analysis_key == analysis_key` 하나만 더함. 키 형식 검사·새 예외·새 상수·로그 없음. 다른 메서드·`lifecycle.py` 무수정.
  `test_tracking_sender.py`는 테스트 하나 덧붙임만(기존 테스트·도우미 무수정, 기존 `setup` 재사용). 113 보존 목록 + 기존 호출처 테스트(`tests/test_tracking_lifecycle.py`·`test_tracking_recorder.py`·`test_tracking_spool_outbox.py`·`test_tracking_upload_outbox.py`·`test_live_tracking_upload.py`·`test_outbox_inspect*.py`·`test_outbox_requeue*.py`) 무수정 통과 — `lifecycle`은 `run_once()`를 인자 없이 부르고 그 테스트의 `run_once` 대체 함수도 인자가 없으므로 그대로 맞는다.
- 커밋: `feat(tracking): let the outbox sender drain a single analysis key`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 소급 계획 하나를 전용 outbox로 등록하고 업로더 단 송신기로 보냄 (CLI 미연결)
- 담당: Codex
- AC: AC-1, AC-2, AC-3, AC-4
- 테스트: integration — tests/test_backfill_register.py::test_register_uploads_the_backfill_run_once, tests/test_backfill_register.py::test_register_sends_only_the_named_analysis, tests/test_backfill_register.py::test_second_registration_is_a_duplicate_without_network, tests/test_backfill_register.py::test_changed_facts_keep_the_first_record, tests/test_backfill_register.py::test_stopped_rows_are_kept_and_retried_only_by_requeue, tests/test_backfill_register.py::test_live_row_refuses_without_writing, tests/test_backfill_register.py::test_existing_remote_run_is_reported_not_joined, tests/test_backfill_register.py::test_unready_artifacts_are_refused_before_writing, tests/test_backfill_register.py::test_unreachable_tracking_writes_nothing, tests/test_backfill_register.py::test_unusable_outbox_paths_are_refused, tests/test_backfill_register.py::test_backfill_outbox_aliases_are_refused_before_writing, tests/test_backfill_register.py::test_registration_report_carries_no_private_values, tests/test_backfill_register.py::test_refusal_reasons_render_like_113, tests/test_backfill_register.py::test_register_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/backfill_register.py, src/setlister/pipeline/backfill_plan.py, tests/backfill_fixtures.py, tests/test_backfill_register.py
- 메모: contract 1절(import·금지 호출·의존 방향)·2절·3절, 5.1·5.2 표. RED: 모듈 없음(`ModuleNotFoundError`). `backfill_plan.py`는 `BackfillRefusal` 멤버 넷 덧붙임만(다른 줄 무수정).
  `register_backfill`은 113 `backfill_plan`을 그대로 부르고 `OutboxRecorder`를 쓰지 않는다. 앱 outbox는 114 `open_outbox_read_only`로만 연다. 송신기는 늘 `upload_artifacts=SpoolArtifactUploader(...)`이고 `drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=analysis_key)`(T1 키워드).
  경로 분리(contract 2.3절 1)는 `make_outbox_engine`보다 먼저, 한 `if` 식으로. 링크 테스트의 심볼릭 경우는 권한 없으면 그 경우만 skip(하드 링크 경우가 같은 줄을 덮음).
  도우미 상수 `REGISTER_IMPORTERS = set()`(T2 시점 `src/`에 importer 없음). 113 보존 목록 무수정 통과.
- 커밋: `feat(tracking): register one backfilled analysis through a dedicated outbox with artifact uploads`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 CLI `--register --outbox` 연결과 종료 코드
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_backfill_register_cli.py::test_register_cli_prints_the_registration_and_keeps_the_app_db, tests/test_backfill_register_cli.py::test_register_cli_exit_codes, tests/test_backfill_register_cli.py::test_register_usage_errors_touch_nothing, tests/test_backfill_register_cli.py::test_dry_run_is_unchanged_and_builds_no_client, tests/test_backfill_register_cli.py::test_register_default_transport_is_never_used_before_refusal, tests/test_backfill_cli.py::test_cli_module_imports_and_dependency_direction, tests/test_backfill_register.py::test_register_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/backfill.py, tests/backfill_fixtures.py, tests/test_backfill_register_cli.py, tests/test_backfill_cli.py
- 메모: contract 4절, 5.3 표. `register_backfill`에 `source_database=Path(database)`를 넘긴다. RED: `--register`가 `usage`(64)로 끝나 첫 테스트 실패. `backfill.py` import는 4절 여섯 이름만 늘고 `main`에 키워드 `transport` 하나.
  dry-run 경로는 113 바이트 그대로이고 HTTP 클라이언트를 만들지 않는다. `test_backfill_cli.py`는 import 기대 집합에 여섯 이름 추가만, `backfill_fixtures.py`는 `REGISTER_IMPORTERS = {"src/setlister/pipeline/backfill.py"}` 한 줄만(T2 테스트 파일 무수정).
  113 보존 목록 통과(위 한 곳 제외 무수정).
- 커밋: `feat(tracking): add an explicit --register mode to the backfill command`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 검증 (spec-verify, 범위 한정)

- 백엔드 VERIFY 한 번(위 명령) + 세 태스크 `테스트:` 이름이 `--junitxml` 실행 목록에 모두 있고 통과.
- 범위: `c951896..HEAD`의 119 밖 변경 0건(`tracking/*`는 T1의 `outbox.py`·`sender.py` 선택 키워드 diff만 허용·`ingest`·`api`·`db`·`scripts`·`deploy`·`docs/`·`specs/README.md`·`pyproject.toml`·`uv.lock` `git diff --quiet`).
- 대조: contract 1절 import·금지 호출, 2.0절 099 diff(키워드 하나·기본 SQL 무변경), 2.3절 1~9 순서, 4절 종료 코드표, D1~D9 — 코드와 문자 그대로.
- 하지 않는 것: Dev·실제 MLflow·실제 DB·분석 ID 1 대조(총괄 관문 G-Z6·106 C4), E2E·프론트엔드(UI 없음), 설치·네트워크.
