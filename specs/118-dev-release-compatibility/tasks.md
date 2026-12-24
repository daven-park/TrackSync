# 118 태스크 (Planned — T1~T7, 116 T3 병합 뒤 시작. T1 완료(`51877c8`)·T2 완료(`8ce3f42`)·T3 완료(`7dbe57d`)·T4 완료(`770b2b5`)·T5 완료(`42e2360`) — 다섯 다 Claude 독립 검토 통과, 다음은 T6)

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
  `test_auth_limits.py`는 `fastapi.Request({"type": "http", "route": SimpleNamespace(name=…), "client": (host, port) 또는 None})`로 `limit_auth`를 직접 부르고 `monkeypatch.setattr(auth_limits, "monotonic", …)`로 시간을 고정한다. 한도 경계(10번째 통과·11번째 429, 5/6), `Retry-After`(예: `now=125.5` → `"55"` — 계약 2.1 `ceil(60 - 125.5 % 60)` = `ceil(54.5)`; 설계 때 `"35"`로 잘못 적은 것을 T1 검토에서 바로잡음), 창 이동 뒤 같은 키 통과, `MAX_KEYS`를 작게 패치해 포화 시 새 키만 429·기존 키는 통과, `client=None`이면 키가 `("unknown", route)`.
  `test_auth_session_claims.py`는 `jwt.encode(…, jwt_secret(), algorithm=JWT_ALGORITHM)`로 토큰을 만든다: `sub`/`exp` 각각 없음, `exp`가 `float`, `sub`가 `"01"`·`"0"`·`"-1"`·`str(2**63)`·`"abc"` → 모두 `HTTPException` 401 `"invalid or expired session"`; `sub="42"`·정수 `exp` → 42.
  `test_auth_limits_routes.py`는 다섯 경로를 매개변수로 한도+1번 보내 마지막만 429(본문 검증 실패 요청도 센다 — 빈 JSON 본문이면 충분, 메일 발송 없음). `resend_verification`은 인증 쿠키가 필요하니 기존 `test_email_verify.py` 픽스처 모양을 따른다.
  RED: 새 세 파일만 실행 → `ImportError: auth_limits`·클레임 단언 실패·429 대신 401/422. conftest 픽스처는 GREEN 단계에 넣는다(RED 중 전체 수집을 깨지 않게).
- 커밋: `fix(auth): adopt Dev e7ef372 auth rate limits and session claim checks`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`51877c8`. Claude 독립 검토 **통과(결함 0건)**: T1 테스트 줄 집중 실행 28 passed(`--no-cov`, 3.23초 — `test_auth_limits.py` 10·`test_auth_session_claims.py` 9·`test_auth_limits_routes.py` 5·`test_send_mail_by_smtp` 4 매개변수), 변경 아홉 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 58bd1e6..51877c8` rc=0, 커밋 변경 파일 9개 = 태스크 `수정 파일` 그대로, `deploy`·`scripts`·`pyproject.toml`·`uv.lock`·`frontend` 변경 0, 트레일러 `Task: 118-T1`·`Dev-Source: e7ef372`·`Co-Authored-By: Codex`. RED(`test_auth_limits.py` 수집 오류 `ImportError: auth_limits`, 클레임 8건 실패, 경로 5건 429 대신 422·204 — 13 failed·1 passed·1 error, 통과 1건은 기존 동작인 `test_session_token_accepts_a_canonical_subject`) → GREEN 30 passed(새 세 파일 + `test_mailer.py` 전체) → 전체 VERIFY 2776 passed·2 skipped·13 deselected·100%(TOTAL 8448문·1894분기)·ruff·format 894 files·mypy 120 files·훅 5개(agent scope 포함) 통과는 Codex 원문 로그(`.agent-reports/118-T1.md`·`red`/`green`/`lint`/`format`/`mypy`/`pytest`/`commit`/`hashes.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 T1 네 파일 — `git ls-tree 51877c8` blob(`3b89b2c…`·`b764f2f…`·`b0abe39…`·`1894568…`)과 `git show 51877c8:<경로> | sha256sum`(`f1c97197…`·`b1137b2b…`·`1ee4a6a0…`·`1edf741f…`)이 표·`dev-source.sha256`과 같고 `dev-release-source` 원본과 `cmp` 바이트 일치. 2.1 — 다섯 라우트 `dependencies=[Depends(limit_auth)]`, 한도 `login`·`reset_password` 10·나머지 5, 창 `monotonic() // 60`·창 바뀌면 전체 비움, 429 `"too many requests"` + `Retry-After: ceil(60 - now % 60)`, `MAX_KEYS` 10000 포화 시 새 키(count 0)만 429, `client` 없으면 `"unknown"`, 의존성이 본문 검증보다 먼저(경로 테스트가 422 요청으로 한도를 씀). **Retry-After 공식 확인**: `now=125.5` → `125.5 % 60 = 5.5` → `ceil(54.5) = 55`, 테스트가 `{"Retry-After": "55"}`, `179.9` → `"1"`을 정확히 단언 — 메모의 `"35"`는 설계 오기라 이 커밋에서 `"55"`로 고쳤다. 2.2 — `require: ["sub","exp"]`, `exp` `int` 아님·`sub` 비정수·비정규(`"01"`)·`0 < id < 2**63` 밖 → 401 `"invalid or expired session"`(`"0"`·`"-1"`·`str(2**63)`·`"abc"` 매개변수 포함), `"42"` → 42. 2.3·5.2 — `starttls(context=ssl.create_default_context())`, 테스트는 `assert_called_once()` + `SSLContext` 인스턴스 + `args == ()`, 나머지 단언 그대로. 5.1 — `auth_limits_reset`이 함수 안 import 뒤 `_counts`·`_window`를 monkeypatch, 기존 픽스처·티어 훅 무변경. 5.4 — 시간은 `auth_limits.monotonic` 패치만, 네트워크·실제 SMTP·`.env`·`time.sleep` 없음.
  - 관찰(결함 아님): 1) 계약 5.1은 T1 픽스처에도 `tracking_disabled`처럼 한 줄 docstring을 요구하지만 `auth_limits_reset`에 docstring이 없다 — 동작 영향 없고 Dev 원본 파일이 아니므로, T2가 같은 `tests/conftest.py`에 `youtube_api_key_absent`를 넣을 때 두 픽스처 모두 한 줄 docstring을 달면 된다(T2 수정 파일 범위 안). 2) `test_auth_limits_routes.py`는 `test_email_verify.py` 대신 `test_job_list.authed_client`를 재사용한다(테스트 모듈 간 픽스처 import, 기존 관례) — 인증된 사용자의 `/auth/verify/resend`가 한도 전까지 204이고 메일 발송 경로를 타지 않는다. 3) 단위 테스트는 `_refused(...).headers`를 딕셔너리 전체로 단언해 `Retry-After` 외 헤더가 붙으면 실패한다 — 계약과 같은 엄격함. 4) 경로 테스트는 시간도 `125.5`로 고정해 분 경계에서 흔들리지 않는다. 5) 커밋 작성자 이메일은 이 브랜치 이전 커밋들과 같은 값. 6) RED·GREEN 로그의 `StarletteDeprecationWarning`·`AuthlibDeprecationWarning`은 기존 경고. **T1 쪽 남은 차단 없음** — 다음은 T2.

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`8ce3f42`. Claude 독립 검토 **통과(결함 0건)**: T2 테스트 줄 18개 노드 집중 실행 27 passed(`--no-cov`, 2.12초 — 매개변수 포함), 다섯 테스트 파일 전체 51 passed(`--no-cov`), 변경 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range dbc8a1d..8ce3f42` rc=0, 커밋 변경 파일 10개 = 태스크 `수정 파일` 그대로, `deploy`·`scripts`·`pyproject.toml`·`uv.lock`·`frontend`·`docs`·`specs` 변경 0, 트레일러 `Task: 118-T2`·`Dev-Source: e7ef372`·`Co-Authored-By: Codex`. RED(`red.log`: `ImportError` 2건 — `failure_category`·`youtube_metadata`, `red-extra.log`: 수집 가능한 추가 테스트 11 failed — argv·타임아웃·`OSError`·범주 문구·부분 파일·조회/라이브 경고) → GREEN 27 passed → 전체 VERIFY 2803 passed·2 skipped·13 deselected·100%(TOTAL 8499문·1900분기, T1 대비 +27)·ruff·format 897 files·mypy 121 files·커밋 훅 5개(agent scope 포함) 통과는 Codex 원문 로그(`.agent-reports/118-T2.md`·`118-T2/`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 T2 네 파일 — `git ls-tree 8ce3f42` blob(`459c966…`·`0215033…`·`32581df…`·`25b903b…`)과 `git show 8ce3f42:<경로> | sha256sum`(`af647d6c…`·`f9dd193b…`·`ced7d3f4…`·`fb29fa6e…`)이 표·`dev-source.sha256`과 같고 `dev-release-source` 원본과 `cmp` 바이트 일치. 2.4 — argv `[..., "--", url]`·`timeout=300`, 타임아웃 `TransientError(... timeout)`, `OSError` `RuntimeError(... runtime)`, 범주 일곱 개 + 복합 힌트 우선순위(`rate` 먼저)·`bytes`·`None`, `network`만 `TransientError`, `.part`·`.ytdl`·빈 파일·디렉터리 제외, 조회·라이브 경고 `"YouTube lookup|live: <범주>"`, `probe_live` `OSError` → `"could not read the stream"`, `lookup_title` 키 없음 무요청·`X-Goog-Api-Key` 헤더·`timeout=3.0`·HTTP 403·빈/201자 제목·다른 id → `None`. 비밀 노출 — 모든 새 테스트가 `SECRET`·`https://`가 예외 문구·`caplog.text`에 없음을 단언. 5.1 — `youtube_api_key_absent` autouse `delenv(raising=False)`, 두 픽스처 모두 한 줄 docstring(T1 관찰 1 해소). 기존 네 다운로드 테스트 무변경(추가만). 5.4 — HTTP는 `youtube_metadata.httpx.get`, 서브프로세스는 `subprocess.run` 패치만, 네트워크·`.env`·`time.sleep` 없음.
  - 관찰(결함 아님): 1) `test_download_failure_names_the_category_not_stderr`는 범주 두 개(`rate`·`network`)만 매개변수화한다 — 나머지 범주의 문구는 `test_failure_category_maps_each_hint`가 덮고, 두 예외 종류(`RuntimeError`·`TransientError`)는 모두 확인되므로 충분. 2) 다운로드 실패 테스트는 비밀 부재만 단언하고 경고 로그 내용은 단언하지 않는다 — 계약 2.4가 다운로드 경고를 요구하지 않으므로 범위 안. 3) `test_lookup_http_error_returns_none`은 403 `raise_for_status` 경로만 보고 전송 오류(`httpx.ConnectError`)는 따로 보지 않는다 — 커버리지 100%이고 계약은 "HTTP 오류"만 고정. 4) RED는 ImportError 때문에 두 번(전체 18개 → 수집 가능한 10개) 돌렸고 원문이 `red.log`·`red-extra.log`로 나뉘어 있다. 5) 이 검토 중 노드 목록 추출을 잘못해 전체 테스트가 백그라운드로 시작됐다가 결과 전에 바로 중단했다 — 결과는 판정에 쓰지 않았다. **T2 쪽 남은 차단 없음** — 다음은 T3(시작 전 `as_completed` 7곳은 Codex가 T2 시작 때 계약 5.3과 일치 확인).

### T3 모든 청크 분류가 끝난 뒤 제출 순서대로 기록한다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_orchestrator.py::test_process_chunks_records_in_submission_order_after_every_worker_finishes, tests/live_tracking_fixtures.py, tests/test_analysis_hooks_finished.py, tests/test_analysis_hooks_isolation.py, tests/test_analysis_hooks_progress.py, tests/test_analysis_timing.py, tests/test_analysis_timing_pre_merge.py, tests/test_live_tracking_open.py
- 수정 파일: src/setlister/ingest/orchestrator.py, tests/test_orchestrator.py, tests/live_tracking_fixtures.py, tests/test_analysis_hooks_finished.py, tests/test_analysis_hooks_isolation.py, tests/test_analysis_hooks_progress.py, tests/test_analysis_timing.py, tests/test_analysis_timing_pre_merge.py, tests/test_live_tracking_open.py
- 메모: contract 2.8, 5.3. 새 테스트는 가짜 실행기(`submit`이 미리 만든 `Future`를 돌려주고 `__exit__`에서 **역순으로** 결과를 채움)와 `replace_chunk_segments` 기록 대역으로, (1) 실행기 `__exit__` 전에는 기록이 없고 (2) 기록 순서가 제출 순서(청크 0, 1, 2)이며 (3) 실패 청크는 `FAILED`로 남음을 단언한다.
  7곳 패치 제거는 contract 5.3대로 패치만 지운다 — 기대값 변경 금지. 제거 뒤 `rg -n "orchestrator.as_completed" tests` 0건.
  RED: 새 테스트만 → 후보의 `as_completed` 경로는 완료 순서(역순)로 기록해 순서 단언 실패.
- 커밋: `fix(ingest): adopt Dev e7ef372 chunk writes after classification`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`7dbe57d`. Claude 독립 검토 **통과(결함 0건)**: T3 집중 실행 — `test_orchestrator.py`와 5.3 여섯 테스트 파일·`live_tracking_fixtures.py`를 쓰는 `test_live_tracking_*.py` 전부 99 passed(`--no-cov`, 16.18초), `agent_scope.py --range 2276ec1..7dbe57d` rc=0, 커밋 변경 파일 9개 = 태스크 `수정 파일` 그대로, `deploy`·`scripts`·`pyproject.toml`·`uv.lock`·`frontend`·`docs`·`specs` 변경 0, 트레일러 `Task: 118-T3`·`Dev-Source: e7ef372`·`Co-Authored-By: Codex`. RED(`118-T3-red.log`: 후보 `orchestrator.py:70` `as_completed`가 `__exit__` 전에 결과를 기다려 faulthandler 6초 타임아웃) → GREEN 1 passed(`118-T3-green.log`) → 전체 VERIFY 2804 passed·2 skipped·13 deselected·100%(TOTAL 8498문·1900분기, `orchestrator.py` 32문·6분기)·ruff·format 897 files·mypy 121 files·커밋 훅 5개(agent scope 포함) 통과는 Codex 원문 로그(`.agent-reports/118-T3.md`·`118-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 T3 — `git ls-tree 7dbe57d` blob `743f793…`, `git show 7dbe57d:src/setlister/ingest/orchestrator.py | sha256sum` `2fb71adf…`가 표·`dev-source.sha256`과 같고 `dev-release-source` 원본과 `cmp` 바이트 일치. 2.8 — `with executor_factory()` 블록은 제출만 하고, 블록을 나온 뒤(모든 워커 종료 뒤) `future_to_chunk.items()` 삽입 순서 = 제출 순서로 상태·구간을 기록, 예외 청크는 `FAILED`·기록 없음, 마지막에 `session.commit()` 한 번. 새 테스트는 가짜 실행기 `__exit__` 안에서 기록 0건·청크 4개 모두 `PENDING`을 확인한 뒤 청크 3 실패·2→1→0 역순 완료를 채우고, 결과로 기록 순서 `[0, 1, 2]`·청크 3 `FAILED`를 단언 — tasks 메모 (1)~(3) 충족. 5.3 — 일곱 곳 모두 패치 줄(또는 단일 패치 `with`)만 제거, 단언·기대값 무변경, `rg -n "orchestrator.as_completed" tests` 0건, `test_analysis_hooks_isolation.py`만 `patch` import가 남지 않아 제거(다른 파일은 `patch.object` 사용 중이라 유지).
  - 관찰(결함 아님): 1) RED는 tasks 메모가 예상한 "순서 단언 실패"가 아니라 후보가 미완료 Future를 `as_completed`로 기다리는 교착(타임아웃)으로 드러났다 — 같은 결함(실행기 종료 전 기록 시도)의 다른 증상이고 RED 의미는 성립. 회귀 시 제한 없는 실행이 멈출 수 있다는 점은 Codex 보고에 적혀 있다. 2) `test_analysis_timing.py`에서 패치와 함께 그 패치를 설명하던 주석 한 줄("tie order" 고정)도 지웠다 — 주석만이고 단언은 그대로라 5.3 "패치만 지운다"의 취지 안. 3) 새 테스트는 `session.commit()` 호출 횟수를 따로 단언하지 않는다 — 기존 테스트와 커버리지 100%가 덮고 tasks 메모가 요구하지 않음. **T3 쪽 남은 차단 없음** — 다음은 T4.

### T4 PANNs가 1초 미만 마지막 조각을 0으로 채워 추론한다
- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_segment_panns.py::test_panns_scorer_pads_a_sub_second_final_piece
- 수정 파일: src/setlister/segmentation/panns.py, tests/test_segment_panns.py
- 메모: contract 2.8. 기존 `fake_panns_inference`를 쓴다. 입력 `30 * PANNS_SAMPLE_RATE + 10` 샘플 → `detector.window_lengths == [30 * PANNS_SAMPLE_RATE, PANNS_SAMPLE_RATE]`, 결과 행 수 31(마지막 조각은 `ceil(10 / SR) = 1`초). 기존 70초 테스트(마지막 10초 조각, 패딩 없음)가 다른 분기를 덮는다.
  RED: 후보는 길이 10인 조각을 그대로 넘겨 `window_lengths` 단언 실패.
- 커밋: `fix(segmentation): adopt Dev e7ef372 PANNs short tail padding`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`770b2b5`. Claude 독립 검토 **통과(결함 0건)**: T4 집중 실행 — `tests/test_segment_panns.py` 6 passed(`--no-cov`, 3.86초, 가짜 `fake_panns_inference`만·실제 모델 없음), `agent_scope.py --range dabaf5a..770b2b5` rc=0, 커밋 변경 파일 2개 = 태스크 `수정 파일` 그대로(+17줄, 삭제 0), `deploy`·`scripts`·`pyproject.toml`·`uv.lock`·`frontend`·`docs`·`specs` 변경 0, 트레일러 `Task: 118-T4`·`Dev-Source: e7ef372`·`Co-Authored-By: Codex`. RED(`118-T4-red.log`: `[960000, 10] != [960000, 32000]`) → GREEN 1 passed(`118-T4-green.log`) → 전체 VERIFY 2805 passed·2 skipped·13 deselected·100%(TOTAL 8500문·1902분기, `panns.py` 62문·10분기)·ruff·format 897 files·mypy 121 files·커밋 훅 5개(agent scope 포함) 통과는 Codex 원문 로그(`.agent-reports/118-T4.md`·`118-T4-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 T4 — `git ls-tree 770b2b5` blob `6ac377d…`, `git show 770b2b5:src/setlister/segmentation/panns.py | sha256sum` `2df1654e…`가 표·`dev-source.sha256`과 같고 `dev-release-source` 원본과 `cmp` 바이트 일치. 2.8 — 30초 창 루프에서 `seconds = ceil(len(piece) / SR)`를 패딩 **전** 원래 길이로 계산하고, `len(piece) < PANNS_SAMPLE_RATE`(32000)일 때만 `np.pad(piece, (0, SR - len(piece)))`(기본 `constant` 0)로 정확히 1초까지 채운 뒤 추론, 프레임은 `seconds * 100`으로 잘라 마지막 조각이 행 1개만 낸다. 새 테스트 입력 `30 * SR + 10` → `window_lengths == [960000, 32000]`·`probs.shape == (31, CLASS_COUNT)` — tasks 메모 그대로. 1초 이상 꼬리(기존 70초 테스트의 10초 조각)는 패딩 없이 그대로 — 다른 분기.
  - 관찰(결함 아님): 1) 입력이 모두 0이라 새 테스트는 채운 값이 0인지 자체는 구분하지 못한다 — 패딩 길이·출력 행 수만 고정하고 값은 `np.pad` 기본값과 Dev 원본 바이트 일치로 보장(Codex 보고와 같은 판단). 2) 1초 이상·1초 단위가 아닌 꼬리(예: 1.5초)는 채우지 않고 그대로 넘긴다 — Dev 원본 동작 그대로이고 계약 2.8은 1초 미만만 정한다. 3) 실제 PANNs 모델의 1초 입력 출력 프레임 수·Dev 수치 비교는 이 검토 범위 밖(실모델 금지). **T4 쪽 남은 차단 없음** — 다음은 T5.

### T5 모니터 시작이 탐색 중 생긴 다른 녹화와 경합하면 409다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_monitors_api.py::test_start_monitor_conflicts_when_another_recording_appears_during_the_probe
- 수정 파일: src/setlister/api/routers/monitors.py, tests/test_monitors_api.py
- 메모: contract 2.7. 기존 파일의 픽스처를 쓰고, 패치한 `probe_live`가 **같은 사용자**의 `RECORDING` 소스를 별도 세션으로 커밋한 뒤 정상 탐색 결과를 돌려준다. 응답 409 `"a monitor is already recording"`, 소스 행은 그 하나뿐, `StreamMonitorRecord` 0개, `run_monitor` 미호출.
  메모리 DB가 `StaticPool` 한 연결을 나눠 쓰므로 별도 세션 커밋이 요청 세션과 같은 연결에서 일어난다. 이 픽스처로 경합을 만들 수 없으면(잠금·트랜잭션 오류) 다른 우회를 만들지 말고 멈추고 보고한다.
  RED: 후보는 확인 뒤 무조건 INSERT라 201.
- 커밋: `fix(monitor): adopt Dev e7ef372 atomic monitor start`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`42e2360`. Claude 독립 검토 **통과(결함 0건)**: `tests/test_monitors_api.py` 집중 실행 5 passed(`--no-cov`, 2.77초 — 새 경합 테스트 + 정상 201 테스트 포함), 변경 두 파일 `ruff check`·`ruff format --check` 통과, `agent_scope.py --range 26249f4..42e2360` rc=0, 커밋 변경 파일 2개 = 태스크 `수정 파일` 그대로, `deploy`·`scripts`·`pyproject.toml`·`uv.lock`·`frontend`·`docs`·`specs` 변경 0, 트레일러 `Task: 118-T5`·`Dev-Source: e7ef372`·`Co-Authored-By: Codex`. RED(`118-T5-red.log`: 1 failed `assert 201 == 409` — 26249f4에서 정정한 메모와 같음, 테스트 패치는 `118-T5-red.patch`로 보존) → GREEN 1 passed → 전체 VERIFY 2806 passed·2 skipped·13 deselected·100%(TOTAL 8501문·1904분기, T4 대비 +1 테스트)·ruff·format 897 files·mypy 121 files·커밋 훅 5개(agent scope 포함) 통과는 Codex 원문 로그(`.agent-reports/118-T5.md`·`118-T5-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 4절 T5 행 — `git ls-tree 42e2360` blob `ded2838…`, `git show 42e2360:<경로> | sha256sum` `fba3de83…`이 표·`dev-source.sha256` 74행과 같고 `dev-release-source` 원본과 `cmp` 바이트 일치(부모 blob `15e8153…`에서 바뀜). 2.7 — 먼저 녹화 중 확인(409) → `probe_live` → `insert(SourceRecord).from_select(…, select(literal…).where(~active.exists())).returning(SourceRecord)`, 반환 `None`이면 409 `"a monitor is already recording"`, 그 뒤에만 `StreamMonitorRecord` 추가·커밋·`run_monitor` 예약. 새 테스트는 패치한 `probe_live`가 `factory()` 별도 세션으로 **같은 사용자**의 `RECORDING` 소스를 커밋(`StaticPool` 한 연결 — 잠금·트랜잭션 오류 없이 경합 재현)한 뒤 정상 결과를 돌려주고, 409·본문·소스 행 1개(그 사용자·`RECORDING`)·모니터 0개·`run_monitor` 미호출을 단언. 정상 201 — 기존 `test_start_monitor_stores_canonical_recording_and_schedules_it` 무변경 통과: **다른 사용자**의 녹화가 있어도 201, `literal(… .value)`로 넣은 `status`·`platform`이 `SourceStatus.RECORDING`·`Platform.YOUTUBE`로 읽히고 제목·채널·썸네일(값/`None` 두 경우)·응답 본문·`run_monitor` 호출 인자 그대로. 격리 — `authed_client`(테스트마다 새 메모리 DB) 재사용, 패치는 `monitors` 모듈 속성(`configured_processor`·`run_monitor`·`probe_live`)만, 네트워크·서브프로세스·`.env`·`time.sleep` 없음. 기존 테스트는 추가만(변경 0).
  - 관찰(결함 아님): 1) 경합으로 만든 소스는 `platform`·`source_url`이 비어 있다 — 테스트 대역일 뿐이고 409 판단은 `user_id`·`status`만 본다. 2) 경합 409 뒤 요청 세션은 커밋 없이 닫혀 INSERT 0행이 남지 않는다(소스 1행 단언으로 확인). 3) 원자성은 SQLite의 쓰기 직렬화에 기대는 Dev 설계(코드 주석)이고, 다른 DB 엔진의 격리 수준 검증은 이 스펙 범위 밖. 4) 커밋 전 RED 메모(201)는 `26249f4`에서 이미 정정돼 로그와 일치. 5) 집중 실행 로그의 `StarletteDeprecationWarning`·`AuthlibDeprecationWarning`은 기존 경고. **T5 쪽 남은 차단 없음** — 다음은 T6(T2 `youtube_metadata` 선행 충족).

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
