# 142 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
`tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독 3번 통과 시 간헐로 본다(T1 뒤로는 앞의 것이 고쳐져야 한다 — T2 VERIFY 참고).

| AC | 태스크 |
|---|---|
| AC-1, AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T1~T3 |

### T1 대체된 진행 이벤트의 보냄 표시를 오류로 보지 않는다

- 담당: Codex
- AC: AC-1, AC-2
- 테스트: integration — tests/test_tracking_outbox.py — `test_mark_event_sent_ignores_a_superseded_progress_event`(등록 → `add_progress(_KEY, 1)` → `claim_next` → `add_progress(_KEY, 2)`로 1이 `superseded` → `mark_event_sent(claim, 1)` 오류 없음 → `events(_KEY)`의 1은 `superseded`·`sent_ms is None`, 2는 `pending`); 기존 411줄 `event is not pending`(이미 sent) 기대는 그대로 통과
- 수정 파일: src/setlister/tracking/outbox.py
- 커밋: `fix(tracking): treat a superseded progress event as sent`
- 메모: contract 1절. 이 파일의 기존 테스트 헬퍼(`_opening()`, `box`, `now` 등)를 따른다. 파일 상단 `pytestmark`(티어) 표기를 확인하고 같은 티어로 둔다. `LeaseLostError`는 `OutboxError`의 하위다 — contract 1절처럼 먼저 다시 던진다(임대 잃음 테스트가 이 파일에 있으면 그대로 통과해야 한다).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 보내는 도중 진행이 새로 기록돼도 송신 패스가 오류 없이 끝난다

- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_tracking_sender.py — `test_progress_recorded_while_sending_is_sent_next_pass`(`setup` fixture, `add_progress(_KEY, 1)` 뒤 `setup.fake.handler`를 감싸 첫 진행 지표 `log-batch` 요청을 받을 때 한 번만 `box.add_progress(_KEY, 2, now_ms=clock.ms())`를 부르게 한다 → 첫 `run_once()`가 `PassResult.STORE_ERROR`가 아님(DELIVERED), `row().lease_owner is None` → 두 번째 `run_once()`가 진행 2를 보낸다(가짜 MLflow에 step 2 지표))
- 수정 파일: 없음(T1으로 통과하면 확인 테스트)
- 유형: 확인 테스트 — T1 이후 처음부터 통과한다. 가드 확인: T1 변경을 잠시 되돌리면 첫 `run_once()`가 `STORE_ERROR`로 실패하는지 한 번 보고 되돌린다(보고서에 적는다).
- 커밋: `test(tracking): cover progress recorded while a pass is sending`
- 메모: 감싸기는 `httpx.MockTransport`가 쓰는 `fake.handler`를 테스트 안에서 바꾸면 안 될 수 있다(fixture가 이미 transport를 만들었다) — 그럴 땐 `FakeMlflow.fail_next`처럼 이 파일에 있는 요청 가로채기 방식을 찾아 쓰거나, 테스트 안에서 `FakeMlflow`·`build_http_client`·`MlflowRestClient`로 같은 구성을 새로 만든다(fixture 본문 179~199줄 참고). VERIFY 공통 + `for i in $(seq 1 20); do PYTHONUTF8=1 uv run pytest tests/test_live_tracking_activation.py -q --no-cov -k end_to_end || break; done`가 20번 통과(보고서에 횟수).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 분석 실패를 한 줄 경고로 남기고 다시 던지지 않는다

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_youtube_pipeline.py — `test_run_youtube_job_logs_a_failure_in_one_line`(`pipeline.process_youtube_job`을 `RuntimeError("secret detail")`를 던지는 함수로 monkeypatch, `SessionLocal`은 같은 파일 208줄 `test_run_youtube_job_wires_its_own_session` 방식 → `run_youtube_job(7, url)`이 예외 없이 끝남, `caplog.at_level(logging.WARNING, logger="setlister.ingest.pipeline")` 레코드 1개, `getMessage() == "Analysis failed for source 7: RuntimeError"`, `exc_info is None`, 메시지에 `secret detail` 없음); unit — tests/test_upload_pipeline.py — `test_run_upload_job_logs_a_failure_in_one_line`(같은 방식, 99줄 테스트 참고)
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: `fix(ingest): log a failed background analysis in one line`
- 메모: contract 3절. 두 테스트 파일의 `pytestmark`(티어)를 확인하고, `TestClient`·실제 DB를 쓰지 않으면 unit. `process_*`가 실패 뒤 다시 던지는 기존 테스트(`pytest.raises`)는 바꾸지 않는다. `pipeline.py` 64줄 `logger`를 쓴다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT
