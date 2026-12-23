# 116 태스크 (Planned — D1~D6·Q3 총괄 확정. T1·T2는 켜지 않음·시작 가능, T3은 106 C2 전 blocked)

이 스펙의 태스크는 T1~T3이다. **T1·T2는 켜지 않는 태스크**다 — 새 모듈 `src/setlister/pipeline/live_tracking.py`·새 도우미·새 테스트만 바꾸고, 어디에도 등록·import하지 않는다.
**T3이 유일한 활성화 커밋**이다(106 C3: 훅 등록·`artifacts=` 인계·업로더를 한 변경으로). T3은 **106 C2 사용자 결정 전에는 시작하지 않는다.**

## 공통

- **시작 조건**: T1 — spec Q1(D1~D6) 총괄 확정 + `status: Planned`(**충족**, 2026-12-24). T2 — 그에 더해 T1 커밋(같은 새 모듈에 덧붙임).
  T1·T2는 **106 C2·C4·112 F4와 무관하게** 시작·완료한다 — 켜지 않으므로 활성화 선행 조건을 기다리지 않는다.
  T3 — 그에 더해 **106 C2 사용자 결정 기록**(T3에만 걸린 외부 활성화 선행 조건, 추정 금지). 결정 내용이 T3 범위를 바꾸면 먼저 이 문서·계약을 고친다.
- 구현은 Codex(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 2~6절에서 그대로 복사한다.
- 기준: `bbfc990`(115 Done) 위 116 설계 커밋 `007ebc6`과 그 확정 커밋.
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크의 `테스트:`·`수정 파일:` 줄의 경로만 커밋할 수 있다.
- **수정 파일이 아닌 것(T1·T2)**: 새 파일 밖 전부 — `src/setlister/tracking/*`·`ingest/*`·`api/*`·`db/*`·`segmentation/*`·`recognition/*`, `pipeline/*`의 기존 모듈(`analysis_snapshot.py`·`live_facts.py`·`backfill_plan.py` 포함), `scripts/*`, 기존 테스트·도우미(`analysis_hooks_fixtures.py`·`analysis_timing_fixtures.py`·`analysis_snapshot_fixtures.py`·`tracking_upload_fixtures.py`는 import만), `tests/test_architecture.py`·`tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **켜지 않음의 증거(T1·T2 매 GREEN 뒤, 무수정 통과)**: `pytest --no-cov -q tests/test_architecture.py tests/test_analysis_hooks.py tests/test_analysis_hooks_finished.py tests/test_analysis_hooks_progress.py tests/test_analysis_hooks_monitor.py tests/test_analysis_hooks_isolation.py tests/test_tracking_lifespan.py tests/test_tracking_upload_outbox.py tests/test_tracking_lifecycle.py tests/test_live_facts.py tests/test_backfill_plan.py tests/test_analysis_snapshot.py`.
- **테스트 import 범위(단계별, contract 5.0)**: 새 테스트는 그 태스크까지 생긴 `live_tracking` 이름만 import한다(T1 `LiveTracking`·`_at`, T2 + `AnalysisNotTerminalError`, T3 + `install_live_tracking`). T1·T2 테스트는 `setlister.api`·`scripts`·`install_live_tracking`을 import하지 않는다.
  공유 도우미는 `live_tracking_fixtures`를 거쳐서만 쓰고, 그 도우미는 contract 5.1의 기존 도우미 모듈만 import한다(`test_*` 모듈 import 금지).
  단계마다 바뀌는 구조 기대값(import 집합·importer·`ANALYSIS_HOOKS` 대입 위치)은 도우미 상수 셋에 두고, 앞 태스크의 테스트 파일은 고치지 않는다.
- 테스트는 contract 5절대로 합성 값만: in-memory 앱 DB, `tmp_path` outbox 파일, 가짜 시계, `httpx.MockTransport` 가짜 MLflow. 실제 DB·outbox·`data/`·`.env`·네트워크·포트·서브프로세스·모델·`time.sleep` 없음. 전송자 스레드는 시작하지 않고 `drain`으로만(T3의 lifespan 끝까지 테스트 제외).
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 설치·sync 없음.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 (blocked: 106 C2) |

## 태스크

### T1 실시간 기록기의 시작·진행 콜백 (켜지 않음)
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_live_tracking_open.py::test_started_registers_the_opening_with_the_first_stage_time, tests/test_live_tracking_open.py::test_progress_records_the_done_chunks_once, tests/test_live_tracking_open.py::test_youtube_opening_uses_the_download_time, tests/test_live_tracking_open.py::test_absent_or_closed_runtime_touches_nothing, tests/test_live_tracking_open.py::test_read_and_write_failures_leave_the_analysis_unchanged, tests/test_live_tracking_open.py::test_millisecond_round_trip_is_exact, tests/test_live_tracking_open.py::test_opening_carries_no_private_values, tests/test_live_tracking_open.py::test_module_is_unregistered_and_imports_stay_in_bounds
- 수정 파일: src/setlister/pipeline/live_tracking.py, tests/live_tracking_fixtures.py, tests/test_live_tracking_open.py
- 메모: contract 1절(T1 import 열)·2절·3.1·3.2·3.4절, 5.1·5.2 표. RED: 모듈 없음. 측정기에는 `live_hooks_without_finished`를 직접 넘긴다(등록 없음). `finished`·`hooks()`를 만들지 않는다.
  구조 테스트는 도우미 상수와 비교한다 — import 집합 == `LIVE_TRACKING_IMPORTS`(T1 열), `src/`·`scripts/` importer == `LIVE_TRACKING_IMPORTERS`(빈 집합), 역방향 0, `ANALYSIS_HOOKS` 대입 == `HOOK_ASSIGNMENTS`(정의 한 줄). 위 "켜지 않음의 증거" 목록이 무수정 통과.
- 커밋: `feat(tracking): record a fresh analysis opening and progress through the live hooks`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`08158b1`. Claude 독립 검토 **통과(결함 0건)**: `test_live_tracking_open.py` 13 passed(`--no-cov`, 4.74초, 가장 긴 테스트 1.60초 — 구조 테스트의 `src/`·`scripts/` ast 순회), 변경 세 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 7c208d9..08158b1` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로, `7c208d9..HEAD` 밖 변경 0건), 트레일러 `Task: 116-T1`·`Co-Authored-By: Codex`. RED(`ModuleNotFoundError: setlister.pipeline.live_tracking`) → GREEN 13 passed → "켜지 않음의 증거" 12개 파일 194 passed → 전체 VERIFY 2712 passed·2 skipped·100%(TOTAL 8384문·1876분기, `live_tracking.py` 43문·6분기)·mypy 119 files·ruff·format 854 files·훅 5개 통과는 Codex 원문 로그(`.agent-reports/116-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 1절 — import가 T1 열 그대로(`__future__` 포함 17개를 `LIVE_TRACKING_IMPORTS`와 집합 비교), `api`·`os`·`logging`·`threading`·`httpx` 없음, 로거·잠금·전역 상태 없음, 새 클래스 `LiveTracking` 하나, `finished`·`hooks()`·`AnalysisNotTerminalError` 없음. 2절 — 독스트링·타입 별칭 둘·`_at`·생성자(대입만)·`_recorder`가 문자 그대로. 3.1·3.2절 — 콜백 첫 줄이 `_recorder()`이고 `None`이면 세션·시계·outbox 접근 없이 반환, 세션은 `with` 안에서만 쓰고 기록기 호출 전에 닫힘, 읽는 열은 `created_at`·`platform`뿐, `.one()`·`scalar_one()`, 예외를 잡지 않음(112가 잡음). 3.4절 — 잠금·공유 가변 상태·파일 생성/삭제 없음. 5.2 표 — 시각(`start_time_ms` 업로드 `T0+30000`·YouTube `T0+60000`, 태그 7개 `build_opening_tags` 동등)·횟수(진행 사건 1개 `chunks_done` 2/부분 1)·런타임 `None`(outbox 파일 없음, SQL이 훅 없는 기준과 같음, 로그 0)·닫힘(outbox 바이트 전후 같음)·행 없음(직접 `NoResultFound`, 측정기 경유 112 경고 `started` 1건·`done`)·쓰기 실패(기록기 경고 두 문구만, SQL = 기준 + 콜백 SELECT 2, 오디오 삭제·`done` 같음)·`_at` 왕복 세 경계값·가림(`SECRET`·`str(tmp_path)`가 outbox 바이트·`caplog`에 없음)·구조(importer 빈 집합, 역방향 0, `ANALYSIS_HOOKS` 대입 정의 한 줄). 켜지 않음 — `src/`·`scripts/` 어디도 `live_tracking`을 import·등록하지 않음.
  - 관찰(결함 아님): 1) 도우미가 `setlister.tracking.config.TrackingConfig`를 import한다 — 5.0 T1 행 "그 밖의 `src`" 목록에 `tracking.config`가 없지만 5.1이 `CONFIG = TrackingConfig(...)`를 요구하므로 필연이다(Codex도 보고). T2 넘길 때 5.0 표에 `tracking.config`가 암묵 허용임을 적어 두면 된다. 2) `open_runtime`은 5.1 인자에 더해 `clock_ms=FakeClock().ms`를 넘기고 `tmp_path/"tracking"`을 미리 만든다 — 실제 시계를 피하는 쪽이고 099 엔진이 상위 디렉터리를 요구해서다(green1 첫 실패 원인). 전송 스레드는 시작하지 않음. 3) 5.1은 YouTube 다운로드 패치를 도우미에 둔다고 하지만 이 커밋은 테스트 파일 autouse fixture에서 `download_youtube_audio`를 패치한다 — 결과 같음. T2 테스트 파일들도 같은 패치가 필요하면 도우미로 옮기는 편이 낫다(T1 테스트 파일은 고치지 않는다는 규칙과 충돌하지 않게 T2에서 도우미에 새로 더하기만). 4) `measured_upload`는 인자 타입 표기가 없다 — 테스트 도우미라 mypy 범위 밖, 계약 위반 아님. 5) 쓰기 실패 경우의 SQL 비교는 콜백 SELECT 문을 접두사(`SELECT sources.created_at,`·`SELECT sources.created_at \n`)로 걸러낸다 — 문장 형식이 SQLAlchemy 렌더링에 묶여 있어 버전이 바뀌면 깨질 수 있다. T2 착수 조건 충족 — T2는 같은 모듈에 `AnalysisNotTerminalError`·`_registered_ms`·`finished`·`hooks()`를 덧붙이고 도우미 `LIVE_TRACKING_IMPORTS`만 T2 열로 바꾼다.

### T2 종료 콜백의 오래 남는 artifact 인계와 업로더 증명 (켜지 않음)
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: unit — tests/test_live_tracking_finished.py::test_finished_queues_the_terminal_with_its_spool, tests/test_live_tracking_finished.py::test_failed_analyses_are_recorded_too, tests/test_live_tracking_finished.py::test_unstarted_analysis_registers_at_its_terminal_time, tests/test_live_tracking_finished.py::test_as_of_is_read_after_the_snapshot, tests/test_live_tracking_finished.py::test_fact_failures_skip_the_record_without_touching_the_analysis, tests/test_live_tracking_finished.py::test_refused_artifacts_keep_the_terminal_without_a_spool, tests/test_live_tracking_finished.py::test_absent_or_closed_runtime_reads_nothing, tests/test_live_tracking_upload.py::test_spooled_run_uploads_the_bundle_and_finalizes, tests/test_live_tracking_upload.py::test_spoolless_terminal_stops_for_c2, tests/test_live_tracking_upload.py::test_concurrent_analyses_write_only_their_own_rows, tests/test_live_tracking_upload.py::test_closing_mid_analysis_leaves_the_run_open, tests/test_live_tracking_upload.py::test_nothing_private_reaches_the_outbox_or_mlflow
- 수정 파일: src/setlister/pipeline/live_tracking.py, tests/live_tracking_fixtures.py, tests/test_live_tracking_finished.py, tests/test_live_tracking_upload.py
- 메모: contract 1절(T2 import 열)·2절 `hooks()`·3.3·3.4절, 5.3·5.4 표, 6.1 표. 측정기에는 `lt.hooks()`를 직접 넘긴다(등록 없음). 업로더는 테스트가 `SpoolArtifactUploader`로 직접 만든 전송자에서만 — 앱·lifespan·`open_tracking_runtime(artifact_uploads=True)`를 쓰지 않는다.
  묶음 비교 기준은 같은 스냅샷·측정·`as_of`로 테스트가 직접 부른 `assemble_run`(113 무수정). 도우미 상수 `LIVE_TRACKING_IMPORTS`만 T2 열로 바꾼다(`LIVE_TRACKING_IMPORTERS`·`HOOK_ASSIGNMENTS` 그대로, T1 테스트 파일은 고치지 않음 — 상수와 비교하므로 그대로 통과). "켜지 않음의 증거" 목록 무수정 통과.
- 커밋: `feat(tracking): hand a finished live analysis and its artifact spool to the outbox`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 한 변경 활성화 — 훅 등록·artifact 업로더·런처 (**blocked: 106 C2 사용자 결정**)
- 담당: Codex
- 상태: **blocked** — 106 C2(멈춘 행 폐기·"artifact 없이 끝내기") 사용자 결정 전 시작 금지. 이 결정은 **T3에만 걸린 외부 활성화 선행 조건**이고 아직 내려지지 않았다(추정·대체 구현 없음). C4(Dev)는 별도 관문으로 이 태스크에 없다.
- AC: AC-4
- 테스트: unit — tests/test_live_tracking_activation.py::test_install_needs_a_valid_tracking_configuration, tests/test_live_tracking_activation.py::test_install_refuses_a_second_installation, tests/test_live_tracking_activation.py::test_lifespan_uploads_artifacts_only_with_the_hooks, tests/test_live_tracking_activation.py::test_activated_app_uploads_a_fresh_analysis_end_to_end, tests/test_live_tracking_activation.py::test_launcher_refuses_to_start_untracked, tests/test_live_tracking_activation.py::test_launcher_installs_before_serving, tests/test_live_tracking_activation.py::test_registration_and_upload_switch_live_in_one_place, tests/test_analysis_hooks_isolation.py::test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest, tests/test_tracking_upload_outbox.py::test_app_lifespan_ties_artifact_uploads_to_the_hooks, tests/test_tracking_lifespan.py
- 수정 파일: src/setlister/pipeline/live_tracking.py, src/setlister/api/main.py, scripts/live_tracking.py, tests/live_tracking_fixtures.py, tests/test_live_tracking_activation.py, tests/test_analysis_hooks_isolation.py, tests/test_tracking_upload_outbox.py, tests/test_tracking_lifespan.py
- 메모: contract 4절·5.5 표·6.3 표. 기존 테스트는 6.3의 세 곳만 바꾼다(다른 단언·테스트 무수정). `main.py`는 4.2의 한 줄만. 런처 테스트는 `scripts`를 `syspath_prepend`(`test_local_recognition_launcher.py` 방식)하고 `uvicorn.run`을 monkeypatch.
  도우미 상수 셋을 T3 값으로 바꾼다(import에 T3 열, importer `{"scripts/live_tracking.py"}`, 대입에 `install_live_tracking` 한 줄) — T1·T2 테스트 파일은 고치지 않는다. 6.3 isolation 이름 변경(Q3)은 단일 설치 지점·import 경계 단언을 유지한다.
  `ANALYSIS_HOOKS`는 매 테스트 뒤 `None`(autouse). 이 커밋 하나로 101 G-Z5가 **로컬 런처에서만** 열린다 — Dev 이미지·`deploy/`는 그대로(C4).
- 커밋: `feat(tracking): switch on live analysis tracking with artifact uploads from one launcher`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
