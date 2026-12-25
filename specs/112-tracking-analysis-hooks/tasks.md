# 112 태스크

이 스펙의 태스크는 T1~T5이다. 제품 파일은 `src/setlister/ingest/pipeline.py`·`src/setlister/ingest/monitor.py`(총괄 배정) 둘만,
테스트는 `tests/analysis_hooks_fixtures.py`(새)·`tests/test_analysis_hooks.py`·`tests/test_analysis_hooks_finished.py`·`tests/test_analysis_hooks_progress.py`·`tests/test_analysis_hooks_monitor.py`·`tests/test_analysis_hooks_isolation.py`(모두 새, unit)만 바꾼다.
훅 구현·등록(런처)·`api/main.py`·기록기 호출·재조정·artifact 활성화·실제 자원 읽기 함수·Dev·인식 활성화는 spec.md "범위 밖" F1~F7이다. **기록은 켜지 않고 101 G-Z5는 닫힌 채로 남는다.**

## 공통

- **시작 조건**: 충족. spec.md "총괄 확정 결정" Q1~Q3이 2026-12-23 승인됐다. **미결 사항 없음 — T1부터 순서대로 시작한다.** 사용자 결정(C2)은 112를 막지 않고, 112는 C2를 추정하지 않으며 G-Z5·활성화는 꺼진 채다.
- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~8절에서 **그대로 복사**한다. 5절(F1·F4 연결)·9절은 범위가 아니다.
- 기준: `d1dd503`(111 Done) 위 112 설계 커밋. spec.md "결정 기록"(훅은 dataclass 값, 측정기가 훅을 들고 감, `finished`는 장부를 떠난 뒤, `started` 시각 = 첫 단계 측정, 완료 수는 완료 콜백, 녹화 종료는 새 분석·녹화 복구는 복구, `api/main.py`·런처 무변경)을 따른다.
- **수정 파일이 아닌 것**: `pipeline.py`·`monitor.py` 밖의 `src/setlister/ingest/*`(`orchestrator.py`·`resume.py`·`ffmpeg.py`·`retry.py`·`live.py`), `src/setlister/api/*`(`main.py`·`routers/*`)·`db/*`·`tracking/*`·`pipeline/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
  기존 테스트와 도우미(`tests/analysis_timing_fixtures.py`·`tests/analysis_snapshot_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_upload_pipeline.py tests/test_youtube_pipeline.py tests/test_resume.py tests/test_startup_recovery.py tests/test_monitor.py tests/test_local_recognition_pipeline.py tests/test_notifications.py tests/test_architecture.py tests/test_analysis_snapshot.py tests/test_analysis_timing.py tests/test_analysis_timing_chunks.py tests/test_analysis_timing_pre_merge.py tests/test_analysis_timing_resource.py tests/test_live_facts.py tests/test_jobs_youtube.py tests/test_jobs_video.py`를 고치지 않은 채 통과시킨다.
- 테스트 티어: 새 파일 모두 `pytestmark = pytest.mark.unit`(in-memory SQLite, 가짜 시계, `InlineExecutor`·`ThreadPoolExecutor`). 파일 DB·`data/`·`.env`·네트워크·서브프로세스·실제 ffmpeg·PANNs·`ProcessPoolExecutor`·`TestClient`·`time.sleep` 없음.
  `run_*_job`·`run_monitor`·`recover_monitors_on_startup`을 부르면 `SessionLocal`을 in-memory `sessionmaker`로 바꾼다(contract 8절). 공통 입력은 `tests/analysis_hooks_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지, `from analysis_hooks_fixtures import …`). 원문 자리에는 합성 `SECRET`만.
- 각 테스트 파일 autouse fixture: `DATA_ROOT` → `tmp_path`, `CHUNK_EXECUTOR_FACTORY` → `InlineExecutor`, `ANALYSIS_HOOKS` → `None`(`monkeypatch`), 끝난 뒤 `_ACTIVITY` 빔 확인.
- 백엔드 VERIFY: `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. 실제 DB·`data/`·`.env`·네트워크·포트·e2e를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·`# pragma: no cover`(새 코드) 금지. 새 dataclass는 `AnalysisHooks` 하나, 새 pydantic 모델·Protocol 없음. 로그는 contract 6절 문구만. 측정기·훅 배선은 세션에 쓰기·`commit`·`flush`·`rollback`을 더하지 않는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 (진입 뒤 교체 행은 T2) |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 훅이 설치됐을 때만 새 분석 진입점이 측정기를 만든다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_analysis_hooks.py::test_no_hooks_keeps_entry_calls_unchanged, tests/test_analysis_hooks.py::test_installed_hooks_give_each_fresh_job_its_own_timer, tests/test_analysis_hooks.py::test_fresh_timer_reads_the_hooks_once
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_hooks_fixtures.py, tests/test_analysis_hooks.py
- 메모:
  - contract 2절 콜백 타입 셋·`AnalysisHooks`·`ANALYSIS_HOOKS`·`fresh_analysis_timer`, `AnalysisTimer.__init__`의 마지막 키워드 `hooks`(받아 두기만, 부르는 것은 T2·T3), 3.1절 `run_youtube_job`·`run_upload_job`. 새 import는 `dataclasses.dataclass` 하나.
  - 도우미(contract 8.1): 111·110 도우미 다시 내보내기, `RecordedHooks`, `UP_HOOK_WALL`·`YT_HOOK_WALL`.
  - `test_no_hooks_keeps_entry_calls_unchanged`(YouTube·업로드 parametrize): `process_*_job`을 목으로, `pipeline_module.AnalysisTimer`를 `Mock(side_effect=AssertionError)`로 바꾸고 `call_args.kwargs == {"processor": p}`·위치 인자 셋(세션은 `ANY`).
  - `test_installed_hooks_give_each_fresh_job_its_own_timer`: 훅 설치 뒤 두 번 부르면 목의 `kwargs["timer"]`가 `AnalysisTimer`이고 서로 다른 객체.
  - `test_fresh_timer_reads_the_hooks_once`: 훅 없음 → `None`, 있음 → 측정기. 111 `AnalysisTimer()`(훅 없음) 생성·`timing()`이 그대로.
- 커밋: feat(analysis-hooks): give fresh jobs a timer only when hooks are installed
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`e176605`. Claude 독립 검토 통과(조건 없음): `test_analysis_hooks.py`+`test_analysis_timing*.py` 4개+`test_upload_pipeline.py`+`test_youtube_pipeline.py`+`test_architecture.py` 85 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(114 files) 통과, `agent_scope.py --range 809f1b9..e176605` rc=0, 커밋 변경 파일 3개(`pipeline.py`, `analysis_hooks_fixtures.py` 새, `test_analysis_hooks.py` 새 — 태스크 `수정 파일` 안, `monitor.py`·`api/*`·`scripts/*`·기존 도우미 무변경), 트레일러 `Task: 112-T1`·`Co-Authored-By: Codex`. RED(`ANALYSIS_HOOKS` 미정의 5 errors) → GREEN 5 passed → 회귀 208 passed → 전체 VERIFY 2316 passed·100%(TOTAL 7643문·1704분기, `pipeline.py` 354문·62분기)·`ruff`·`mypy`·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/112-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-1·계약 2·3.1절 — 콜백 타입 셋(`AnalysisTiming` 뒤)·`AnalysisHooks`(`frozen`·`slots`·`kw_only`, `AnalysisTimer` 뒤·`_ActivityLedger` 앞)·`ANALYSIS_HOOKS = None`·`fresh_analysis_timer`(전역을 지역 변수로 한 번 읽고 시계·자원 인자 없이 `AnalysisTimer(hooks=hooks)`)·`run_youtube_job`·`run_upload_job` 분기가 계약 그대로. 새 import는 `dataclasses.dataclass` 하나, `AnalysisTimer.__init__`의 `hooks`는 마지막 키워드 전용·기본 `None`이고 `self._hooks`에 두기만 한다(호출 0곳 — T2·T3 몫). 측정기는 진입마다 새로 만들어 분석마다 독립이다. `src/`·`scripts/`에서 `ANALYSIS_HOOKS` 대입은 정의 한 줄뿐(활성화 없음), `setlister.pipeline`·`tracking`·`api`·`resource` import 없음.
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 3 passed): (1) 시그니처·dataclass 모양(`FrozenInstanceError`, 위치 인자 거절, 모듈 기본 `None`). (2) `fresh_analysis_timer()`의 시계 기본값이 `AnalysisTimer()`와 같음. (3) 실제 `run_upload_job` 끝까지(`extract_and_chunk`만 patch): 훅 없음 SQL == 111 `process_upload_job(..., processor=p)` 직접 호출, 훅 있음 SQL == 111 `timer=AnalysisTimer()` 직접 호출, 둘 다 `DONE`·`_ACTIVITY` 빔, 콜백 0번.
  - 사소한 점(수용, 고치지 않음): 계약의 한 줄 docstring·주석을 110자 제한 때문에 두 줄로 나눴다(문구 동일). T1 테스트는 훅 없는 경로의 SQL 동일을 호출 인자 동일로 갈음한다(탐침 3으로 확인). 참고로 `capture_sql` 순서 비교는 SQLAlchemy가 세그먼트 INSERT를 묶는 방식이 같은 경로끼리도 실행 순서에 따라 달라질 수 있어(`RETURNING id` 유무) T3 `test_hooked_run_issues_the_same_sql`은 두 실행 조건을 맞추거나 이 차이를 감안해야 한다. **T2 시작 가능.**

### T2 종료 커밋과 오디오 삭제가 끝난 뒤 한 번 `finished`로 측정을 넘긴다
- 담당: Codex
- AC: AC-2, AC-1(진입 뒤 교체)
- 시작 조건: T1 커밋
- 테스트: unit — tests/test_analysis_hooks_finished.py::test_finished_follows_terminal_commit_and_cleanup, tests/test_analysis_hooks_finished.py::test_failures_finish_once_before_the_error_propagates, tests/test_analysis_hooks_finished.py::test_failed_cleanup_after_terminal_finishes_with_the_recommit, tests/test_analysis_hooks_finished.py::test_failed_final_cleanup_sends_nothing, tests/test_analysis_hooks_finished.py::test_finished_failure_leaves_the_job_unchanged, tests/test_analysis_hooks_finished.py::test_invalid_timing_skips_finished, tests/test_analysis_hooks_finished.py::test_hooks_swapped_mid_job_keep_the_first, tests/test_analysis_hooks_finished.py::test_timer_without_hooks_sends_nothing
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_hooks_fixtures.py, tests/test_analysis_hooks_finished.py
- 메모:
  - contract 4.3절 `_cleaned`·`_finish`, `process_*_job` 바깥 `finally`(`leave` 다음 `_finish`), `finalize_source` 삭제 뒤 `_cleaned`, `except` 경로 삭제 뒤 `_cleaned`. 6절 격리·로그(`"finished"`).
  - 8.2절 표 전부. 이 태스크에서는 `started`·`progress`가 아직 없으므로 **`finished` 이벤트와 측정·상태만** 대조하고 시계는 훅 없는 순서(111 `UP_WALL`·`YT_WALL`과 그 실패 시계)를 쓴다. T3이 8.2절 이벤트 전체와 `*_HOOK_WALL`로 이 테스트를 확장한다(같은 파일, T3 수정 파일에 포함).
  - `test_finished_follows_terminal_commit_and_cleanup`: `on_event`에서 새 세션으로 상태(`done`/`partial`), `DATA_ROOT/<id>` 없음, `_ACTIVITY` 빔을 확인. 넘긴 측정 == 그 뒤 `timer.timing()`.
  - `test_failures_finish_once_before_the_error_propagates`: 다운로드·추출·마무리 실패(parametrize), `pytest.raises`로 훅 없는 측정 실행과 같은 타입, `finished` 1번.
  - `test_invalid_timing_skips_finished`: 종료 시계 원시값 `-1` → `finished` 없음, 경고 1건, 문구에 `-1` 없음, 상태 `done`.
  - `test_hooks_swapped_mid_job_keep_the_first`: `run_upload_job`(in-memory `SessionLocal`) 중 `on_event` 대신 처리 함수 안에서 `ANALYSIS_HOOKS = B` → A만 `finished`, B 0번.
- 커밋: feat(analysis-hooks): hand the timing over once the job is committed and cleaned
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1180c02`. Claude 독립 검토 통과(조건 없음): `test_analysis_hooks_finished.py`+`test_analysis_hooks.py`+`test_analysis_timing*.py` 4개+`test_upload_pipeline.py`+`test_youtube_pipeline.py`+`test_resume.py`+`test_monitor.py`+`test_architecture.py` 137 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 498954b..1180c02` rc=0, 커밋 변경 파일 3개(`pipeline.py`, `analysis_hooks_fixtures.py`, `test_analysis_hooks_finished.py` 새 — 태스크 `수정 파일` 안, `monitor.py`·`api/*`·`scripts/*`·기존 도우미 무변경), 트레일러 `Task: 112-T2`·`Co-Authored-By: Codex`. RED 9 failed·2 passed(삭제 두 번 실패·훅 없는 측정기는 원래 미호출) → GREEN 11 passed → 회귀 208 passed → 전체 VERIFY 2327 passed·100%(TOTAL 7670문·1716분기, `pipeline.py` 381문·74분기)·`ruff`·`mypy`(114 files)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/112-T2-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-2·AC-1(진입 뒤 교체)·계약 4.3·6·8.2절 — `_cleaned`는 잠금 안 표시만, 부르는 곳은 `finalize_source`의 `remove_source_dir` 정상 반환 직후와 `process_youtube_job`·`process_upload_job` `except`의 삭제 직후·`raise` 앞. 두 `process_*_job` 바깥 `finally`가 `_ACTIVITY.leave(token)` 다음 `_finish()`. `_finish`는 잠금 안에서 훅·`_cleaned`·미발송을 보고 "보냄"을 먼저 표시한 뒤 잠금 밖 한 `try`에서 `timing()`+`hooks.finished`(`except Exception` → `"Analysis hook skipped finished for source %s"`, `exc_info` 없음). O6은 `except` 재커밋이 `terminal_ms`를 덮고 두 번째 삭제 뒤 한 번, 마지막 삭제 실패는 표시 없음 → 보내지 않고 삭제 예외 전파. 훅 없는 측정기·`timer=None`은 콜백 0. `src/`·`scripts/`의 `ANALYSIS_HOOKS` 대입은 정의 한 줄뿐(활성화 없음), 새 import·Protocol·dataclass 없음. C 드라이브 여유 51 GB.
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 8 passed): (1) 마무리 실패 경로에서 `finished`가 예외를 내도 원래 `ValueError`가 전파되고 경고 1건·`SECRET` 없음. (2) 다운로드·추출·마무리 실패와 YouTube 정상 네 경우 모두 `finished` 순간 새 세션 상태(`failed`/`done`)·`DATA_ROOT/<id>` 없음·장부 빔, 콜백 안에서 다른 스레드의 `timer.timing()`·`_ACTIVITY.enter/leave`가 `join(5)` 안에 끝남(잠금 없음), 넘긴 측정 == 그 뒤 `timing()`. (3) `_finish` 8스레드 동시 호출에도 `finished` 1번. (4) 처리 함수의 `KeyboardInterrupt`(BaseException)는 삭제 표시가 없어 콜백 0. (5) 훅 없는 `run_upload_job`은 `AnalysisTimer`를 `Mock(side_effect=AssertionError)`로 바꿔도 `done`.
  - 사소한 점(수용, 고치지 않음): `_finish`의 `source_id is None` 조건은 계약에 없지만 `_begin`이 항상 먼저 불려 동작 차이가 없고 타입 좁히기용이다. T2 테스트는 "그 순간" 확인(새 세션 상태·폴더·장부)을 정상·부분에서만 하고 실패 세 경우는 종료 뒤 상태로 확인한다(탐침 2로 순간 확인). T3이 8.2절 이벤트 열로 확장할 때 실패 경우에도 같은 `on_event` 순간 확인을 더하길 권한다(기대값 강화). `test_finished_failure_leaves_the_job_unchanged`는 SQL 순서 비교를 위해 `orchestrator.as_completed`를 `iter`로 고정한다(T1 검토 참고 사항과 같은 이유). **T3 시작 가능.**

### T3 첫 단계 커밋 뒤 `started`, 청크 결과 커밋 뒤 `progress`를 부른다
- 담당: Codex
- AC: AC-3
- 시작 조건: T2 커밋
- 테스트: unit — tests/test_analysis_hooks_progress.py::test_started_once_after_the_first_stage_commit, tests/test_analysis_hooks_progress.py::test_progress_after_the_chunk_commit_counts_done_chunks, tests/test_analysis_hooks_progress.py::test_unmeasured_start_or_progress_is_skipped, tests/test_analysis_hooks_progress.py::test_chunk_count_survives_a_failed_chunk_clock, tests/test_analysis_hooks_progress.py::test_callback_failures_do_not_stop_the_next, tests/test_analysis_hooks_progress.py::test_hooked_run_issues_the_same_sql, tests/test_analysis_hooks_finished.py(8.2절 이벤트 전체로 확장)
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_hooks_fixtures.py, tests/test_analysis_hooks_progress.py, tests/test_analysis_hooks_finished.py
- 메모:
  - contract 4.1절(`_stage` 첫 호출 → `started`, 새 시계 호출 없음), 4.2절(`_TimedExecutor` 완료 콜백 항상 등록·완료 수·등록 수, `_chunks_committed`, 시계 호출 순서), 6절.
  - **111 측정 불변**: `tests/test_analysis_timing_chunks.py`를 고치지 않고 통과해야 한다(시작 시계 실패 청크는 여전히 시간 없음, `chunk_wall_seconds` 규칙 그대로). 훅 없는 측정기는 `progress` 시계를 읽지 않는다.
  - 8.3절 표 전부. `started`·`progress` 순간의 커밋 상태는 `on_event`에서 새 세션으로 확인.
  - `test_hooked_run_issues_the_same_sql`: `capture_sql`로 훅 있는 측정 실행 == 훅 없는 측정 실행(같은 시드, 시계 값만 다름).
  - T2 테스트를 `*_HOOK_WALL`·8.2절 이벤트 열 전체로 바꾼다(기대값 강화만, 검사 삭제 금지).
- 커밋: feat(analysis-hooks): announce the first stage commit and the chunk commit
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7a87891`. Claude 독립 검토 통과(조건 없음): `test_analysis_hooks_progress.py`+`test_analysis_hooks_finished.py`+`test_analysis_hooks.py`+`test_analysis_timing*.py` 4개+`test_upload_pipeline.py`+`test_youtube_pipeline.py`+`test_resume.py`+`test_monitor.py`+`test_architecture.py` 146 passed(`--no-cov`), 변경 네 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 0be1092..7a87891` rc=0, 커밋 변경 파일 4개(`pipeline.py`, `analysis_hooks_fixtures.py`, `test_analysis_hooks_finished.py`, `test_analysis_hooks_progress.py` 새 — 태스크 `수정 파일` 안, `monitor.py`·`api/*`·`scripts/*`·111·110 도우미 무변경), 트레일러 `Task: 112-T3`·`Co-Authored-By: Codex`. RED 19 failed·1 passed → GREEN 20 passed → 회귀 208 passed → 전체 VERIFY 2336 passed·100%(TOTAL 7708문·1724분기, `pipeline.py` 419문·82분기)·`ruff`·`mypy`(114 files)·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/112-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-3·계약 4.1·4.2·6·8.2·8.3절 — `_stage`는 잠금 안에서 첫 호출 여부만 표시하고 잠금 밖 `_record_time` 반환값(새 시계 호출 없음)이 있을 때만 `started`, 시계 실패 시 111 경고 1건뿐. `_TimedExecutor.submit`은 시작 시계 성공과 무관하게 완료 콜백을 붙이고 (a) 청크 시간·(b) 완료 수(`not cancelled() and exception() is None`)를 각각 `except Exception`(`"chunk_wall"`)으로 나눴으며, 등록 성공 뒤에만 `_registered`를 센다. `_chunks_committed`는 `process_chunks` 정상 반환 직후·`finalize_source` 앞, 훅·`_submitted`(팩토리 실패 시 `None`)==`_registered`를 잠금 안에서 본 뒤 잠금 밖에서 시계(`"progress"` 111 문구)와 `hooks.progress`(`"Analysis hook skipped progress …"`)를 각각 감싼다. 훅 없는 측정기는 시계를 읽지 않는다. 추가 SQL 없음(`test_hooked_run_issues_the_same_sql`은 `as_completed`를 `iter`로 고정해 SQL·행 전체 비교). T2 테스트는 `*_HOOK_WALL`·8.2절 이벤트 열로 확장했고 검사 삭제 없음, T2 검토 권고대로 실패 세 경로에도 `finished` 순간 새 세션 상태·폴더·장부 확인을 더했다. `src/`·`scripts/`의 `ANALYSIS_HOOKS` 대입은 정의 한 줄뿐(활성화 없음).
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 8 passed): (1) 실제 `ThreadPoolExecutor(4)`로도 `progress` 완료 수 == DB `DONE` 청크 수 2(`shutdown(wait=True)` 뒤 콜백 완료). (2) `failing_second_processor` 완료 수 1 == DB `DONE` 1. (3) 팩토리 감싸기 실패(원래 팩토리 반환, `_submitted is None`) → `progress` 없음·시계 미호출, `started`·`finished`는 있음. (4) `add_done_callback` 실패 → 등록 수 불일치로 `progress` 없음, `SECRET` 없음. (5) 훅 없는 측정 실행의 벽시계 호출 수 == 111 `UP_WALL` 4회, 뒤이은 `_chunks_committed()`도 시계 미호출. (6) `started`·`progress` 콜백 안에서 다른 스레드의 `_ACTIVITY.enter/leave`·측정기 잠금 획득이 `join(5)` 안에 끝남. (7) 두 분석 동시(`Barrier`, 스레드 풀)에서 각자 자기 `sid` 이벤트 셋만, 완료 수 2. (8) `_stage` 8스레드 동시 호출에도 `started` 1번.
  - 사소한 점(수용, 고치지 않음): 완료 수 확인 실패도 경고 단계 `"chunk_wall"`을 쓰는 것은 계약 4.2절 그대로다. 목록에 없는 `test_failed_future_inspection_does_not_lose_chunk_time`은 (a)·(b) 분리를 확인하는 추가 테스트로 수정 파일 안이다. O6·삭제 두 번 실패 경로의 콜백 순간 상태 확인은 없지만 이벤트 열·`terminal_ms`로 확인된다. **T4 시작 가능.**

### T4 녹화 종료는 새 분석으로, 녹화 복구·재시작 복구는 측정기 없이 돈다
- 담당: Codex
- AC: AC-4
- 시작 조건: T3 커밋
- 테스트: unit — tests/test_analysis_hooks_monitor.py::test_no_hooks_keeps_the_monitor_calls_unchanged, tests/test_analysis_hooks_monitor.py::test_recording_end_hands_a_timer_factory_to_finish_monitor, tests/test_analysis_hooks_monitor.py::test_finished_recording_builds_the_timer_for_the_upload_job, tests/test_analysis_hooks_monitor.py::test_recorded_analysis_runs_every_callback, tests/test_analysis_hooks_monitor.py::test_missing_recording_has_no_callbacks, tests/test_analysis_hooks_monitor.py::test_recovery_paths_never_time_an_analysis
- 수정 파일: src/setlister/ingest/monitor.py, tests/analysis_hooks_fixtures.py, tests/test_analysis_hooks_monitor.py
- 메모:
  - contract 3.2절(정정판, spec AC-4 우선). **측정기는 늦게(lazy) 만든다**: `run_monitor`는 `pipeline.ANALYSIS_HOOKS is None`이면 지금 그대로 위치 인자 5개, 아니면 `timer_factory=pipeline.fresh_analysis_timer`만 더 넘긴다(측정기를 만들지 않음). `finish_monitor`는 키워드 `timer_factory: Callable[[], pipeline.AnalysisTimer | None] | None = None`을 받고, **기존 녹화 검사 한 줄 뒤** 정상 분기의 `session.commit()` 다음·`try` 앞에서만 `timer = None if timer_factory is None else timer_factory()`, `try` 안에서 `timer is None`이면 지금 호출, 아니면 `…, timer=timer)`. 녹화 검사를 다시 하거나 옮기지 않는다(`exists()`·`stat()` 추가 호출 금지). 없음·0바이트 분기는 팩토리를 건드리지 않는다.
  - `monitor.py`는 새 import 없음(기존 `pipeline`·`Callable`). `pipeline.py`는 이 태스크에서 바꾸지 않는다. `recover_monitors*`·`check_window`·`resume.py` 무변경.
  - 8.4절 `run_monitor`·`finish_monitor` 직접(정상·팩토리 `None`)·녹화 없음/0바이트·복구 행. `run_monitor`는 `tests/test_monitor.py`의 가짜 `popen`(즉시 종료, `poll()`이 0)·`sleep`·`clock` 방식을 도우미에 따로 둔다(그 파일 import 금지).
  - `test_missing_recording_has_no_callbacks`: 없음·0바이트 parametrize, 훅 설치, 팩토리 `Mock(side_effect=AssertionError)`를 `finish_monitor`에 직접 넘겨 팩토리 0번·콜백 0·`failed`·알림 1건·폴더 없음. `run_monitor`(훅 있음, 녹화 안 씀)도 같은 결과.
  - `test_recovery_paths_never_time_an_analysis`: 훅 설치 뒤 `recover_monitors_on_startup`(**정상 녹화 파일을 둔 상태**, 스레드 `join`)·`resume.reprocess_sources`(업로드 재시도·남은 청크 두 경로) — `pipeline.fresh_analysis_timer`·`AnalysisTimer`를 `Mock(side_effect=AssertionError)`로 바꿔 통과, 콜백 0, `process_upload_job` 목 kwargs에 `timer` 없음.
  - 커버리지: `finish_monitor`의 `timer_factory is None`/아님, 팩토리 반환 `None`/측정기, `run_monitor`의 훅 있음/없음 네 분기를 위 테스트가 모두 지난다.
  - 기존 `tests/test_monitor.py`·`tests/test_resume.py`·`tests/test_startup_recovery.py` 무수정 통과.
- 커밋: feat(analysis-hooks): time a finished recording as a fresh analysis
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`19d55fa`. Claude 독립 검토 통과(조건 없음): `test_analysis_hooks_monitor.py`+`test_analysis_hooks.py`+`test_analysis_hooks_finished.py`+`test_analysis_hooks_progress.py`+`test_monitor.py`+`test_resume.py`+`test_startup_recovery.py`+`test_upload_pipeline.py`+`test_architecture.py` 117 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(114 files) 통과, `agent_scope.py --range e75d10d..19d55fa` rc=0, 커밋 변경 파일 3개(`monitor.py`, `analysis_hooks_fixtures.py`, `test_analysis_hooks_monitor.py` 새 — 태스크 `수정 파일` 안, `pipeline.py`·`resume.py`·`api/*`·`scripts/*`·기존 테스트 무변경), 트레일러 `Task: 112-T4`·`Co-Authored-By: Codex`. RED 6 failed·4 passed(`timer_factory` 미지원·전달·콜백 누락, 기존 동작 보존 사례는 원래 통과) → GREEN 10 passed → 회귀 208 passed → 전체 VERIFY 2346 passed·100%(TOTAL 7713문·1728분기)·`ruff`·`mypy`·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/T4-*.log`, `112-T4.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-4·계약 3.2(정정판)·8.4절 — `finish_monitor`는 마지막 키워드 전용 `timer_factory`(기본 `None`)만 더했고 녹화 검사 한 줄은 그대로 한 번(추가 `exists()`·`stat()` 없음), 없음·0바이트 분기는 팩토리를 읽지도 부르지도 않는다. 정상 분기의 `QUEUED` 커밋 다음·`try` 앞에서만 팩토리를 부르고 `None`이면 지금 호출, 측정기면 `timer=`만 더한다. `run_monitor`는 `pipeline.ANALYSIS_HOOKS is None`이면 위치 인자 5개 그대로, 아니면 `timer_factory=pipeline.fresh_analysis_timer`만 넘기고 측정기를 만들지 않는다(lazy). `recover_monitors_on_startup`·`recover_monitors`·`check_window`·`resume.py` 무변경 — 복구 경로는 `timer_factory` 없이 `finish_monitor`를 부른다. 새 import 없음. `src/`·`scripts/`의 `ANALYSIS_HOOKS` 대입은 정의 한 줄뿐(활성화 없음). 테스트는 `forbidden_timer`(팩토리·생성자 `Mock(side_effect=AssertionError)`, 종료 시 미호출 단언)로 없음·0바이트(직접·`run_monitor` 둘 다)·복구 두 경로의 팩토리 0번·콜백 0을, 훅 없음 `run_monitor`의 위치 인자 5개·`process_upload_job` kwargs `{"processor": p}`를 확인한다. 정상 분기 팩토리 순간 트랜잭션 종료·`QUEUED`도 확인. C 드라이브 여유 50 GB.
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 3 passed): (1) 훅 설치 + 정상 녹화 + **실제** `process_upload_job`으로 `recover_monitors_on_startup` 끝까지(`join(5)` 뒤 스레드 종료) → `DONE`·콜백 0·팩토리/생성자 미호출. (2) 훅 없음 + 실제 `run_monitor` 끝까지 → `DONE`·팩토리/생성자 미호출. (3) 팩토리가 예외를 내면 `try` 밖이라 그대로 전파되고 `process_upload_job` 미호출.
  - 사소한 점(수용, 고치지 않음): 탐침 3처럼 팩토리 예외는 `try` 밖에서 전파돼 소스가 `QUEUED`로 남지만, 계약 3.2절이 팩토리 호출을 `try` 앞에 둔 그대로이고 실제 팩토리 `fresh_analysis_timer`는 전역 한 번 읽기와 필드 대입뿐인 `AnalysisTimer(hooks=…)` 생성이라 운영에서 실패할 길이 없다. 도우미 `run_recording`의 `sleep=Mock(side_effect=AssertionError)`는 가짜 `popen`이 즉시 끝나 `sleep`이 불리지 않음을 함께 보장한다. **T5 시작 가능.**

### T5 콜백과 병합 전 읽기가 잠금을 쥐지 않고 분석끼리 섞이지 않는다
- 담당: Codex
- AC: AC-5
- 시작 조건: T4 커밋
- 테스트: unit — tests/test_analysis_hooks_isolation.py::test_pre_merge_read_does_not_hold_the_timer_lock, tests/test_analysis_hooks_isolation.py::test_callbacks_run_without_pipeline_locks, tests/test_analysis_hooks_isolation.py::test_concurrent_analyses_get_only_their_own_callbacks, tests/test_analysis_hooks_isolation.py::test_callbacks_carry_no_private_values, tests/test_analysis_hooks_isolation.py::test_hooks_are_never_registered_and_imports_stay_inside_ingest
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_hooks_fixtures.py, tests/test_analysis_hooks_isolation.py
- 메모:
  - contract 7절 `_pre_merge`(읽기는 잠금 밖, 저장만 잠금 안). 111 `tests/test_analysis_timing_pre_merge.py` 무수정 통과(SQL·행·실패 결과 같음).
  - `test_pre_merge_read_does_not_hold_the_timer_lock`은 T5 변경 전 코드에서 **실패해야 한다**(RED 원문 보존): 8.5절 `before_cursor_execute` 방식, `join(5)`.
  - `test_callbacks_run_without_pipeline_locks`: 세 콜백 안에서 다른 스레드로 `timer.timing()`·`_ACTIVITY.enter(None)`/`leave`, `join(5)`.
  - `test_concurrent_analyses_get_only_their_own_callbacks`: 8.5절 동시 행, `Barrier` 5초.
  - `test_callbacks_carry_no_private_values`: 이벤트 인자 타입(`int`·`AnalysisTiming`)과 `json.dumps`(측정은 `model_dump(mode="json")`)에 `SECRET` 없음.
  - `test_hooks_are_never_registered_and_imports_stay_inside_ingest`: contract 1절 세 구조 규칙(`ast`, `src/`·`scripts/`).
- 커밋: refactor(analysis-hooks): read pre-merge spans outside the timer lock
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`0583088`. Claude 독립 검토 통과(조건 없음): `test_analysis_hooks_isolation.py`+`test_analysis_hooks.py`+`test_analysis_hooks_finished.py`+`test_analysis_hooks_progress.py`+`test_analysis_hooks_monitor.py` 40 passed, 공통 회귀 16개 파일 208 passed(둘 다 `--no-cov`), 변경 두 파일 `ruff check`·`ruff format --check`·전체 `mypy`(114 files) 통과, `agent_scope.py --range dd46c80..0583088` rc=0, 커밋 변경 파일 2개(`pipeline.py`, `test_analysis_hooks_isolation.py` 새 — 태스크 `수정 파일` 안, 도우미는 바꿀 필요 없어 무변경, `monitor.py`·`api/*`·`scripts/*`·111·110 테스트와 도우미 무변경(`d1dd503..0583088` diff 없음)), 트레일러 `Task: 112-T5`·`Co-Authored-By: Codex`. RED 1 failed(`[False] != [True]` — 다른 스레드의 장부 진입이 두 분석 활성 상태에서 측정기 `_lock`을 잡으려다 막힘) → GREEN 5 passed → 회귀 208 passed → 전체 VERIFY 2351 passed·100%(TOTAL 7714문·1728분기, `pipeline.py` 420문·82분기)·`ruff`·`mypy`·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/112-T5-*.log`, `112-T5.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-5·계약 1·7·8.5절 — `_pre_merge`가 계약 7절 코드 그대로(SELECT·실패 `None`·111 경고 문구는 잠금 밖, 저장만 잠금 안). RED 근거가 맞다: `_ActivityLedger.enter`는 활성 분석이 둘 이상이면 각 측정기 `_lock`을 잡으므로 옛 코드에서 SELECT 동안 장부 진입이 막힌다. 콜백 세 개 안의 `timer.timing()`·장부 진입이 `join(5)` 안에 끝나고, 두 엔진·`Barrier(5초)` 동시 업로드가 자기 `sid`·`started → progress → finished`·자기 청크 수만 받으며, 이벤트 인자 `int`·측정 `AnalysisTiming`·JSON에 `SECRET` 없음. 구조 테스트(`ast`, `src/`·`scripts/`)가 `ANALYSIS_HOOKS` 대입 정의 한 줄뿐(활성화 없음, `git grep`으로도 `pipeline.py:325` 하나), `finalize_source(…, timer=…)`가 `_extract_chunks_and_finish` 안 한 곳뿐, `pipeline.py`·`monitor.py` import에 `setlister.pipeline`·`tracking`·`api`·`resource`·`inspect` 없음을 확인한다. C 드라이브 여유 52 GB.
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 5 passed): (1) 병합 전 SELECT 순간 다른 스레드가 측정기 `_lock`을 직접 잡음 — 새 코드 성공, 옛 `_pre_merge`로 바꾸면 실패(RED 재현). (2) 새·옛 `_pre_merge`의 `timing()` 전체가 같음(`pre_merge` 비어 있지 않음). (3) `_read_pre_merge`가 `SECRET` 예외를 내면 그 순간 잠금이 비어 있고 `pre_merge is None`, 111 경고 1건뿐, 로그에 `SECRET` 없음. (4) 실제 `ThreadPoolExecutor(4)` 청크 실행 + 세 분석 동시(`Barrier(3)`)에서 각자 자기 `sid` 이벤트 셋·청크 시간 2개.
  - 사소한 점(수용, 고치지 않음): 계약 8.5절의 "콜백 인자 타입"은 `progress`의 두 정수와 `started`의 시각을 `int`로만 확인하고 `None` 허용은 타입 힌트(`mypy`)가 맡는다. 동시 테스트는 source id를 가르려고 두 번째 엔진에 대기 행을 하나 더 만든다(`upload(count=2)`). **T1~T5 모두 커밋·검토 완료 — 112 spec-verify 시작 가능.**

## 태스크 뒤 (112 밖)

spec.md "범위 밖" F1~F7과 "후속 이슈" FU-1~FU-3을 그대로 따른다. 특히 **F1 훅 구현과 F2 등록은 한 스펙에서 함께**, F3(artifact·`artifact_uploads=True`)은 106 C2 사용자 결정 뒤 F1·F2와 같은 변경으로만 켠다. 112 Done이어도 101 G-Z5는 닫혀 있다.
