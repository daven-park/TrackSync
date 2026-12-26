# 087 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-33, ERD, 계약 색인, DESIGN.md, README)는 스펙 정의 커밋에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%). 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22).
- 테스트에서 실제 yt-dlp·ffmpeg·네트워크·`time.sleep`을 부르지 않는다(`subprocess.run` 흉내, `run_monitor`는 `popen`·`clock`·`sleep` 인자로 가짜를 넣는다). 실제 `data/`를 건드리지 않는다(`isolated_data_root`). 새 의존성 없음.
- 아키텍처 가드: `ingest`는 `setlister.api`를 import하지 않는다, ML 라이브러리 금지, 새 최상위 패키지 금지(`tests/test_architecture.py`).
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**. 프런트 응답은 가드로(`as` 없음).
- **빈 껍데기 금지**(086 교훈): 다음 태스크가 채울 자리를 "비어 있다"고 고정하는 테스트를 만들지 않는다.

## 기존 테스트 변경
- T1: `tests/test_db_enums.py` — `SourceStatus` 값 목록이 ERD와 같아야 하므로 맨 앞에 `"recording"`(T1 STOPPED 뒤 보완).
- T6: `tests/test_startup_recovery.py`·`tests/test_auth.py` lifespan 테스트(T6 STOPPED 뒤 보완 — 새 시작 훅이 실제 기본 DB에 닿지 않게) — `recover_monitors_on_startup`도 흉내 낸다(서버 시작 때 실제 스레드가 돌지 않게). 기존 기대는 그대로.
- T9: `tests/test_job_status.py`·`tests/test_notifications_api.py` — 새 상태·종류를 더하는 테스트만 추가, 기존 기대는 그대로.
- T10: `frontend/src/lib/notifications.test.ts:38`의 `NOTIFICATION_TEXT` 전체 `toEqual` 기대에 `stream_song: "실시간 모니터가 노래 구간을 감지했어요"`를 더한다(T10 STOPPED 뒤 보완). 그리고 상태 목록을 통째로 고정한 프런트 테스트가 있으면(grep `"queued", "downloading"` frontend/src) 맨 앞에 `"recording"`이 더해진 값으로 고친다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T2 |
| AC-2 | T3 |
| AC-3 | T5, T17 |
| AC-4 | T4 |
| AC-5 | T6 |
| AC-6 | T1, T7 |
| AC-7 | T8 |
| AC-8 | T9 |
| AC-9 | T10 |
| AC-10 | T11 |
| AC-11 | T12 |
| AC-12 | T13 |
| AC-13 | T14 |
| AC-14 | T15 |
| AC-15 | T16 |
| AC-16 | T16 (VERIFY와 spec-verify) |
| AC-17 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-18 | (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 녹화 중 상태와 모니터 테이블이 있다
- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_db_enums.py (기존 `SourceStatus` 값 목록 기대의 맨 앞에 `"recording"`을 더한다 — ERD 값 목록과 같게; 다른 enum 기대는 그대로), integration — tests/test_stream_monitor_model.py (새 파일. `StreamMonitorRecord`를 `recording` 작업과 함께 저장·조회 — 기본값 `stop_requested=False`·`detected_segments=0`·`stop_reason`/`ended_at` None; `NotificationKind.STREAM_SONG` 알림 저장; `INCOMPLETE_SOURCE_STATUSES`에 `RECORDING`이 없다)
- 수정 파일: src/setlister/db/models.py
- 메모: 계약 "데이터". 임시 DB 픽스처는 기존 모델 테스트와 같게.
- 커밋: feat(db): add the recording status and stream monitors
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (df374c2)

### T2 라이브인지 확인하고 녹화·창 추출 명령을 만든다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_live.py (새 파일. AC-1 전부 — `patch("subprocess.run", …)`; `recorder_command` 실제/가짜; `extract_window` 인자와 반환 경로)
- 수정 파일: src/setlister/ingest/live.py
- 메모: 계약 "라이브". `pytestmark = pytest.mark.unit`. `SETLISTER_FAKE_LIVE`는 `monkeypatch.setenv`/`delenv`.
- 커밋: feat(ingest): probe a live stream and build recorder commands
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (e9c1df8)

### T3 새로 녹화된 구간에서 노래를 감지하면 알린다
- 담당: Codex
- AC: AC-2
- 테스트: integration — tests/test_monitor.py (새 파일. `check_window`: `extract_window`를 흉내(`monkeypatch.setattr(monitor, "extract_window", …)`), 분류기 흉내로 singing 2·talk 1 → 개수·마지막 위치·알림 1개; singing 없음 → 변화·알림 없음; 추출 예외 → 모니터 그대로·예외 안 던짐)
- 수정 파일: src/setlister/ingest/monitor.py
- 메모: 계약 "모니터 작업자" `live_path`·`check_window`. 이 태스크는 이 두 함수만 만든다(다른 함수는 다음 태스크에서 같은 파일에 더한다).
- 커밋: feat(ingest): notify songs detected while a live is recording
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (03630b7)

### T4 녹화가 멈추면 같은 작업을 일반 분석으로 넘긴다
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_monitor.py (`finish_monitor`: 파일 있음 → `stop_reason`·`ended_at`, 작업이 `process_upload_job`(흉내)에 같은 id·경로로 넘어가고 그 전에 `queued`; 파일 없음·0바이트 → `failed`, `job_failed` 알림, 폴더 삭제; `process_upload_job` 예외 → 다시 던지지 않음)
- 수정 파일: src/setlister/ingest/monitor.py
- 메모: 계약 `finish_monitor`.
- 커밋: feat(ingest): turn a stopped recording into an ordinary job
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (7d2d58d)

### T5 녹화를 지켜보다 끝·중지·8시간에 멈춘다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_monitor.py (`run_monitor`: 가짜 프로세스(`poll`·`send_signal`·`wait`·`kill` 기록)·가짜 시계·`sleep` 흉내 — 스스로 종료 → `ended`; `stop_requested` → 중지 신호·`stopped`; 시계가 8시간 → 중지 신호·`limit`; `wait` 시간 초과 → `kill`; 검사 간격마다 `probe_duration`(흉내 — 600, 1205를 차례로 반환) 뒤 `check_window` 호출 구간 `(0, 600)`, `(600, 1205)`, `probe_duration` 예외면 그 검사 건너뜀; 끝에 `finish_monitor`(흉내)가 이유와 함께 불림)
- 수정 파일: src/setlister/ingest/monitor.py
- 메모: 계약 `run_monitor`. Windows에서는 녹화 프로세스 그룹을 따로 만들고 CTRL_BREAK_EVENT로 중지한다. 다른 OS는 SIGINT를 유지한다. `SessionLocal`은 테스트 DB로 바꾼다(기존 `run_*_job` 테스트 방식). `ponytail:` 주석 포함.
- 커밋: feat(ingest): watch a live recording until it ends, stops or hits the limit
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3ea28b4)

### T6 서버가 다시 시작되면 녹화된 만큼 일반 작업으로 넘긴다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_monitor.py (`recover_monitors`: `recording` 작업 2개(하나는 모니터 행 없음) → 있는 것 id 반환, 없는 것 `failed`; `recover_monitors_on_startup`이 스레드에서 `finish_monitor(INTERRUPTED)`; `recover_incomplete_sources`가 `recording` 작업을 그대로 둔다), tests/test_startup_recovery.py (기존 시작 테스트 — 파일에 autouse 픽스처로 `setlister.api.main.recover_monitors_on_startup`을 흉내 내 기존 세 테스트가 실제 기본 DB에 닿지 않게 하고, `test_startup_triggers_incomplete_source_recovery` 옆에 새 훅도 불리는지 한 줄 확인. 기존 기대는 그대로), tests/test_auth.py (기존 lifespan 테스트 — `patch("setlister.api.main.recover_on_startup")` 옆에 `recover_monitors_on_startup`도 흉내 내고 불렸는지 확인)
- 수정 파일: src/setlister/ingest/monitor.py, src/setlister/api/main.py
- 메모: 계약 `recover_monitors`·`recover_monitors_on_startup`.
- 커밋: feat(ingest): recover interrupted live recordings on startup
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (33e35fe)

### T7 모니터를 시작한다
- 담당: Codex
- AC: AC-6
- 테스트: integration — tests/test_monitors_api.py (새 파일. AC-6 — `probe_live`·`run_monitor` 흉내, 201 본문 필드, 작업 `recording`·`source_url` 정규형·모니터 행, 422 세 경우(동의·주소·`LiveProbeError` 문구), 409, 403(미인증), 401)
- 수정 파일: src/setlister/api/routers/monitors.py, src/setlister/api/schemas.py, src/setlister/api/main.py
- 메모: 계약 "API" 시작 순서·`MonitorOut`. `authed_client`·미인증 사용자 픽스처는 085 테스트(`tests/test_email_verified_gate.py`) 방식.
- 커밋: feat(api): start a live stream monitor
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (8313ad1)

### T8 내 모니터를 보고 중지한다
- 담당: Codex
- AC: AC-7
- 테스트: integration — tests/test_monitors_api.py (`GET /monitors` 내 것만·최신순·20개·필드; `POST /monitors/{id}/stop` 202·`stop_requested`, 남의 것·없음 404, 끝난 것 409, 401)
- 수정 파일: src/setlister/api/routers/monitors.py, src/setlister/api/schemas.py
- 메모: 계약 "API".
- 커밋: feat(api): list and stop live stream monitors
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (44ab131)

### T9 녹화 중 작업과 감지 알림을 기존 API가 돌려준다
- 담당: Codex
- AC: AC-8
- 테스트: integration — tests/test_job_status.py (`recording` 작업의 `GET /jobs/{id}` 200·단계 모두 미완료·`progressText` "실시간 녹화 중", `GET /jobs` 목록에 포함), tests/test_notifications_api.py (`stream_song` 알림이 응답에 나온다)
- 수정 파일: src/setlister/api/routers/jobs.py
- 메모: 계약 "작업·알림". 알림 라우터는 바뀌지 않아야 한다(바꿔야 하면 STOPPED).
- 커밋: feat(api): report recording jobs and stream song notices
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b543a1b)

### T10 프런트가 녹화 중 상태와 감지 알림을 안다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/lib/job-status.test.ts (새 파일. `isJobStatus("recording")`, 라벨·클래스, `isFinished("recording")` false), frontend/src/lib/notifications.test.ts (`stream_song` 가드·문구)
- 수정 파일: frontend/src/lib/job-status.ts, frontend/src/lib/notifications.ts
- 메모: 계약 "`lib/job-status.ts`"·"`lib/notifications.ts`". "기존 테스트 변경" T10.
- 커밋: feat(ui): know recording jobs and stream song notices
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (7558701)

### T11 결과 화면이 녹화 중 작업을 모니터로 안내한다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/components/job-progress.test.tsx (`status="recording"` → 상태 "실시간으로 녹화하고 있어요", 안내 문구, 링크 "모니터 보기" `href="/monitor"`, 단계 목록 없음)
- 수정 파일: frontend/src/components/job-progress.tsx
- 메모: 계약 "결과 화면". next/link는 기존 테스트 방식대로.
- 커밋: feat(ui): point a recording job to the monitor
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b8b2c39)

### T12 프런트가 모니터 API를 부른다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/lib/monitors.test.ts (새 파일. 세 함수 상태 코드별 결과, `startMonitor` 본문 `{url, consent: true}`, 422 `detail` 전달, 가드 실패 → failed, `credentials: "include"`, `STOP_REASON_LABEL`)
- 수정 파일: frontend/src/lib/monitors.ts
- 메모: 계약 "`lib/monitors.ts`".
- 커밋: feat(ui): call the monitor API
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (372ff58)

### T13 동의해야 모니터를 시작할 수 있다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/components/monitor-start-form.test.tsx (새 파일. `vi.mock("@/lib/monitors", …)`. 동의 전 비활성, 제출 → `startMonitor(url)`·`onStarted`, 422 세 문구, 409·403·실패 문구, 안내 문구 존재)
- 수정 파일: frontend/src/components/monitor-start-form.tsx
- 메모: 계약 "시작 폼". 아이콘 `Radio`·`ShieldAlert`.
- 커밋: feat(ui): start a monitor after consent
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (42a57f9)

### T14 녹화 카드가 경과·감지를 보여 주고 중지한다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/components/live-monitor-card.test.tsx (새 파일. 가짜 타이머 — 경과 `00:00:05 / 08:00:00`이 1초 뒤 `00:00:06`, progressbar 값, 감지 개수·마지막 감지(`null` → "아직 없음"), "중지하고 분석" → `stopMonitor(jobId)`·`onStopped`, 실패 문구, 언마운트 시 타이머 정리)
- 수정 파일: frontend/src/components/live-monitor-card.tsx
- 메모: 계약 "녹화 카드". `formatTimestamp`는 기존 lib 것. 아이콘 `Square`.
- 커밋: feat(ui): show the live recording card
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (156b3b5)

### T15 모니터 화면이 상태별로 폼·카드·지난 목록을 보인다
- 담당: Codex
- AC: AC-14
- 테스트: unit — frontend/src/components/monitor-board.test.tsx (새 파일. `vi.mock("@/lib/monitors", …)`, 폼·카드는 흉내. 불러오는 중·signedOut·failed·녹화 중 없음(폼)·녹화 중(카드 + 5초 뒤 다시 부름, 언마운트 정리)·지난 목록(이유 라벨·"결과 보기" 링크·failed는 "녹화된 내용 없음")·비어 있음), frontend/src/app/monitor/page.test.tsx (새 파일. h1·설명·보드 흉내)
- 수정 파일: frontend/src/components/monitor-board.tsx, frontend/src/app/monitor/page.tsx
- 메모: 계약 "모니터 화면". 날짜 형식은 기존 job-list의 날짜 함수를 재사용(있으면).
- 커밋: feat(ui): add the stream monitor page
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (961668f)

### T16 실제 서버로 라이브를 모니터하고 중지해 결과를 연다
- 담당: Codex
- AC: AC-15, AC-16
- 테스트: e2e — frontend/e2e/stream-monitor.spec.ts (새 파일. `/monitor`에서 주소 `https://www.youtube.com/watch?v=e2eLive0001` 입력·동의·시작 → 영역 "녹화 중인 모니터"와 "녹화 중" → "중지하고 분석" → 지난 모니터에 "직접 중지"와 "결과 보기" → 누르면 `/jobs/<id>`이고 분석이 끝난다(무음 + stub 분류기)), frontend/e2e/e2e-env.ts (`SETLISTER_FAKE_LIVE: "1"`)
- 수정 파일: frontend/e2e/stream-monitor.spec.ts, frontend/e2e/e2e-env.ts
  - 유형: 확인 테스트 — T1~T15 뒤 처음부터 통과한다. 가드 확인: "직접 중지" 기대를 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: 가짜 녹화는 실제 ffmpeg가 무음을 실시간으로 녹화한다. 중지 후 전환·분석까지 시간이 걸리면 `expect(…).toBeVisible({ timeout })`를 넉넉히. 다른 스펙이 같은 e2e 계정을 쓰므로 테스트 끝에 녹화 중 모니터가 남지 않게(실패 시 `afterEach`에서 `POST /monitors/{id}/stop`). VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): monitor a live stream and open its result
- [x] RED N/A (확인 테스트, 가드: "직접 중지" 한 글자 변경 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (c64775f)

### T17 fix: 녹화가 실패해도 작업이 녹화 중에 남지 않는다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_monitor.py (`popen`이 `FileNotFoundError` → `finish_monitor`(흉내)가 `INTERRUPTED`로 불림; 반복 중 `session.refresh`(또는 `check_window`)가 예상 못 한 예외 → 살아 있는 프로세스 `kill`·`wait` 후 `INTERRUPTED`로 `finish_monitor`; 예외를 밖으로 던지지 않음)
- 수정 파일: src/setlister/ingest/monitor.py
- 메모: 계약 "모니터 작업자" `run_monitor`의 "실패해도 `recording`에 남지 않는다"(2026-12-05 검토 — 그렇지 않으면 그 사용자가 409로 막힌다). 기존 T5 테스트 기대는 그대로.
- 커밋: fix(ingest): never leave a failed recording stuck in recording
- [x] RED (구현 전 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (7dc0afd)
