# 119 태스크 (Planned — 2026-12-24 D1~D9 총괄 확정. T1 완료(`369645a` Claude 독립 검토 통과). T2 첫 시도 STOPPED(115 `spool_present` ↔ AC-2) → D10 설계 반영. T2 D10 재시작 STOPPED(GREEN 34, 호환 차단 둘) → 2026-12-24 코디네이터 결정으로 contract 2.4절 호출 형태·2.5절 정적 import 반영, 다음은 T2 재개)

이 스펙의 태스크는 T1·T2·T3다. T1은 099 선택·송신 경로에 선택 키 필터 하나를 더한다(D9, 기본 동작 무변경). T2는 등록 모듈을 만들지만 CLI에 잇지 않는다(어디서도 import하지 않음). T3가 CLI `--register`로 잇는다.

## 공통

- **시작 조건**: T1 — 충족(D1~D9 총괄 확정, `status: Planned`, G-Z5(106 C2) 2026-12-24 결정: 보존·114/115 수동 재시도만 + 경로 분리). 추가 외부 선행 조건 없음. T2 — T1 커밋. T3 — T2 커밋.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~5절에서 그대로 복사한다.
- 기준: `c951896`(116 Done) 위 119 설계 커밋과 그 확정 커밋.
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크의 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것**: `src/setlister/tracking/*` 전부(예외: T1의 `outbox.py`·`sender.py` 선택 키워드만, T2의 `outbox_requeue.py` contract 2.4절만), `pipeline/analysis_snapshot.py`·`live_facts.py`·`live_tracking.py`, `ingest/*`·`api/*`·`db/*`·`segmentation/*`·`recognition/*`·`scripts/*`·`deploy/*`,
  기존 테스트·도우미(예외: T2의 114·115 import 방향 테스트 네 파일은 contract 2.5절 루프 한 곳만, T3의 `test_backfill_cli.py` import 집합 한 곳만. `outbox_requeue_fixtures.py`·`outbox_inspect_fixtures.py`는 무수정. `tracking_upload_fixtures.py`·`tracking_spool_fixtures.py`·`analysis_snapshot_fixtures.py`·`tracking_artifact_fixtures.py`·`tracking_payload_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **113·115 보존(매 GREEN 뒤)**: `pytest --no-cov -q tests/test_backfill_plan.py tests/test_backfill_read_only.py tests/test_backfill_cli.py tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_sender.py tests/test_tracking_upload.py tests/test_outbox_requeue_apply.py tests/test_outbox_requeue_policy.py tests/test_outbox_requeue_backup.py tests/test_outbox_requeue_cli.py tests/test_outbox_requeue_open.py tests/test_outbox_inspect_open.py tests/test_outbox_inspect_cli.py tests/test_outbox_inspect_read.py tests/test_outbox_inspect_report.py` — T1은 무수정 통과(115 `spool_present` 정책 테스트 포함)(T1은 `test_tracking_sender.py`에 테스트 하나 덧붙임만; T1 커밋 시점 목록에는 114 네 파일이 없었고 T1 기존 호출처 검사로 통과 확인). T2는 contract 2.5절 네 테스트의 금지 루프 한 곳만 고친 채, 나머지(115 `test_outbox_requeue_{apply,policy,backup}.py`·도우미 포함)는 무수정 통과. T3는 `test_backfill_cli.py`의 import 집합 한 곳만 더 고친 채 통과.
- 테스트는 contract 5절대로 합성 값만: in-memory·`tmp_path` 파일 DB, `tmp_path` outbox 파일, `FakeClock`, `httpx.MockTransport` 가짜 MLflow(`ArtifactMlflow`). 실제 DB·outbox·`data/`·`.env`·네트워크·포트·서브프로세스·모델·`time.sleep` 없음. 송신기 스레드 없음.
- **C2 경계**: 새 코드에 폐기·자동 삭제·`finalize`·`stop`·`requeue`(099)·Run 상태 변경 호출을 넣지 않는다(contract 1절 금지 호출, T2 `ast` 테스트). 멈춘 행은 보존하고, 되살리기는 운영자가 준 `retry_stopped`(CLI `--retry-stopped`)의 115 `requeue_one(..., spool_sha256=)` 한 곳뿐이다(D10, contract 2.3절 7a·2.4절). 자동 requeue·자동 성공·스풀 삭제·앱 outbox 재시도·115 기본 가드/CLI 변경 없음. 소급 outbox를 쓰기로 열기 전에 앱 outbox·원본 DB 별칭(같은 경로·심볼릭·하드 링크)을 거절한다(contract 2.3절 1).
- **D9 경계**: 등록 한 번은 지정한 키 행만 잡는다(`drain(..., analysis_key=key)`). 099 변경은 선택 키워드 하나뿐이고 그 밖의 선택 기능을 더하지 않는다.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 설치·sync 없음.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-0 | T1 |
| AC-1 | T2 |
| AC-2 | T2 |
| AC-2b | T2 |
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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`369645a`. Claude 독립 검토 **통과(결함 0건)**: 집중 실행 한 번 105 passed(`--no-cov`, 12.03초 — `test_tracking_sender.py`(T1 테스트 포함)·`test_tracking_outbox.py`·`test_tracking_lifecycle.py`), 변경 세 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 20b2ad7..369645a` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로, `+41 −6`), 트레일러 `Task: 119-T1`·`Co-Authored-By: Codex`, 커밋 diff가 `.agent-reports/119-T1.patch`와 바이트 동일. RED(`TypeError: OutboxSender.drain() got an unexpected keyword argument 'analysis_key'`, 1 failed) → GREEN 1 passed → 113 보존 8파일 224 passed → 기존 호출처 408 passed·2 skipped → 전체 VERIFY 2753 passed·2 skipped·13 deselected·100%(TOTAL 8424문·1890분기, `outbox.py` 377문·88분기, `sender.py` 146문·34분기)는 Codex 원문 로그(`.agent-reports/119-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 2.0절 — 시그니처 셋이 계약 코드 그대로(`claim_next(self, owner, *, now_ms, analysis_key: str | None = None)`, `run_once(self, *, analysis_key=None)`, `drain(self, *, limit, analysis_key=None)`). `claim_next`는 기존 `select(...).where(조건 넷).order_by(next_attempt_ms, created_ms, analysis_key).limit(1)`을 `query`로 묶기만 하고 `analysis_key is not None`일 때만 `.where(_RUNS.c.analysis_key == analysis_key)` 하나를 더한다 — **기본(`None`) SQL·정렬·`limit(1)`은 같은 식 객체 그대로**, 임대 갱신(`lease_owner`·`LEASE_SECONDS * 1000`·`updated_ms`)·`_claim`·소유자 형식 검사 무변경. 키 형식 검사·새 예외·상수·로그 없음(없는 키는 `None` → `IDLE`). `run_once`는 키를 `claim_next`에 넘기기만, 예외 처리(`STORE_ERROR`)·`_process` 무변경. `drain`은 `limit` 검사·`IDLE`에서 멈춤 그대로 매 회 `run_once(analysis_key=analysis_key)`. **다른 행 보호** — 키 조건은 선택(SELECT)에만 붙고, 이후 모든 쓰기는 잡은 `key`·임대 펜스(`_fence`·`_update_owned`)로 묶여 있어 다른 행에 닿지 않는다. 재시도·백오프·멈춤·`renew`·`LeaseLostError` 경로는 키와 무관하게 같은 코드. `lifecycle.py`·다른 메서드·`tracking/*` 다른 파일 무변경, 기존 테스트·도우미 무수정(테스트 하나 덧붙임만). 5.0 표 — 기존 `setup`에 A(`_KEY`, Run `r1` 미리 저장)·B(`"b" * 32`), A가 더 이른 `next_attempt_ms`(`clock.now += 1`)(단언으로 확인) → ① `drain(limit=20, analysis_key=B)` == `[FINALIZED, IDLE]`, B `finalized`, 없는 키 `"f" * 32` → `[IDLE]`, A 행 스냅숏 전체(`state`·`attempts`·`next_attempt_ms`·`lease_owner`·`run_id` 포함, 계약보다 넓게 `==`)와 사건 목록이 ① 전과 같음, 모든 MLflow 요청 본문에 A 키·`"r1"` 없음 → ② 키 없는 `drain(limit=20)` == `[FINALIZED, IDLE]`, A `finalized`·`run_id == "r1"`(기본 경로 그대로). 합성 값만(`tmp_path` outbox, `FakeClock`, 가짜 MLflow), 스레드·`time.sleep`·네트워크 없음.
  - 관찰(결함 아님): 1) 키 조건을 `.limit(1)` 뒤에 `.where`로 붙인다 — SQLAlchemy `Select`는 생성식이라 컴파일 결과의 WHERE·ORDER BY·LIMIT 순서는 같고, 기본 경로 식은 바뀌지 않는다. 읽기 순서만 어색할 뿐 동작 차이 없음. 2) Codex는 49ccfd7 기준으로 만든 패치를 20b2ad7(계약 코드 블록 포맷만) 위에 `git apply --check` 후 그대로 적용하고 RED·GREEN·보존 로그를 재사용했다 — 두 커밋 사이 차이가 `specs/` 포맷뿐이라 타당. `119-T1-ruff-format---check-..log`는 20b2ad7 이전 실패(계약 42행)를 담은 옛 로그이고, 적용 뒤 `ruff format`(865 files)·`mypy`(119 files) 결과는 보고 본문과 커밋 훅(format·check·mypy·pytest·agent scope) 통과로만 남아 있고 별도 로그 파일은 없다. 3) 새 테스트의 요청 검사는 `request.content`에 A 키·`"r1"` 바이트가 없음을 본다 — URL 쿼리에 Run ID가 실리는 GET이 있었다면 놓칠 수 있으나, ①에서 A 행이 잡히지 않았음은 행 스냅숏·사건 동일 단언이 따로 보장한다. 4) 키 지정 `drain`도 `limit` 회수만큼 같은 키를 다시 잡을 수 있다(재시도 일정이 `now` 이하일 때) — 기본 경로와 같은 의미이고 T2가 `REGISTER_DRAIN_LIMIT`로 묶는다. **T1 쪽 남은 차단 없음** — T2 시작 조건(T1 커밋) 충족.

### T2 소급 계획 하나를 전용 outbox로 등록하고 업로더 단 송신기로 보냄 (CLI 미연결)
- 담당: Codex
- AC: AC-1, AC-2, AC-2b, AC-3, AC-4
- 테스트: integration — tests/test_backfill_register.py::test_register_uploads_the_backfill_run_once, tests/test_backfill_register.py::test_register_sends_only_the_named_analysis, tests/test_backfill_register.py::test_second_registration_is_a_duplicate_without_network, tests/test_backfill_register.py::test_changed_facts_keep_the_first_record, tests/test_backfill_register.py::test_stopped_rows_are_kept_until_an_explicit_retry, tests/test_backfill_register.py::test_retry_stopped_refuses_unless_the_original_stopped_row_matches, tests/test_backfill_register.py::test_backfill_spool_requeue_is_narrow, tests/test_backfill_register.py::test_live_row_refuses_without_writing, tests/test_backfill_register.py::test_existing_remote_run_is_reported_not_joined, tests/test_backfill_register.py::test_unready_artifacts_are_refused_before_writing, tests/test_backfill_register.py::test_unreachable_tracking_writes_nothing, tests/test_backfill_register.py::test_unusable_outbox_paths_are_refused, tests/test_backfill_register.py::test_backfill_outbox_aliases_are_refused_before_writing, tests/test_backfill_register.py::test_registration_report_carries_no_private_values, tests/test_backfill_register.py::test_refusal_reasons_render_like_113, tests/test_backfill_register.py::test_register_module_imports_and_dependency_direction, tests/test_outbox_inspect_open.py::test_open_module_imports_and_dependency_direction, tests/test_outbox_inspect_cli.py::test_cli_module_imports_and_dependency_direction, tests/test_outbox_requeue_open.py::test_module_imports_and_dependency_direction, tests/test_outbox_requeue_cli.py::test_cli_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/backfill_register.py, src/setlister/pipeline/backfill_plan.py, src/setlister/tracking/outbox_requeue.py, tests/backfill_fixtures.py, tests/test_backfill_register.py, tests/test_outbox_inspect_open.py, tests/test_outbox_inspect_cli.py, tests/test_outbox_requeue_open.py, tests/test_outbox_requeue_cli.py
- 메모: contract 1절(import·금지 호출·의존 방향)·2절(2.4 포함)·3절, 5.1·5.2 표. RED: 모듈 없음(`ModuleNotFoundError`). `backfill_plan.py`는 `BackfillRefusal` 멤버 다섯 덧붙임만(다른 줄 무수정).
  **재시작 기준(D10)**: 첫 시도 보관 패치 `.agent-reports/119-T2.patch`(기준 `b17d5a9`)에서 이어 가도 된다 — 바뀐 것은 `REQUEUE_REFUSED`·`requeue_backup`·`retry_stopped`·2.3절 5a/7a·2.4절 115 확장·5.2 표 세 줄(멈춘 행 테스트 이름·기대 변경, 새 테스트 둘)·도우미 둘.
  115 `outbox_requeue.py`는 2.4절만: `spool_sha256` 기본 `None` 경로는 SQL·거절 순서·백업 규칙과 **함수 사이 호출 인자 형태 다섯 곳**(2.4절 호출 형태 — 조건식, `None`이면 키워드 생략)이 지금과 같아야 하고 115 `test_outbox_requeue_{apply,policy,backup}.py`·`outbox_requeue_fixtures.py`(`after_backup` 포함)·`REQUEUE_MODULE_IMPORTS`·`test_commit_outcome_and_close_in_finally`는 무수정 통과. 115 `main`·`parse_requeue_args`·`apply_requeue` 무수정.
  **114·115 import 방향 테스트 네 곳(2.5절)**: 각 함수의 `src/` 전역 금지 루프에만 `register`·`planned`·`seen` 허용 분기와 끝 단언 `sorted(seen) == planned`를 더한다(114 `[I]`, 115 `[I, R]`). 파일 skip·단언 삭제·금지 집합 축소·`ast` 우회·다른 단언 수정 없음. 다른 114·115 테스트 함수·도우미 무수정.
  **D10 재시작 기록(보존)**: `bba0d71` 위, 보고 `.agent-reports/119-T2.md`(이전 보고 `119-T2-before-d10.md`), 보관 패치 `119-T2-d10.patch`(5파일, `git apply --check` 통과). RED `test_stopped_rows_are_kept_until_an_explicit_retry` 1 failed(`TypeError ... 'retry_stopped'`, `119-T2-d10-red.log`) → GREEN `test_backfill_register.py` 34 passed·3 skipped(심볼릭 링크 권한, `119-T2-d10-green.log`) → 보존 목록(당시 12파일) 11 failed·372 passed·2 skipped(`119-T2-d10-pytest---no-cov.log`): `test_outbox_requeue_apply.py` 9건(`after_backup` 래퍼가 `spool_sha256=None` 키워드를 받지 않음) + `test_outbox_requeue_open.py:158`·`test_outbox_requeue_cli.py:226`(전역 import 금지). 114 `test_outbox_inspect_open.py:163`·`test_outbox_inspect_cli.py:187` 같은 금지(미실행). 전체 VERIFY·커버리지·훅 미실행, 커밋 없음.
  **재개**: `119-T2-d10.patch`에서 이어 `outbox_requeue.py` 다섯 호출을 2.4절 조건식으로 바꾸고 2.5절 네 테스트를 고친 뒤, GREEN(위 `테스트:` 전부) → 보존 목록(16파일) → 전체 VERIFY.
  `register_backfill`은 113 `backfill_plan`을 그대로 부르고 `OutboxRecorder`를 쓰지 않는다. 앱 outbox는 114 `open_outbox_read_only`로만 연다. 송신기는 늘 `upload_artifacts=SpoolArtifactUploader(...)`이고 `drain(limit=REGISTER_DRAIN_LIMIT, analysis_key=analysis_key)`(T1 키워드).
  경로 분리(contract 2.3절 1)는 `make_outbox_engine`보다 먼저, 한 `if` 식으로. 링크 테스트의 심볼릭 경우는 권한 없으면 그 경우만 skip(하드 링크 경우가 같은 줄을 덮음).
  도우미 상수 `REGISTER_IMPORTERS = set()`(T2 시점 `src/`에 importer 없음). 113·115 보존 목록 무수정 통과.
- 커밋: `feat(tracking): register one backfilled analysis through a dedicated outbox with artifact uploads`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 CLI `--register --outbox` 연결과 종료 코드
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_backfill_register_cli.py::test_register_cli_prints_the_registration_and_keeps_the_app_db, tests/test_backfill_register_cli.py::test_register_cli_exit_codes, tests/test_backfill_register_cli.py::test_retry_stopped_is_passed_only_when_given, tests/test_backfill_register_cli.py::test_register_usage_errors_touch_nothing, tests/test_backfill_register_cli.py::test_dry_run_is_unchanged_and_builds_no_client, tests/test_backfill_register_cli.py::test_register_default_transport_is_never_used_before_refusal, tests/test_backfill_cli.py::test_cli_module_imports_and_dependency_direction, tests/test_backfill_register.py::test_register_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/backfill.py, tests/backfill_fixtures.py, tests/test_backfill_register_cli.py, tests/test_backfill_cli.py
- 메모: contract 4절, 5.3 표. `register_backfill`에 `source_database=Path(database)`·`retry_stopped=args.retry_stopped`를 넘긴다(`--retry-stopped` 기본 꺼짐 — 기본 재실행은 멈춘 행을 `stopped`(13)로 둠, `--register` 없는 `--retry-stopped`는 64). `REQUEUE_REFUSED` 15. RED: `--register`가 `usage`(64)로 끝나 첫 테스트 실패. `backfill.py` import는 4절 여섯 이름만 늘고 `main`에 키워드 `transport` 하나.
  dry-run 경로는 113 바이트 그대로이고 HTTP 클라이언트를 만들지 않는다. `test_backfill_cli.py`는 import 기대 집합에 여섯 이름 추가만, `backfill_fixtures.py`는 `REGISTER_IMPORTERS = {"src/setlister/pipeline/backfill.py"}` 한 줄만(T2 테스트 파일 무수정).
  113 보존 목록 통과(위 한 곳 제외 무수정).
  정적 import(2026-12-24 확인): `backfill.py`는 114 `outbox_inspect`·115 `outbox_requeue`를 import하지 않는다 — T2가 고친 2.5절 네 테스트는 T3에서 무수정이고, `backfill.py`가 두 모듈을 import하면 그 테스트가 실패해야 맞다. 다른 `src/` 스캐너 영향 없음(contract 2.5절 끝).
- 커밋: `feat(tracking): add an explicit --register mode to the backfill command`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 검증 (spec-verify, 범위 한정)

- 백엔드 VERIFY 한 번(위 명령) + 세 태스크 `테스트:` 이름이 `--junitxml` 실행 목록에 모두 있고 통과.
- 범위: `c951896..HEAD`의 119 밖 변경 0건(`tracking/*`는 T1의 `outbox.py`·`sender.py` 선택 키워드 diff와 T2의 `outbox_requeue.py` 2.4절 diff만 허용·`ingest`·`api`·`db`·`scripts`·`deploy`·`docs/`·`specs/README.md`·`pyproject.toml`·`uv.lock` `git diff --quiet`).
- 대조: contract 1절 import·금지 호출·`requeue_one` 규칙, 2.0절 099 diff(키워드 하나·기본 SQL 무변경), 2.3절 1~9(5a·7a 포함) 순서, 2.4절 115 diff(기본 `None` 경로 무변경), 4절 종료 코드표, D1~D10 — 코드와 문자 그대로.
- 하지 않는 것: Dev·실제 MLflow·실제 DB·분석 ID 1 대조(총괄 관문 G-Z6·106 C4), E2E·프론트엔드(UI 없음), 설치·네트워크.
