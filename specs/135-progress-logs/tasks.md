# 135 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독 3번 통과 시 간헐로 본다.
`Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
로그 테스트는 `caplog.at_level(logging.INFO, logger="<로거 이름>")`로 잡고 `record.getMessage()`·`levelname`·`exc_info`를 본다.
`setlister` 로거의 수준·처리기를 바꾸는 테스트는 끝나면 원래대로 되돌린다(fixture에서 `setLevel`·`removeHandler`) — 다른 테스트의 caplog 기대가 깨지지 않게.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T1~T3 |
| AC-7 | T4 |
| AC-5 (수정) | T5 |

### T1 SETLISTER_LOG_LEVEL로 앱 로그를 켠다

- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_log_setup.py — `test_configure_logging_sets_level_and_one_stderr_handler`(INFO → 수준 INFO, 이름 `setlister-stderr` 처리기 1개, 포맷 문자열 contract 0절, 두 번 불러도 1개), `test_configure_logging_without_a_value_changes_nothing`(키 없음·빈 문자열), `test_configure_logging_rejects_an_unknown_level`(`LOUD` → 메시지 원문) — 이 파일은 `pytestmark = pytest.mark.unit`; integration — tests/test_log_setup_lifespan.py(`pytestmark = pytest.mark.integration`, `TestClient`를 쓰므로 CONTRIBUTING 5.2상 integration) — `test_lifespan_configures_logging_after_the_jwt_check`(`api.main.configure_logging`을 monkeypatch한 기록용 함수로 바꾸고 `TestClient(app)`로 시작 → `os.environ`을 받아 한 번 불림. `jwt_secret` 실패 시엔 불리지 않음 — `tests/test_db_upgrade.py` 104줄 근처의 lifespan 테스트 방식을 따른다)
- 수정 파일: src/setlister/api/log_setup.py, src/setlister/api/main.py, deploy/backend.Dockerfile
- 커밋: `feat(api): configure app logs from SETLISTER_LOG_LEVEL`
- 메모: contract 0절 원문. Dockerfile은 42줄 `ENV PATH=… \` 묶음의 마지막 줄(`SETLISTER_PANNS_CHECKPOINT=…`) 뒤에 ` \`를 붙이고 `    SETLISTER_LOG_LEVEL=INFO`를 더한다(`tests/test_recognition_dependencies.py`·`tests/test_live_tracking_dev_launcher.py`가 Dockerfile 다른 줄을 검사하니 다른 줄은 건드리지 않는다). 수정 파일 3개인 이유: 설정 함수·호출·이미지 기본값이 한 동작(서버에서 앱 로그가 보임)이다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 구간 분류가 조각별 완료·실패와 요약을 로그에 남긴다

- 담당: Codex
- AC: AC-3, AC-4
- 테스트: unit — tests/test_orchestrator.py — `test_process_chunks_logs_start_each_chunk_and_summary`(조각 3개, 가운데 processor 예외, `ThreadPoolExecutor(max_workers=1)`로 순서 고정, 가짜 `clock`(예: `iter([0.0, 1.0, 2.5, 4.0, 5.0]).__next__` — 실제 호출 수에 맞춤) → INFO 시작 `"Segmenting source <id>: 3 chunks"`, 완료 2줄, WARNING 실패 1줄(`exc_info`의 예외가 processor가 던진 것), INFO 요약 `"…: 2 done, 1 failed in …s"` — 메시지는 contract 1절 표 원문), `test_process_chunks_logs_nothing_for_no_chunks`; 기존 `test_orchestrator.py` 테스트(상태·저장·제출 순서 기록·쓰기 시점)는 바꾸지 않고 통과해야 한다
- 수정 파일: src/setlister/ingest/orchestrator.py
- 커밋: `feat(ingest): log each chunk as segmenting progresses`
- 메모: contract 1절(2026-12-30 수정: `as_completed` 대신 `Future.add_done_callback`). `import logging, threading, time`, `logger = logging.getLogger(__name__)`. 실행기 블록 안에서 Future를 기다리지 않는다 — 기존 `ReverseExecutor`(테스트 73줄)는 `__exit__`에서야 Future를 끝낸다. 콜백에서는 로그만 남기고 DB는 건드리지 않는다(`test_chunk_writes_begin_after_parallel_inference`가 지키는 규칙). 새 테스트도 `ReverseExecutor` 방식(가짜 실행기가 `__exit__`에서 set_result/set_exception)으로 완료 순서를 정하면 결정적이다. `clock` 기본값은 `time.monotonic`, 기존 호출부(`ingest/pipeline.py` 505줄, `ingest/resume.py` 95줄)는 바꾸지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 곡명 추천이 끝나면 요약 한 줄을 남긴다

- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_recognition_candidates.py — `test_suggest_logs_one_summary_line`(SUGGEST, 후보 3개: 추천 1·빈 결과 1·창 없음 1, 가짜 clock으로 `window_seconds` 합이 정해지게 → contract 2절 메시지 원문 1줄, 수준 INFO), `test_off_or_no_candidates_logs_nothing`(OFF, `ranker is None`, 후보 0개)
- 유형: `test_off_or_no_candidates_logs_nothing`은 확인 테스트 — 지금도 로그가 없으므로 처음부터 통과한다(요약 로그를 더한 뒤에도 OFF·후보 0개에서 남지 않는지 지키는 용도). RED는 `test_suggest_logs_one_summary_line`으로 확인한다.
- 수정 파일: src/setlister/recognition/candidates.py
- 커밋: `feat(recognition): log a song suggestion summary per analysis`
- 메모: contract 2절. `clock`을 더 부르지 않는다(`test_window_seconds_records_each_ranker_call`이 `readings` 개수로 호출 수를 센다). 시간은 `math.fsum(window_seconds)`. 기존 경고 `"Song recognition failed for track %d"`와 `test_skips_are_counted_by_reason_and_sum_to_candidates`의 `(warning,) = caplog.records`는 WARNING만 잡으므로(기본 수준) 그대로 통과해야 한다 — 그 테스트를 INFO로 바꾸지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T5 fix: 곡명 추천 요약을 분석마다 한 줄로 옮긴다

- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_recognition_candidates.py — T3의 `test_suggest_logs_one_summary_line`·`test_off_or_no_candidates_logs_nothing`을 지우고 `test_recognize_candidates_logs_no_summary`(SUGGEST 후보 1개 → `setlister.recognition.candidates` INFO 기록 0개)로 바꾼다; unit — tests/test_recognition_service.py — `test_finalize_logs_one_suggestion_summary_for_all_tracks`(기존 fixture의 트랙 2개·창 2개씩 → `setlister.ingest.pipeline` INFO 중 `"Song suggestions for source "`로 시작하는 줄이 정확히 1개이고 원문이 contract 2절 형식: `2 candidates, 2 ranked, skipped 0 no_window / 0 empty / 0 failed, 4 windows, inference …s`)
- 수정 파일: src/setlister/recognition/candidates.py, src/setlister/ingest/pipeline.py
- 커밋: `fix(recognition): log one song suggestion summary per analysis`
- 메모: contract 2절(수정본). `candidates.py`에서 요약 `logger.info`와 이제 안 쓰는 `math` import를 지운다. `pipeline.py` `_suggest_songs`는 `combined = combine_stats(...)`를 변수로 받아 조건에 맞으면 로그를 남기고 돌려준다. 시간은 `math.fsum(combined.window_seconds or [])`. `test_recognition_service.py`의 `FakeRanker` 결과·시계는 바꾸지 않는다(추론 시간 숫자는 정규식 `inference \d+\.\ds`로 확인해도 된다). 수정 파일이 2개인 이유: 로그를 옮기는 한 동작이다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 Dev에서 로그 확인

- 담당: Claude
- AC: AC-7
- 테스트: 수동 — Dev 릴리스 뒤 분석 1건, `docker logs tracksync-backend-1`에서 구간 분류 시작·조각별 완료·요약, 곡명 추천 요약 확인
- 수정 파일: specs/135-progress-logs/spec.md
- 커밋: `docs(spec): record 135 Dev check`
- 메모: 릴리스 전 `git merge-base --is-ancestor origin/develop HEAD`로 develop 포함 확인, 진행 중 분석 없음 확인. 운영 VM은 건드리지 않는다.
- [x] 릴리스
- [x] 확인·기록
