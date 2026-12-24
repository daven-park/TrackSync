# 118 태스크 (Planned — T1~T7, 116 T3 병합 뒤 시작)

이 스펙의 태스크는 T1~T7이다. 태스크마다 **Dev 원본 묶음(contract 4절 표의 태스크 열) + 그 묶음이 게이트를 통과하는 테스트**를 한 커밋으로 넣는다.
단독 가져오기 커밋은 없다(spec D1). 어느 커밋도 게이트를 깨지 않는다.

## 공통

- **시작 조건**: 116 T3이 `integration/dev-tracksync`에 병합됨(spec D6). 시작 전에 `rg -n "orchestrator.as_completed" tests`가 contract 5.3의 7곳(파일·줄)과 같은지 확인하고, 다르면 멈추고 보고한다(Claude가 문서를 먼저 고친다).
- 순서: T1 → T2 → T3 → T4 → T5 → T6 → T7. T6은 T2(`youtube_metadata`)에 의존한다. 나머지는 서로 독립이지만 순서대로 한다.
- 구현은 Codex(codex-relay), 태스크 하나씩. Claude가 DONE 보고를 검토한 뒤 다음 태스크를 넘긴다.
- **Dev 파일**: contract 1절 경로에서 **바이트 복사**만 한다. 편집·재포맷 금지(spec R1·D2·D4). `monitor.py`만 contract 3절 차이를 적용한다(T6).
  Dev 파일 때문에 ruff·mypy·커버리지가 실패하고 테스트로 정당하게 덮을 수 없으면 멈추고 보고한다.
- **RED**: 새 테스트를 먼저 쓰고 **Dev 파일을 넣기 전** 후보 코드에서 실행해 실패(ImportError·단언 실패)를 확인한다 — 그 태스크의 새 테스트 파일만 `--no-cov`로. **GREEN**: Dev 파일을 넣고 같은 테스트 통과. **VERIFY**: 아래 전체 게이트.
- **기존 테스트 변경은 contract 5절뿐**이다. 그 밖의 기존 테스트가 깨지면 고치지 말고 멈추고 보고한다(기대값 완화 금지, spec R4·R5).
- 테스트 규칙: contract 5.4 — 네트워크·서브프로세스·실제 `data/`·`.env`·`time.sleep` 없음, 공개 함수·라우트·모듈 속성 패치로만. 티어는 CONTRIBUTING 5.2와 `tests/conftest.py` 티어 훅(TestClient를 import하면 integration).
- **범위(AGENTS·`scripts/agent_scope.py`)**: 각 태스크 `테스트:`·`수정 파일:` 줄의 경로만 커밋한다. `deploy/**`·`scripts/**`·`pyproject.toml`·`uv.lock`·`frontend/package.json`·`pnpm-lock.yaml`·`docs/`·`specs/`는 수정 파일이 아니다.
- **금지**: contract 7절. Dev·서버·`.env`·네트워크·설치·`uv sync`·`pnpm install`·의존성 추가 없음.
- 백엔드 VERIFY: `.venv/Scripts` PATH 앞, `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && … ruff format --check . && … mypy && … pytest -q`(라인·브랜치 100%). 프런트 VERIFY(T7): `frontend/`에서 `pnpm lint && pnpm typecheck && pnpm test && pnpm build && pnpm test:e2e`(커버리지 100%). 설치 없음.
- 바이트 VERIFY: 커밋 뒤 contract 4절 명령으로 그 태스크 행의 blob·sha256이 표와 같음을 보고한다.
- 커밋 트레일러: `Task: 118-T<n>`, `Dev-Source: e7ef372`, `Co-Authored-By: Codex`.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | spec-verify(Claude) — 태스크 아님, T6의 통합 스모크 포함 |

## 태스크

### T1 인증 요청 제한·세션 클레임·STARTTLS 컨텍스트를 Dev와 같게 한다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_auth_limits.py::test_login_and_reset_allow_ten_requests_a_minute, tests/test_auth_limits.py::test_other_routes_allow_five_requests_a_minute, tests/test_auth_limits.py::test_counts_are_per_client_and_route, tests/test_auth_limits.py::test_a_new_window_clears_every_count, tests/test_auth_limits.py::test_retry_after_counts_down_to_the_next_window, tests/test_auth_limits.py::test_a_full_key_table_refuses_only_new_keys, tests/test_auth_limits.py::test_a_missing_client_uses_the_unknown_key, tests/test_auth_session_claims.py::test_session_token_requires_sub_and_exp, tests/test_auth_session_claims.py::test_session_token_rejects_a_non_integer_exp, tests/test_auth_session_claims.py::test_session_token_rejects_non_canonical_or_out_of_range_subjects, tests/test_auth_session_claims.py::test_session_token_accepts_a_canonical_subject, tests/test_mailer.py::test_send_mail_by_smtp; integration — tests/test_auth_limits_routes.py::test_each_email_auth_route_is_rate_limited
- 수정 파일: src/setlister/api/auth.py, src/setlister/api/auth_limits.py, src/setlister/api/mailer.py, src/setlister/api/routers/email_auth.py, tests/conftest.py, tests/test_mailer.py, tests/test_auth_limits.py, tests/test_auth_session_claims.py, tests/test_auth_limits_routes.py
- 메모: contract 2.1~2.3, 5.1(T1 픽스처)·5.2.
  `test_auth_limits.py`는 `fastapi.Request({"type": "http", "route": SimpleNamespace(name=…), "client": (host, port) 또는 None})`로 `limit_auth`를 직접 부르고 `monkeypatch.setattr(auth_limits, "monotonic", …)`로 시간을 고정한다. 한도 경계(10번째 통과·11번째 429, 5/6), `Retry-After`(예: `now=125.5` → `"35"`), 창 이동 뒤 같은 키 통과, `MAX_KEYS`를 작게 패치해 포화 시 새 키만 429·기존 키는 통과, `client=None`이면 키가 `("unknown", route)`.
  `test_auth_session_claims.py`는 `jwt.encode(…, jwt_secret(), algorithm=JWT_ALGORITHM)`로 토큰을 만든다: `sub`/`exp` 각각 없음, `exp`가 `float`, `sub`가 `"01"`·`"0"`·`"-1"`·`str(2**63)`·`"abc"` → 모두 `HTTPException` 401 `"invalid or expired session"`; `sub="42"`·정수 `exp` → 42.
  `test_auth_limits_routes.py`는 다섯 경로를 매개변수로 한도+1번 보내 마지막만 429(본문 검증 실패 요청도 센다 — 빈 JSON 본문이면 충분, 메일 발송 없음). `resend_verification`은 인증 쿠키가 필요하니 기존 `test_email_verify.py` 픽스처 모양을 따른다.
  RED: 새 세 파일만 실행 → `ImportError: auth_limits`·클레임 단언 실패·429 대신 401/422. conftest 픽스처는 GREEN 단계에 넣는다(RED 중 전체 수집을 깨지 않게).
- 커밋: `fix(auth): adopt Dev e7ef372 auth rate limits and session claim checks`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 YouTube 실패 진단과 제목 조회를 Dev와 같게 한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_youtube_download.py::test_download_passes_the_url_after_a_double_dash_with_a_timeout, tests/test_youtube_download.py::test_download_timeout_is_transient_without_the_url, tests/test_youtube_download.py::test_download_oserror_is_a_runtime_failure, tests/test_youtube_download.py::test_download_failure_names_the_category_not_stderr, tests/test_youtube_download.py::test_download_ignores_partial_and_empty_files, tests/test_youtube_failure_category.py::test_failure_category_maps_each_hint, tests/test_youtube_failure_category.py::test_failure_category_accepts_bytes_and_none, tests/test_youtube_failure_category.py::test_report_failure_logs_only_the_category, tests/test_size_check.py::test_probe_reports_the_failed_lookup_category, tests/test_size_check.py::test_probe_timeout_logs_and_raises, tests/test_size_check.py::test_probe_oserror_logs_a_runtime_failure, tests/test_live.py::test_probe_live_oserror_is_an_unreadable_stream, tests/test_live.py::test_probe_live_reports_the_failure_category, tests/test_youtube_metadata.py::test_lookup_without_a_key_makes_no_request, tests/test_youtube_metadata.py::test_lookup_returns_the_matching_title_and_sends_the_key_in_a_header, tests/test_youtube_metadata.py::test_lookup_http_error_returns_none, tests/test_youtube_metadata.py::test_lookup_invalid_payload_returns_none, tests/test_youtube_metadata.py::test_lookup_other_video_id_returns_none
- 수정 파일: src/setlister/ingest/youtube.py, src/setlister/ingest/youtube_metadata.py, src/setlister/ingest/size_check.py, src/setlister/ingest/live.py, tests/conftest.py, tests/test_youtube_download.py, tests/test_youtube_failure_category.py, tests/test_size_check.py, tests/test_live.py, tests/test_youtube_metadata.py
- 메모: contract 2.4, 5.1(T2 픽스처). 기존 네 다운로드 테스트는 바꾸지 않는다(설계 대조상 그대로 통과).
  범주 테스트는 contract 2.4 일곱 범주마다 stderr 예 하나(`"HTTP Error 429"`, `"Sign in to confirm"`, `"Video unavailable"`, `"Requested format is not available"`, `"Connection timed out"`, `"No JavaScript runtime"`, `"boom"`) + `b"HTTP Error 403"`·`None`.
  비밀 노출 단언: stderr에 `"https://signed.example/…token=SECRET"`을 넣고 예외 문구·`caplog.text`에 `SECRET`·URL이 없음을 확인.
  `test_youtube_metadata.py`는 `monkeypatch.setattr(youtube_metadata.httpx, "get", fake)`만 쓰고(실제 요청 없음), 키 없음이면 `fake`가 불리지 않음, 성공 시 `params["id"]`·`headers["X-Goog-Api-Key"]`·`timeout=3.0` 단언, `httpx.HTTPStatusError`·빈 제목·다른 id → `None`. `monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "test-key")`는 그 테스트 안에서만.
  RED: 새·추가 테스트만 → `ImportError: youtube_metadata`/`failure_category`, argv·문구 단언 실패.
- 커밋: `fix(ingest): adopt Dev e7ef372 YouTube failure categories and title lookup`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 모든 청크 분류가 끝난 뒤 제출 순서대로 기록한다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_orchestrator.py::test_process_chunks_records_in_submission_order_after_every_worker_finishes, tests/live_tracking_fixtures.py, tests/test_analysis_hooks_finished.py, tests/test_analysis_hooks_isolation.py, tests/test_analysis_hooks_progress.py, tests/test_analysis_timing.py, tests/test_analysis_timing_pre_merge.py, tests/test_live_tracking_open.py
- 수정 파일: src/setlister/ingest/orchestrator.py, tests/test_orchestrator.py, tests/live_tracking_fixtures.py, tests/test_analysis_hooks_finished.py, tests/test_analysis_hooks_isolation.py, tests/test_analysis_hooks_progress.py, tests/test_analysis_timing.py, tests/test_analysis_timing_pre_merge.py, tests/test_live_tracking_open.py
- 메모: contract 2.8, 5.3. 새 테스트는 가짜 실행기(`submit`이 미리 만든 `Future`를 돌려주고 `__exit__`에서 **역순으로** 결과를 채움)와 `replace_chunk_segments` 기록 대역으로, (1) 실행기 `__exit__` 전에는 기록이 없고 (2) 기록 순서가 제출 순서(청크 0, 1, 2)이며 (3) 실패 청크는 `FAILED`로 남음을 단언한다.
  7곳 패치 제거는 contract 5.3대로 패치만 지운다 — 기대값 변경 금지. 제거 뒤 `rg -n "orchestrator.as_completed" tests` 0건.
  RED: 새 테스트만 → 후보의 `as_completed` 경로는 완료 순서(역순)로 기록해 순서 단언 실패.
- 커밋: `fix(ingest): adopt Dev e7ef372 chunk writes after classification`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 PANNs가 1초 미만 마지막 조각을 0으로 채워 추론한다
- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_segment_panns.py::test_panns_scorer_pads_a_sub_second_final_piece
- 수정 파일: src/setlister/segmentation/panns.py, tests/test_segment_panns.py
- 메모: contract 2.8. 기존 `fake_panns_inference`를 쓴다. 입력 `30 * PANNS_SAMPLE_RATE + 10` 샘플 → `detector.window_lengths == [30 * PANNS_SAMPLE_RATE, PANNS_SAMPLE_RATE]`, 결과 행 수 31(마지막 조각은 `ceil(10 / SR) = 1`초). 기존 70초 테스트(마지막 10초 조각, 패딩 없음)가 다른 분기를 덮는다.
  RED: 후보는 길이 10인 조각을 그대로 넘겨 `window_lengths` 단언 실패.
- 커밋: `fix(segmentation): adopt Dev e7ef372 PANNs short tail padding`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 모니터 시작이 탐색 중 생긴 다른 녹화와 경합하면 409다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_monitors_api.py::test_start_monitor_conflicts_when_another_recording_appears_during_the_probe
- 수정 파일: src/setlister/api/routers/monitors.py, tests/test_monitors_api.py
- 메모: contract 2.7. 기존 파일의 픽스처를 쓰고, 패치한 `probe_live`가 **같은 사용자**의 `RECORDING` 소스를 별도 세션으로 커밋한 뒤 정상 탐색 결과를 돌려준다. 응답 409 `"a monitor is already recording"`, 소스 행은 그 하나뿐, `StreamMonitorRecord` 0개, `run_monitor` 미호출.
  메모리 DB가 `StaticPool` 한 연결을 나눠 쓰므로 별도 세션 커밋이 요청 세션과 같은 연결에서 일어난다. 이 픽스처로 경합을 만들 수 없으면(잠금·트랜잭션 오류) 다른 우회를 만들지 말고 멈추고 보고한다.
  RED: 후보는 확인 뒤 무조건 INSERT라 202.
- 커밋: `fix(monitor): adopt Dev e7ef372 atomic monitor start`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 HTTP 제출·녹화 종료·기동 복구가 공유 분석 큐를 쓰고, 녹화 종료는 측정기 규약을 지킨다
- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_analysis_queue.py::test_enqueue_runs_the_work_on_the_analysis_pool, tests/test_analysis_queue.py::test_enqueue_propagates_the_work_exception, tests/test_resume.py::test_reprocess_in_background_runs_on_the_analysis_pool, tests/test_analysis_hooks_monitor.py::test_finished_recording_runs_on_the_analysis_pool_and_keeps_the_timer_contract; integration — tests/test_jobs_youtube.py::test_failed_lookup_with_a_title_is_audio_unavailable, tests/test_jobs_youtube.py::test_failed_lookup_without_a_title_keeps_the_string_detail, tests/test_monitor.py::test_run_monitor_fails_the_source_when_recording_storage_cannot_be_prepared, tests/test_dev_release_smoke.py::test_upload_runs_on_the_analysis_pool, tests/test_dev_release_smoke.py::test_unreadable_youtube_audio_names_the_title, tests/test_dev_release_smoke.py::test_login_is_rate_limited_with_retry_after
- 수정 파일: src/setlister/ingest/analysis_queue.py, src/setlister/api/routers/jobs.py, src/setlister/ingest/resume.py, src/setlister/ingest/monitor.py, tests/test_analysis_queue.py, tests/test_resume.py, tests/test_analysis_hooks_monitor.py, tests/test_jobs_youtube.py, tests/test_monitor.py, tests/test_dev_release_smoke.py
- 메모: contract 2.5~2.7, 3절(병합 차이 — 결과 blob `08ef429c…`), 6절(스모크). 실제 `analyses` 풀을 쓴다(교체·인라인 금지, spec 위험 2).
  `test_analysis_queue.py`: `asyncio.run(enqueue(work, …))` — `work`가 `threading.current_thread().name.startswith("analysis")`를 기록하고 인자를 그대로 받음, 예외는 그대로 전파.
  `test_analysis_hooks_monitor.py` 새 테스트(기존 `recording` 픽스처, `hooks` 끔/켬 매개변수): `pipeline.process_upload_job`을 스레드 이름·kwargs를 기록하는 대역으로 바꾸고 `run_recording(sid)` — 끔이면 kwargs에 `timer` 없음(`forbidden_timer` 픽스처 함께 사용), 켬이면 `timer`가 `pipeline.AnalysisTimer` 인스턴스, 둘 다 스레드 이름이 `analysis`로 시작.
  `test_monitor.py` 새 테스트: 녹화 폴더 자리(`monitor.live_path(sid).parent`)에 **일반 파일**을 먼저 만들어 mkdir이 `FileExistsError`(`OSError`)를 내게 한다(`Path.mkdir` 전역 패치 금지) → 모니터 `INTERRUPTED`·`ended_at` 있음, 소스 `FAILED`, 완료 알림 1건, `popen` 미호출, 로그에 소스 id.
  `test_resume.py` 새 테스트: 기존 `_reprocess_in_background` 테스트 모양에 스레드 이름 기록 추가. 기존 테스트는 바꾸지 않는다.
  `test_jobs_youtube.py`: `setlister.api.routers.jobs.lookup_title` 패치(제목/`None`), 작업 행 없음 단언.
  RED: 새 테스트만 → `ImportError: analysis_queue`, 스레드 이름 단언 실패, 422 detail 형식 다름. GREEN: Dev 세 파일 바이트 복사 + `monitor.py`는 Dev 원본 복사 후 3절 차이 적용 → `git hash-object src/setlister/ingest/monitor.py`가 `08ef429c317ee053ff056dc47391b8c31ffeb0b7`이 아니면 멈춘다.
  VERIFY에 `rg -n "^(<<<<<<<|=======|>>>>>>>)" src/setlister/ingest/monitor.py` 0건, `rg -n "analyses.submit|timer_factory" src/setlister/ingest/monitor.py`에 둘 다 있음 추가.
- 커밋: `fix(ingest): adopt Dev e7ef372 shared analysis queue with analysis timers`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 업로드 화면이 오디오 없는 YouTube 링크를 다시보기로 연결할 수 있다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/components/submit-panel.test.tsx, frontend/src/components/submit-panel.playback.test.tsx
- 수정 파일: frontend/src/components/submit-panel.tsx, frontend/src/components/submit-panel.test.tsx, frontend/src/components/submit-panel.playback.test.tsx
- 메모: contract 2.9. 두 Dev 파일을 바이트 복사한다(Dev 테스트의 `it.each` 3건이 이 태스크의 RED: 후보 컴포넌트에 넣어 실행하면 체크박스가 없어 실패). GREEN 뒤 `pnpm test` 커버리지가 100%가 아니면 **Dev 테스트를 고치지 말고** 새 파일 `submit-panel.playback.test.tsx`에 빠진 분기만 보탠다(spec D7). 100%면 새 파일을 만들지 않는다.
  Playwright e2e가 깨지면(예: 제출 중 URL 입력 비활성) 고치지 말고 멈추고 보고한다.
- 커밋: `feat(frontend): adopt Dev e7ef372 optional playback linking on upload`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 완료 뒤 (태스크 아님)

- spec-verify(Claude): AC-8 — 고정 test-pipeline 전체, contract 4절 17행 대조, 6절 스모크, `as_completed` 0건, 충돌 표식 0개, `deploy`·`scripts`·의존성 파일 무변경.
- 총괄: spec D9 공유 문서 정리, 그다음 Dev 전용 런처 스펙(spec D8). Dev 배포는 그 뒤 별도 관문.
