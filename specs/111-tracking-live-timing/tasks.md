# 111 태스크

이 스펙의 태스크는 T1~T5이다. 제품 파일은 `src/setlister/ingest/pipeline.py`(총괄 배정)와 `src/setlister/pipeline/live_facts.py`(새) 둘만,
테스트는 `tests/analysis_timing_fixtures.py`(새)·`tests/test_analysis_timing.py`·`tests/test_analysis_timing_chunks.py`·`tests/test_analysis_timing_pre_merge.py`·`tests/test_analysis_timing_resource.py`·`tests/test_live_facts.py`(모두 새, unit)만 바꾼다.
측정기를 만드는 제품 코드·훅·기록기 배선·`resume`/`monitor`/`api` 변경·실제 자원 읽기 함수·Dev·인식 활성화는 spec.md "범위 밖" F1~F8이다. **기록은 켜지 않고 101 G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~7절에서 **그대로 복사**한다. 8절은 범위가 아니다.
- 기준: `27a52cd`(110 Done) 위 111 설계 커밋. spec.md "결정 기록"(측정기는 `pipeline.py`, 조립은 `live_facts.py`, 110 모듈 무변경, 팩토리 감싸기, 청크 설정 명시 전달, 자원은 결측 우선, 체크포인트·장치 결측)을 따른다.
  **미결 사항 없음 — T1부터 순서대로 시작한다.** spec F1~F3은 다음 단계 결정이며 이 태스크들을 막지 않는다.
- **수정 파일이 아닌 것**: `ingest/pipeline.py` 밖의 `src/setlister/ingest/*`(`orchestrator.py`·`resume.py`·`monitor.py`·`ffmpeg.py`·`retry.py`), `src/setlister/api/*`·`db/*`·`tracking/*`·`segmentation/*`·`recognition/*`,
  `src/setlister/pipeline/analysis_snapshot.py`·`segment_facts.py`·`segment_audit.py`·`recognition_facts.py`, `scripts/*`, 기존 테스트와 도우미(`tests/analysis_snapshot_fixtures.py`·`tests/tracking_payload_fixtures.py`·`tests/segment_facts_fixtures.py`는 import만),
  `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_upload_pipeline.py tests/test_youtube_pipeline.py tests/test_resume.py tests/test_startup_recovery.py tests/test_monitor.py tests/test_local_recognition_pipeline.py tests/test_notifications.py tests/test_architecture.py tests/test_analysis_snapshot.py tests/test_analysis_snapshot_facts.py tests/test_analysis_snapshot_artifacts.py`를 고치지 않은 채 통과시킨다.
- 테스트 티어: 새 파일 모두 `pytestmark = pytest.mark.unit`(in-memory SQLite, 가짜 시계, `InlineExecutor`·`ThreadPoolExecutor`). 파일 DB·`data/`·`.env`·네트워크·서브프로세스·실제 ffmpeg·PANNs·`ProcessPoolExecutor`·`TestClient`·`time.sleep` 없음.
  공통 입력은 `tests/analysis_timing_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지, 110처럼 `from analysis_timing_fixtures import …`). 원문 자리에는 합성 `SECRET`만 넣는다.
- 수 비교: 계산된 float는 `pytest.approx(…, abs=1e-9, rel=0)`, 옮긴 값·정수·문자열·`None`·결측 이유는 `==`.
- 백엔드 VERIFY: `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. 실제 DB·`data/`·`.env`·네트워크·포트·e2e를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·`# pragma: no cover`(새 코드) 금지. 새 pydantic 모델은 `AnalysisTiming`·`ChildUsage` 둘. 로그는 contract 6절 문구만. 측정기는 세션에 쓰기·`commit`·`flush`·`rollback`을 하지 않는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 새 분석의 단계 커밋·종료 시각을 실패 없이 잰다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_analysis_timing.py::test_youtube_run_records_each_stage_after_its_commit, tests/test_analysis_timing.py::test_upload_run_has_no_download_stage, tests/test_analysis_timing.py::test_failures_end_at_the_failed_commit, tests/test_analysis_timing.py::test_terminal_is_the_last_terminal_commit, tests/test_analysis_timing.py::test_clock_failure_leaves_the_job_unchanged, tests/test_analysis_timing.py::test_untimed_run_is_unchanged, tests/test_analysis_timing.py::test_classifier_identity
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_timing_fixtures.py, tests/test_analysis_timing.py
- 메모:
  - contract 2절 `AnalysisTiming`(모든 필드, 기본 `None`)·`EpochMs`·`Seconds`, 3절 `utc_now_ms`·`AnalysisTimer`(`children_usage`·`resource_supported`는 받아 두기만, 쓰는 것은 T4)·`timing()`·`_begin`·`_stage`·`_terminal`, 계측 지점 표의 T1 행, 6절 실패 허용·잠금·로그.
  - 시그니처: `process_youtube_job`·`process_upload_job`·`finalize_source`에 키워드 `timer: AnalysisTimer | None = None`, `_extract_chunks_and_finish`에 `timer`. `run_*_job`은 그대로.
  - 도우미(contract 7.1): `T0`·`SECRET`·`CREATED`, `pipeline_db`, `add_queued_source`, `ticking`, `InlineExecutor`, `chunk_plan`, `two_chunk_processor`, `failing_second_processor`, `YT_WALL`·`UP_WALL`·`MONO`.
  - 7.2절 단계·종료·시계 예외·측정기 없음·분류기 행. `test_failures_end_at_the_failed_commit`은 다운로드·추출·마무리 실패 셋(parametrize 가능), 예외 전파는 `pytest.raises`로 측정기 없는 실행과 같은 타입.
  - `test_clock_failure_leaves_the_job_unchanged`: 같은 시드를 측정기 없이 돌린 DB 행(상태·청크·구간·트랙)과 `==`, `caplog` 경고 1건, 문구에 `SECRET`·숫자 시각 없음.
  - `test_untimed_run_is_unchanged`: `capture_sql`(110 도우미를 import) 결과가 측정기 유무로 같다.
- 커밋: feat(analysis-timing): time each stage commit of a fresh analysis
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9f4b46e`. Claude 독립 검토 통과(조건 없음): `test_analysis_timing.py`+업로드·YouTube·resume·architecture·110 AC-5 93 passed(`--no-cov`), 변경 세 파일 `ruff check`·전체 `mypy` 통과, 변경 파일 3개(태스크 `수정 파일`과 같음), `agent_scope.py --range 27a52cd..9f4b46e` rc=0, 트레일러 `Task: 111-T1`·`Co-Authored-By: Codex`, 새 import는 계약 1절 허용 목록 안(`setlister.pipeline`·`setlister.tracking`·`resource`·`inspect`·`os.environ` 새 읽기 없음), `run_*_job`·`resume.py`·`monitor.py`·`api/*` 무변경, 의존성·락파일 무변경. RED(`AnalysisTimer` 없음 AttributeError 12 failed)·GREEN 12 passed(1차 2 failed 원문 보존)·기존 11파일 136 passed·전체 VERIFY 2275 passed·100%(TOTAL 7462문·1672분기, `pipeline.py` 203문·40분기)·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/111-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-1 — 계측 지점이 계약 3절 표 순서와 같다(`_begin`은 `_get_source_or_raise` 뒤·`try` 앞, 단계는 각 `commit()` 직후, `finalize`는 `merge_stored_segments` 앞 진입, `_terminal`은 마지막 `commit()` 직후·`remove_source_dir` 앞, except 경로도 같음). YouTube 테스트가 시계 호출마다 직전 커밋 상태(`DOWNLOADING`·`EXTRACTING_AUDIO`·`SEGMENTING`·`SEGMENTING`·`DONE`)를 대조해 "커밋 직후"를 증명한다. 7.2절 정상 두 가지·실패 세 가지(측정기 없는 실행과 같은 `RuntimeError`·`FAILED`)·O6 두 번째 커밋 `+95000`·시계 예외(DB 행 `==`, 경고 1건 정확 문구, `exc_info` 없음, `SECRET` 없음)·측정기 없음 SQL `==`·분류기 세 가지가 계약값과 같다. 실패 측정은 그 칸만 비우고 뒤 단계를 지우지 않는다.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 합성 in-memory 행만, 6 passed): (1) 정상·마무리 실패 모두 종료 시계 호출 때 오디오 폴더가 남아 있고 바로 다음이 `remove_source_dir`. (2) except 경로의 종료 시계 예외에도 원래 예외(`ValueError("orig")`)가 전파되고 폴더 삭제·`FAILED` 그대로, `terminal_ms=None`. (3) `functools.partial` 처리 함수는 `classifier=None`, 측정기 둘이 서로 섞이지 않음. (4) 측정기 없는 실행(= resume 경로)은 `_stage`·`_terminal`을 한 번도 부르지 않음. (5) 계약 밖 시계 값(`-1`)은 분석을 바꾸지 않고 `timing()`에서만 검증 오류.
  - 사소한 점(수용, T4·F1 참고): `children_usage`가 계약 `ChildUsageReader | None` 대신 `Callable[[], object] | None`이다(`ChildUsage`가 T4 모델이라 임시) — **T4에서 계약 타입으로 바꿔야 한다**. `SegmentSpan`은 기존 `setlister.segmentation.spans` import 줄에 더했다(계약 2절 필드에 필요, 새 모듈 아님). 정의 밖 시계 값이면 `timing()`이 `ValidationError`를 낸다(분석 흐름 밖, F1 훅이 넓게 잡아야 함). `test_untimed_run_is_unchanged`는 완료된 Future 동률 순서를 `as_completed=iter`로 고정한다(테스트 한정). 목록 밖 `test_bad_classifier_metadata_and_terminal_clock_are_isolated`는 `_begin` 예외 분기 커버리지용. **T2 시작 가능.**

### T2 청크 제출부터 결과까지와 실제 적용된 청크 설정을 잰다
- 담당: Codex
- AC: AC-2
- 시작 조건: T1 커밋
- 테스트: unit — tests/test_analysis_timing_chunks.py::test_chunk_wall_is_submit_to_result_in_submission_order, tests/test_analysis_timing_chunks.py::test_failed_chunk_still_has_a_wall_time, tests/test_analysis_timing_chunks.py::test_missing_chunk_result_clears_all_walls, tests/test_analysis_timing_chunks.py::test_chunk_settings_are_the_values_passed, tests/test_analysis_timing_chunks.py::test_workers_only_for_the_production_factory, tests/test_analysis_timing_chunks.py::test_concurrent_analyses_do_not_mix
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_timing_fixtures.py, tests/test_analysis_timing_chunks.py
- 메모:
  - contract 4.1절 `CHUNK_SECONDS`·`CHUNK_OVERLAP_SECONDS`·`_PRODUCTION_CHUNK_EXECUTOR_FACTORY`·`_TimedExecutor`·`_chunk_settings`·`_executor_factory`. `orchestrator.py`는 고치지 않는다.
  - `_TimedExecutor.submit`은 `def submit[**P, T](self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> Future[T]`. 측정 실패는 그 청크 값만 비운다.
  - `test_chunk_settings_are_the_values_passed`(두 호출 형태 모두, parametrize 가능): 측정기 있음 → 목의 `call_args == call(audio_path, chunks_dir, chunk_seconds=600, overlap_seconds=15)`, `(CHUNK_SECONDS, CHUNK_OVERLAP_SECONDS) == setlister.ingest.ffmpeg.extract_and_chunk.__defaults__ == (600, 15)`, 측정 `600.0`·`15.0`. 추출 실패 시 `None`(`_chunk_settings`는 정상 반환 뒤에만). 측정기 없음 → `call_args == call(audio_path, chunks_dir)`, `call_args.kwargs == {}`.
  - 설계 수정(2026-12-23, 1차 STOPPED 해소): 측정기 없는 호출은 **위치 인자 두 개 그대로**다(contract 4.1). 기존 `tests/test_resume.py:135`를 포함한 회귀 136건은 고치지 않고 그대로 통과해야 한다. 수정 파일 목록은 위 세 개 그대로다(`tests/test_resume.py` 등 기존 테스트 수정 금지).
  - `test_concurrent_analyses_do_not_mix`: 엔진 둘·스레드 둘·`ThreadPoolExecutor`, 7.2절 격리 행. `Barrier` 시간 제한(예 5초)을 둬 교착 시 실패한다.
- 커밋: feat(analysis-timing): time each chunk from submission to result
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`4ec1f67`. Claude 독립 검토 통과(조건 없음): `test_analysis_timing_chunks.py`+`test_analysis_timing.py`+업로드·YouTube·resume·startup recovery·monitor·architecture·110 AC-5 130 passed(`--no-cov`), `pipeline.py`·새 테스트 `ruff check`·`mypy` 통과, `agent_scope.py --range 9f4b46e..4ec1f67` rc=0, 변경 파일 2개(태스크 `수정 파일` 안. `analysis_timing_fixtures.py`는 기존 도우미로 충분해 무변경), 트레일러 `Task: 111-T2`·`Co-Authored-By: Codex`, 새 import는 `Future`뿐(계약 1절 허용), `orchestrator.py`·`resume.py`·`monitor.py`·`api/*`·의존성·락파일 무변경. 계약 4.1 대조: 제출 번호는 안쪽 `submit` 성공 뒤 매김(합성 probe: 안쪽 `submit` 예외는 그대로 전파, 제출 수 불변), 실패 청크도 완료 콜백으로 시간이 있음, 시작·끝 시계 예외(`MONO` 3·4번째) → 전체 `None`·경고 1건(값 없음), 역순 완료(`Event`)에도 번호 순 `(50.0, 7.5)`, 측정기 없음 → 위치 인자 두 개·`kwargs == {}`·팩토리 객체 그대로, 측정기 있음 → 키워드 `600`·`15`이고 추출 성공 뒤에만 `600.0`·`15.0`, `_PRODUCTION_CHUNK_EXECUTOR_FACTORY is CHUNK_EXECUTOR_FACTORY`(모듈 로드 때)이며 동일성일 때만 작업자 2, 콜백은 잠금 밖에서 등록되어 교착 없음, 두 분석 동시 실행(`Barrier` 5초) 격리. 1차 STOPPED(`tests/test_resume.py:135` 3건)는 dc4ed28 계약 수정으로 해소, 재시도 RED 8 failed → GREEN 8 passed·회귀 136 passed·전체 VERIFY 2283 passed·100%(TOTAL 7522문·1678분기, `pipeline.py` 263문·46분기)·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/111-T2-retry-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 사소한 점(수용, 고치지 않음): 취소된 Future도 완료 콜백이 불려 시간이 남는다(합성 probe `(3.0, 1.0)`). `process_chunks`는 `cancel_futures`를 쓰지 않고 `with` 종료가 `shutdown(wait=True)`라 지금 경로에서는 생기지 않는다. 격리 테스트는 계약 7.1대로 청크 시간 개수와 단계 시각만 본다(값 대조 없음). **T3 시작 가능** — T3는 T1 `test_untimed_run_is_unchanged`의 SQL 단언만 바꾼다(태스크 T3 메모).

### T3 병합 직전 구간을 읽어 둔다
- 담당: Codex
- AC: AC-3
- 시작 조건: T2 커밋
- 테스트: unit — tests/test_analysis_timing_pre_merge.py::test_pre_merge_is_the_merge_input, tests/test_analysis_timing_pre_merge.py::test_pre_merge_adds_one_select_without_private_columns, tests/test_analysis_timing_pre_merge.py::test_pre_merge_failure_is_none_and_the_job_finishes, tests/test_analysis_timing_pre_merge.py::test_untimed_finalize_reads_nothing_extra
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_timing_fixtures.py, tests/test_analysis_timing_pre_merge.py, tests/test_analysis_timing.py
- 메모:
  - contract 4.2절 `_read_pre_merge`·`_pre_merge`. `finalize_source` 첫 줄에서 `_stage("finalize")` 다음, `merge_stored_segments` 앞.
  - `test_pre_merge_is_the_merge_input`: 업로드 + `two_chunk_processor` → `pre_merge == (singing 0–5 0.3, singing 8–15 0.8, singing 13–20 0.8)`(모델 `panns@1`), 병합 뒤 DB 구간은 1개(0–20). 마무리 전에 실패하면 `None`.
  - `test_pre_merge_adds_one_select_without_private_columns`: 측정기 있는 실행의 캡처 SQL = 측정기 없는 실행 + `segments` SELECT 1개, 그 문장에 `audio_path`·`title`·`source_url`·`channel_name`·`note`·`artist` 없음.
  - `test_pre_merge_failure_is_none_and_the_job_finishes`: `patch.object(pipeline_module, "_read_pre_merge", side_effect=RuntimeError())` → `pre_merge is None`, 상태 `done`, 경고 1건.
  - T1 `test_untimed_run_is_unchanged`의 SQL 단언을 "측정기 쪽 = 측정기 없음 + `segments` SELECT 1개(마무리 첫 SELECT 자리)"로 바꾼다(이 태스크가 고치는 유일한 기존 111 테스트).
- 커밋: feat(analysis-timing): keep the segment rows a finalize merges
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`76534ad`. Claude 독립 검토 통과(조건 없음): `test_analysis_timing_pre_merge.py`+`test_analysis_timing.py`+`test_analysis_timing_chunks.py`+업로드·resume·startup recovery·architecture·110 AC-5 102 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy` 통과, `agent_scope.py --range 4ec1f67..76534ad` rc=0, 변경 파일 3개(태스크 `수정 파일` 안. `analysis_timing_fixtures.py`는 무변경), 트레일러 `Task: 111-T3`·`Co-Authored-By: Codex`, 새 import는 `sqlalchemy.select`·`SegmentRecord`뿐(계약 1절 허용), `orchestrator.py`·`resume.py`·`monitor.py`·`api/*`·`db/*`·의존성·락파일 무변경. RED 5 failed·1 passed → GREEN 6 passed·회귀 136 passed·전체 VERIFY 2288 passed·100%(TOTAL 7536문·1678분기)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/111-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-3·계약 4.2 — `_read_pre_merge`가 계약 코드와 글자 그대로 같고(열 다섯 개, `source_id` 조건, `(start_time, id)` 순, `no_autoflush`), `merge_stored_segments`의 `list_segments`와 같은 조건·순서다. 호출은 `finalize_source` 첫 줄 `_stage("finalize")` 다음·`merge_stored_segments` 앞, 측정기 있을 때만. 테스트가 실제 `merge_segments` 호출 인자(`wraps`)와 `pre_merge`를 `==`로 대조하고(세 구간, 병합 뒤 0–20 한 행), 측정기 쪽 SQL = 측정기 없음 + 그 자리 SELECT 1개(나머지 순서 `==`), 추가 문장에 금지 열 여섯 개가 없음, 측정기 없는 마무리의 `segments` SELECT는 1개(기존 `SELECT segments.id …`), SQL·`SegmentSpan` 예외 → `None`·상태 `done`·종료 시각 유지·경고 1건 정확 문구·`exc_info` 없음. T1 `test_untimed_run_is_unchanged`는 DB 행 `==`와 "그 자리 하나 빼면 `==`"로만 바뀌었다.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 합성 in-memory 행만, 4 passed): (1) 손상 행(`end_time=-1`)은 측정기 유무로 같은 결과(`ValidationError` 전파·`FAILED`·행 그대로), `pre_merge=None`·경고 1건. (2) 실제 SQL 실패(없는 열 SELECT)에도 세션이 계속 쓰여 측정기 없는 실행과 같은 상태 `done`·같은 DB 행, 경고 1건. (3) 측정 묶음 JSON에 `SECRET` 없음, 추가 SELECT는 `sources`·`chunks`를 읽지 않음.
  - 사소한 점(수용, 고치지 않음, F1 참고): `no_autoflush` 때문에 세션에 **플러시 안 된** 구간 행이 있으면 `pre_merge`는 그것을 못 보고 `merge_stored_segments`(자동 플러시)는 본다(합성 probe: `()` 대 1구간). 지금 새 분석 경로는 `process_chunks`가 끝에서 `commit()`하므로 생기지 않고, 측정기 없는 `resume`은 부르지 않는다. F1이 다른 진입점에 측정기를 붙이면 이 전제를 다시 본다. `_pre_merge`는 잠금을 쥔 채 SELECT하지만 이때 청크 콜백은 모두 끝나 경합이 없다. **T4 시작 가능** — T1 사소한 점대로 `children_usage`를 계약 `ChildUsageReader | None`으로 바꾼다.

### T4 다른 분석과 겹치지 않은 자식 자원 차이만 남긴다
- 담당: Codex
- AC: AC-4
- 시작 조건: T3 커밋
- 테스트: unit — tests/test_analysis_timing_resource.py::test_resource_delta_follows_the_contract_table, tests/test_analysis_timing_resource.py::test_unsupported_platform_never_reads, tests/test_analysis_timing_resource.py::test_overlapping_analyses_drop_the_delta, tests/test_analysis_timing_resource.py::test_ledger_is_empty_after_every_run
- 수정 파일: src/setlister/ingest/pipeline.py, tests/analysis_timing_fixtures.py, tests/test_analysis_timing_resource.py
- 메모:
  - contract 2절 `ChildUsage`·`ChildUsageReader`, 4.3절 표·`_ActivityLedger`·`_ACTIVITY`, 들어가는 곳(`process_*_job` 본문 전체, 측정기 없는 `finalize_source`).
  - 실제 `getrusage` 읽기 함수를 만들지 않는다(`resource` import 금지). 테스트는 `ticking`과 같은 방식의 가짜 읽기 함수만 쓴다.
  - 7.4절 표 각 행 parametrize. 겹침은 (a) `_ACTIVITY.enter(None)` 토큰을 쥔 채 측정 실행, (b) 7.2절 격리처럼 두 측정기 동시 실행 — 둘 다 `None`. 단독(앞서 끝난 측정기 없는 실행 뒤)은 값.
  - `test_ledger_is_empty_after_every_run`: 정상·실패·`_read_pre_merge` 실패·측정기 없는 `finalize_source` 직접 호출(`resume` 경로) 뒤 장부가 빈다.
- 커밋: feat(analysis-timing): keep a children-rusage delta only when no other analysis shared it
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`6cef0bd`. Claude 독립 검토 통과(조건 없음): `test_analysis_timing_resource.py`+`test_analysis_timing.py`+`test_analysis_timing_chunks.py`+`test_analysis_timing_pre_merge.py`+업로드·resume·architecture 88 passed(`--no-cov`), 변경 두 파일 `ruff check`·`ruff format --check`·전체 `mypy` 통과, `agent_scope.py --range 76534ad..6cef0bd` rc=0, 커밋 변경 파일 2개(태스크 `수정 파일` 안. `analysis_timing_fixtures.py`는 무변경), 트레일러 `Task: 111-T4`·`Co-Authored-By: Codex`, 새 import 없음(`resource`·`getrusage` 0건, 기본 `children_usage=None`), `resume.py`·`monitor.py`·`orchestrator.py`·`api/*`·의존성·락파일 무변경. RED 8 failed·2 passed·10 teardown errors(`ChildUsage`·`_ACTIVITY` 없음) → GREEN 10 passed → 1차 전체 2 failed(아래) → 수정 뒤 11 passed·회귀 136 passed·전체 VERIFY 2298 passed·100%(TOTAL 7593문·1690분기, `pipeline.py` 334문·58분기)·`ruff`(1차 SIM102 한 건 원문 보존)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/111-T4-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-4·계약 2절·4.3·7.4 — `ChildUsage`·`ChildUsageReader`가 계약 글자 그대로이고 T1 사소한 점(`Callable[[], object]`)이 계약 타입으로 바뀌었다. `timing()` 판정은 표 순서대로(미지원·읽기 함수 없음 → 읽지 않음, `shared`, 시작·끝 결측, CPU 감소(`0`은 허용), RSS `<=`) 둘이 함께 값이거나 함께 `None`, 값은 `끝.cpu − 시작.cpu`·`끝.kib / 1024`. 읽기는 `_begin` 끝·`_terminal`(마지막 호출 값)에서 잠금 밖, 예외 → 그 값 `None`·경고 `resource` 1건(값·문구 없음). 장부 진입은 `process_*_job`의 `_get_source_or_raise` 뒤 `try`/`finally: leave`(측정기 유무 무관)와 측정기 없는 `finalize_source`뿐, 측정기 있는 `finalize_source`는 들어가지 않는다. 7.4 표 일곱 행·미지원 0회 호출·겹침 (a)(b)·실패 뒤 장부 빔(고정물 teardown에서도 매번 확인)이 계약값과 같다.
    잠금 순서: 장부 잠금 → 측정기 잠금 한 방향뿐이다(`enter`만 둘을 겹쳐 쥐고, 측정기 잠금 안에서 `_ACTIVITY`를 부르는 곳 0건). 1차 동시성 실패 2건(`test_concurrent_analyses_do_not_mix`·`test_overlapping_analyses_drop_the_delta`, `segmenting` 결측·경고)은 예전 `_record_time`이 측정기 잠금을 쥔 채 주입 시계를 불러, 시계 안 `Barrier`를 기다리는 동안 다른 스레드의 `enter`가 장부 잠금을 쥔 채 그 측정기 잠금을 기다려 `Barrier` 5초 시간 초과(`BrokenBarrierError` → 측정 예외 처리)가 난 것이다. 시계를 잠금 밖에서 부르고 저장만 잠금 안에서 하도록 고친 것은 `_TimedExecutor`의 단조 시계 호출과 같은 방식이고, 실제 `utc_now_ms`에서는 막히지 않으므로 제품 동작은 같다.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 합성 in-memory 행·가짜 읽기 함수만, 스레드 대기 모두 5초 제한, 7 passed): (1) 측정 중간에 `enter(None)` 뒤 종료 전 `leave` → `shared`, `None`. (2) 끝 값을 읽은 뒤·`leave` 전(`remove_source_dir` 자리)에 다른 측정기가 들어옴 → 교착 없음, 두 측정기 모두 `shared`로 `None` — 창은 이미 닫혔으므로 **새는 값이 아니라 보수적 결측**이다. 경계: `shared` 판정 창은 `[enter, leave]`이고 자원 창 `[_begin 읽기, _terminal 읽기]`를 엄격히 포함하므로, 장부 안 분석끼리는 다른 분석이 회수한 자식이 섞인 차이가 남을 수 없다(장부 밖 자식은 계약 F2 한계 그대로). (3) `_pre_merge`가 측정기 잠금을 쥔 채 SELECT하는 동안 다른 분석의 `enter`는 장부 잠금을 쥔 채 기다린다(0.3초 동안 막힘 확인) — SELECT가 장부 잠금을 잡지 않아 교착은 없고 SELECT 끝나면 풀린다. (4) 없는 원본(`_get_source_or_raise` 예외, 진입 전)·처리 함수의 `BaseException` 하위 예외·측정기 없는 `finalize_source` 중간 예외 뒤 모두 장부가 빈다. (5) 끝 읽기 예외는 경고 1건·`SECRET` 없음, `remove_source_dir` 예외로 `_terminal`이 두 번 불리면 마지막 끝 값으로 계산(`42.0`/`512.0`). (6) 측정기 둘이 차례로(겹치지 않게) 돌면 둘 다 값. (7) `pipeline.py`에 `resource` import·`getrusage` 0건, 기본 읽기 함수 없음.
  - 사소한 점(수용, 고치지 않음, F1·F2 참고): T3 때 "경합 없음"이던 `_pre_merge`의 잠금 안 SELECT가 이제 장부 `enter`의 대기 경로에 있다(탐침 3). 교착은 아니나 느린 SELECT 동안 같은 프로세스의 모든 분석 진입·이탈이 늦어진다 — F1에서 SELECT를 잠금 밖으로 옮기는 것을 고려한다. 겹침은 끈적이(`shared`는 되돌리지 않음)이고 종료 직후 진입도 겹침으로 친다(탐침 2, 과소 보고만). F1이 `process_*_job` 밖에서 측정기 있는 `finalize_source`를 부르면 그 실행은 장부에 없어 `shared`가 서지 않는다 — 그때 진입점을 다시 본다. **T5 시작 가능.**

### T5 측정을 110 사실의 빈칸에 채운다
- 담당: Codex
- AC: AC-5
- 시작 조건: T4 커밋
- 테스트: unit — tests/test_live_facts.py::test_ts1_fills_every_live_slot, tests/test_live_facts.py::test_ts1_with_resource, tests/test_live_facts.py::test_ts2_upload_failure, tests/test_live_facts.py::test_empty_timing_differs_from_110_only_in_restarts, tests/test_live_facts.py::test_settings_need_the_stage_that_applied_them, tests/test_live_facts.py::test_wall_count_mismatch_clears_only_chunk_wall, tests/test_live_facts.py::test_incomplete_or_unmerged_inputs_are_refused, tests/test_live_facts.py::test_real_upload_run_to_payload, tests/test_live_facts.py::test_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/live_facts.py, tests/analysis_timing_fixtures.py, tests/test_live_facts.py
- 메모:
  - contract 5절 `PANNS_CLASSIFIER`·`IncompleteTimingError`·`live_analysis_facts`. 모듈 docstring: `"""Fill a finished analysis's 110 facts with what its live run measured (specs/111)."""`. PANNs 상수는 함수 안 import.
  - 7.3절 TS1·TS2·빈 측정·거절 표·끝까지. 110 스냅샷은 `analysis_snapshot_fixtures`의 `memory_db`·`seed_s1`·`seed_s2`·`live_facts`·`upload_live_facts`를 import한다.
  - `test_real_upload_run_to_payload`: `process_upload_job(..., processor=two_chunk_processor, timer=AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*MONO)))` → `read_analysis_snapshot` → `live_analysis_facts(..., git_sha=None, registered_ms=T0+30000, as_of_ms=T0+90000)` → `build_run_payload`. `SECRET not in payload.model_dump_json()`.
  - `test_module_imports_and_dependency_direction`: `ast`로 `live_facts.py` import 집합 == contract 1절 목록(함수 안 import 포함), `src/setlister/{ingest,api,db,tracking,segmentation,recognition}/**`에 `setlister.pipeline.live_facts` import 0건, `ingest/pipeline.py`에 `setlister.pipeline`·`setlister.tracking`·`resource` import 0건. 110 `tests/test_analysis_snapshot.py`의 `ast` 도우미를 복사해 이 파일 안에 둔다.
- 커밋: feat(live-facts): fill 110 run facts from a live analysis timing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1a9130c`. Claude 독립 검토 통과(조건 없음): `test_live_facts.py`+`test_analysis_timing*.py` 4개+`test_architecture.py`+`test_analysis_snapshot.py`+`test_analysis_snapshot_facts.py` 88 passed(`--no-cov`), 변경 두 파일 `ruff check`·`ruff format --check`·전체 `mypy`(114 files) 통과, `agent_scope.py --range 3486d08..1a9130c` rc=0, 커밋 변경 파일 2개(`live_facts.py` 새, `test_live_facts.py` 새 — 태스크 `수정 파일` 안, `analysis_timing_fixtures.py`는 무변경), 트레일러 `Task: 111-T5`·`Co-Authored-By: Codex`. RED(`live_facts` import 실패) → GREEN 13 passed → 회귀 136 passed → 전체 VERIFY 2311 passed·100%(TOTAL 7623문·1700분기, `live_facts.py` 30문·10분기, `pipeline.py` 334문·58분기)·`ruff`·`mypy`·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/111-T5-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-5·계약 5절 — `PANNS_CLASSIFIER`·`IncompleteTimingError`(두 문구)·`live_analysis_facts` 시그니처·docstring이 글자 그대로. 거절 두 개 → `snapshot_analysis_facts(run_kind=LIVE, …, classifier_is_stub, resource_supported)` → `model_validate(base.model_dump() | {…})`로 다섯 칸(`stages`·`classifier`·`chunks`·`resource`·`segments`)만 바꾼다. PANNs 조건의 `not base.is_stub`는 110이 `is_stub=classifier_is_stub`로 그대로 옮기므로 계약의 `not classifier_is_stub`와 같다. 병합 설정은 `finalize_started_ms`, PANNs 세 칸은 구간 단계·비 stub·`PANNS_CLASSIFIER`일 때만, 청크 설정은 측정 그대로, 체크포인트·장치 결측. 저장값(청크 수·완료·실패·모델·음량·병합 뒤 구간)은 110 그대로, `chunks.wall`은 개수가 `total`과 다르면(짧거나 길어도) 그것만 `None`, 자원은 둘 다 있을 때만, `recovery_restarts = 0`.
    7.3절: TS1 결측 14개·파라미터 9개·지표(`speed_x 25.4/210`, p50 21.25·p95 29.125, `pre_seg_covered_s 21.4`)·110 S1 지표 66개 값 보존, 자원 `42`/`512`와 한쪽만 있을 때 `None`, TS2 결측 40개(110 업로드 결측에서 계약 차이만), 빈 측정 = 110과 `recovery_restarts`만 다름(전체 `model_dump` 비교), 설정·단계 표 다섯 행(`inconsistent` 7개·`not_reached`), 청크 시간 개수 불일치, 거절(문구·`UnmergedSegmentsError` 두 단계·102 `ValidationError` 전파), 끝까지(합성 업로드 → `read_analysis_snapshot` → 조립 → `build_run_payload`, `SECRET` 없음)가 계약값과 같다. 의존 방향: `live_facts.py` import 집합(함수 안 포함)이 계약 1절과 정확히 같고, 6개 패키지에서 `live_facts` import 0건, `ingest/pipeline.py`에 `setlister.pipeline`·`setlister.tracking`·`resource` 0건. 조립 함수는 시계·DB·파일·로그·환경 변수를 쓰지 않는다.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 합성 in-memory 행만, 6 passed): (1) `panns` import가 모듈 최상위에 없음(함수 안에서만). (2) `pre_merge=None`이면 `pre_seg_*` 지표만 빠지고 나머지 값은 같음. (3) 청크 수·완료·실패·음량 길이·모델이 110과 같음. (4) TS1·TS2 JSON 모두 `SECRET` 없음. (5) 청크 시간이 청크 수보다 많아도 `None`. (6) 입력 스냅샷·측정을 바꾸지 않음.
  - 사소한 점(수용, 고치지 않음): `test_incomplete_or_unmerged_inputs_are_refused`의 `UnmergedSegmentsError`는 110 6.3절 시드 대신 S1 스냅샷의 `segment_stage`를 `model_copy`로 바꿔 확인한다(110 쪽 판정이 같은 칸만 보므로 결과 동일). `test_module_imports_and_dependency_direction`은 PANNs 상수가 "함수 안에서만"인 것을 따로 확인하지 않는다(코드로 확인함, 탐침 1). **T1~T5 완료 — spec-verify 가능.**
