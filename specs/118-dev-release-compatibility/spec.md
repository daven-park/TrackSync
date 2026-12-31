---
id: "118"
title: Dev 릴리스 e7ef372 호환 반영 (Dev 원본 17개 파일을 후보 브랜치에 넣기 — 16개 바이트 그대로, monitor.py는 큐·측정기 병합)
status: Done
milestone: Post-MVP
domains: [ING, IDN, SEG, UI]
prd: []
depends_on: ["112", "116"]
---

# 118 Dev 릴리스 e7ef372 호환 반영

> 작성 기준: 후보 브랜치 `integration/dev-tracksync`, HEAD `1169256`(`src/`는 `ad0fdb9`와 같음). 이 브랜치는 **Dev 후보 전용**이다.
> 입력: Dev에서 지금 돌고 있는 릴리스 `e7ef372`(로컬 git에 커밋이 없음)의 원본 17개 파일 `../qa/.agent-reports/orca-handoff/dev-release-source/`,
> 해시 목록 `../qa/.agent-reports/orca-handoff/dev-source.sha256`(17개 모두 일치 확인, 2026-12-24 설계 중 재확인), 호환성 검토 `../tracksync-integration/.agent-reports/dev-compat.md`(이하 "보고서").
> 사용자 승인: Dev 배포(2026-12-24). 이 스펙은 **그 배포 후보를 만드는 코드 반영만** 한다 — Dev 접근·배포·`.env`·데이터·모델·설치 없음.

## 배경

Dev에는 저장소에 없는 릴리스 `e7ef372`가 올라가 있다. 후보 브랜치에는 그 뒤에 112(분석 측정기)·116(기록 활성화) 같은 통합 작업이 쌓였다.
후보를 Dev에 올리면 Dev의 운영 수정(인증 요청 제한, YouTube 오류 분류, 분석 큐, 모니터 경합 등)이 **사라진다**. 그래서 Dev 원본을 후보에 먼저 넣어야 한다.

보고서는 "기준 `9d066fb`에서 가져오기 브랜치를 만들어 17개를 커밋한 뒤 병합"을 제안했다. 그 가져오기 커밋은 **게이트를 통과하지 못한다** — Dev는 백엔드 테스트 없이 배포돼, 그 커밋 혼자서는 기존 테스트가 깨지고 커버리지 100%를 못 채운다.
CONTRIBUTING(태스크 1개 = 커밋 1개, 커버리지 100%를 유지한 채로만 커밋)과 어긋나므로 **그 방식은 쓰지 않는다**(D1).

### 실제 코드 대조 (읽기만)

1. **텍스트 충돌은 `src/setlister/ingest/monitor.py`뿐이다.** 나머지 16개는 후보 쪽이 기준 `9d066fb`와 같다(`git diff --quiet 9d066fb HEAD -- <파일>` 16개 모두 0). 그러니 Dev 판을 그대로 덮어쓰면 된다.
2. **`monitor.py` 충돌 두 곳.** Dev는 녹화 종료 분석을 공유 풀 `analyses`로 보내고(`submit(...).result()`), 후보(112)는 `timer_factory`로 측정기를 넘긴다. 둘은 독립이다 — 측정기는 잠금으로 보호되고 스레드 로컬 상태가 없으며, 모니터 스레드는 `.result()`에서 기다리므로 세션·측정기를 동시에 쓰지 않는다(보고서 3절). 병합본은 contract 3절이 바이트로 고정한다.
3. **Dev 원본 파일은 LF다**(17개 모두 `\r\n` 0개). 후보 저장소는 `core.autocrlf=true`라 작업 사본이 CRLF, 색인이 LF다. "바이트 그대로"는 **커밋된 blob**(LF)으로 판정한다(D2).
4. **그대로 깨지는 기존 테스트**: `patch("setlister.ingest.orchestrator.as_completed", iter)` 7곳(Dev가 `as_completed`를 없앰), `tests/test_mailer.py`의 `starttls.assert_called_once_with()`(Dev가 `context=`를 넘김). 모듈 전역 요청 카운터(`auth_limits`) 때문에 테스트끼리 한도를 나눠 쓰게 된다.
5. **116 T3이 같은 테스트를 고친다.** `../backend-integration`의 T3 작업 사본(읽기만)은 `tests/live_tracking_fixtures.py`(`as_completed` 패치가 162행으로 이동)·`tests/test_analysis_hooks_isolation.py`(37행 패치 유지)를 바꾼다. T3이 이 브랜치에 먼저 병합되므로(사용자·총괄 순서) 118 태스크는 **T3 병합 뒤의 파일**을 고친다(D6).
6. **T3 런처 `scripts/live_tracking.py`는 `uvicorn.run(app, host, port, workers=1)`만 쓴다.** Dev 이미지 CMD의 `--root-path /api --proxy-headers --forwarded-allow-ips=* --no-access-log`와 다르다. `auth_limits`는 "프록시 헤더는 ASGI 서버만 해석"을 전제로 클라이언트 IP를 키로 쓰므로 Dev 런처는 이 옵션을 맞춰야 한다 — **118 범위 밖, 118 뒤의 별도 스펙**(D8).
7. **Dev는 새 외부 동작을 이미 내보냈다**(429 인증 제한, 422 `{"code":"audio_unavailable","title":…}`, 업로드에 다시보기 링크 연결). 118은 이 동작을 **새로 만들지 않고 그대로 받는다** — contract 2절은 받아들이는 동작의 기록이지 새 설계가 아니다.

## 범위와 완료 조건

T1~T7. 태스크마다 **의존이 닫힌 Dev 파일 묶음 + 그 묶음이 게이트를 통과하는 데 필요한 테스트**를 한 커밋으로 넣는다. 어느 커밋도 게이트(백엔드 ruff·format·mypy·pytest 라인·브랜치 100%, 프런트 lint·typecheck·커버리지 100%·build·Playwright)를 깨지 않는다.
끝나면 spec-verify가 고정 test-pipeline 전체, 17개 바이트 대조(contract 4절), 통합 스모크(AC-8)를 확인한다.

바꾸지 않는 것: `deploy/**`(Dev 서버 파일은 서버에 있는 그대로 둔다), `scripts/**`(116 T3 런처 포함), `pyproject.toml`·`uv.lock`·`frontend/package.json`·`pnpm-lock.yaml`, 17개 밖의 `src/`·`frontend/src/` 제품 코드, `docs/`·`specs/README.md`·선행 스펙 문서(공유 문서 정리는 D9).

## 사용자 스토리

- 운영자로서 다음 Dev 배포가 지금 Dev에 있는 운영 수정(인증 제한·오류 분류·분석 큐·모니터 경합·PANNs 꼬리)을 하나도 되돌리지 않길 원한다.
- 운영자로서 그 위에 112 측정기·116 기록이 함께 들어가되, 녹화 종료 분석이 공유 큐를 거치면서도 측정기 규약(훅이 꺼지면 `timer`를 넘기지 않음)을 지키길 원한다.
- 개발자로서 반영 중 어느 커밋에서도 테스트·커버리지 게이트가 깨지지 않길 원한다.

## 요구사항

- R1 (바이트 보존). 아래 16개는 Dev 원본과 **blob이 같다**(contract 4절 표의 sha256·blob id): `frontend/src/components/submit-panel.tsx`, `frontend/src/components/submit-panel.test.tsx`, `src/setlister/api/{auth.py,auth_limits.py,mailer.py}`, `src/setlister/api/routers/{email_auth.py,jobs.py,monitors.py}`, `src/setlister/ingest/{analysis_queue.py,live.py,orchestrator.py,resume.py,size_check.py,youtube.py,youtube_metadata.py}`, `src/setlister/segmentation/panns.py`. 테스트를 통과시키려고 이 파일을 고치지 않는다.
- R2 (monitor 병합). `src/setlister/ingest/monitor.py`는 Dev 원본에 contract 3절 차이만 더한 파일이다 — Dev의 `analyses` 경유·mkdir 실패 조기 종료·폴링마다 커밋·`expire_on_commit` 전환과 112의 `timer_factory`·`timer=None` 분기·`ANALYSIS_HOOKS` 분기를 모두 유지한다.
- R3 (측정기 규약 유지). 훅이 꺼져 있으면 녹화 종료 분석은 `timer` 키워드 없이, 켜져 있으면 `timer=`와 함께, 어느 쪽이든 `analysis`로 시작하는 풀 스레드에서 `pipeline.process_upload_job`(호출 시점 속성 조회)을 부른다.
- R4 (게이트 유지). 각 태스크 커밋에서 백엔드 라인·브랜치 100%, 프런트 라인·브랜치·함수·구문 100%. `# pragma: no cover`·커버리지 제외·`skip`·`xfail`·단언 완화·임계값 변경을 추가하지 않는다.
- R5 (테스트만 맞춘다). 기존 테스트 변경은 contract 5절 목록뿐이다 — 기대값이 아니라 **없어진 패치 대상·바뀐 호출 인자**만 고친다.
- R6 (테스트 격리). 전역 요청 카운터와 `SETLISTER_YOUTUBE_API_KEY`는 테스트마다 초기화·제거된다 — 개발자 셸의 키가 테스트에서 네트워크를 부르지 않는다.
- R7 (범위). 새 제품 동작을 만들지 않는다. Dev 원본에 없는 제품 코드 변경은 `monitor.py` 병합 차이뿐이다.

## 수용 기준

- AC-1 (인증 묶음, T1). 네 파일이 R1대로 들어가고, 요청 제한(경로별 10/5, 창 초기화, `MAX_KEYS` 포화, `request.client` 없음, `Retry-After`)·세션 토큰 클레임 검사·STARTTLS 컨텍스트·다섯 경로의 의존성이 테스트로 고정된다.
- AC-2 (YouTube 진단 묶음, T2). 네 파일이 R1대로 들어가고, 다운로드 실패 범주·타임아웃·`OSError`·부분 파일 제외·`--` 인자, 조회·라이브의 `report_failure`·`OSError`, 제목 조회 5경우가 테스트로 고정된다. 로그·예외 문구에 stderr 원문·URL이 없다.
- AC-3 (청크 기록 순서, T3). `orchestrator.py`가 R1대로 들어가고, `as_completed` 패치 7곳이 사라진 채(기대값 그대로) 통과하며, 모든 청크가 끝난 뒤 제출 순서대로 기록됨이 테스트로 고정된다.
- AC-4 (PANNs 꼬리, T4). `panns.py`가 R1대로 들어가고, 마지막 1초 미만 조각이 0으로 채워져 추론됨이 테스트로 고정된다.
- AC-5 (모니터 시작 경합, T5). `routers/monitors.py`가 R1대로 들어가고, 탐색 중 다른 녹화가 생기면 409이고 행이 늘지 않음이 테스트로 고정된다.
- AC-6 (분석 큐, T6). `analysis_queue.py`·`routers/jobs.py`·`resume.py`가 R1대로, `monitor.py`가 R2대로 들어가고, R3·`enqueue`·422 `audio_unavailable`·응답 전 `db.close()`·복구의 풀 경유·mkdir 실패가 테스트로 고정된다.
- AC-7 (프런트 다시보기 연결, T7). 두 파일이 R1대로 들어가고 프런트 게이트(커버리지 100%·build·Playwright)가 통과한다.
- AC-8 (검증). spec-verify에서 고정 test-pipeline 전체 통과, contract 4절 17개 대조 일치, 통합 스모크(contract 6절) 통과, `rg "orchestrator.as_completed" tests` 0건, `monitor.py` 충돌 표식 0개.

## 결정 기록 (설계 소유자 Claude, 2026-12-24)

- **D1 단독 가져오기 커밋 없음.** 보고서 2절 1·2단계(가져오기 브랜치 + 병합 커밋)를 쓰지 않는다. 대신 의존이 닫힌 묶음을 테스트와 함께 한 커밋씩 넣는다(T1~T7). 근거: 가져오기 커밋은 게이트를 깨므로 "커버리지 100% 유지한 채로만 커밋"과 충돌하고, bisect 가능한 이력을 깬다. 출처 추적은 커밋 트레일러 `Dev-Source: e7ef372`와 contract 4절 해시로 한다.
- **D2 바이트 판정은 blob.** `git show HEAD:<경로> | sha256sum`이 `dev-source.sha256`의 값과 같아야 한다(= contract 4절 blob id). 작업 사본의 CRLF는 판정 대상이 아니다. 복사는 바이트 복사(`cp`/`Copy-Item`)로 하고 편집기로 다시 저장하지 않는다.
- **D3 monitor 병합본 고정.** 보고서 해소안을 따르되, 한 줄짜리 `timer=timer` 호출은 110자를 넘어 `ruff format`이 펼치므로 펼친 형태를 계약으로 고정한다(contract 3절, LF blob `08ef429c…`). `ruff format`·`ruff check` 통과를 설계 중 확인했다.
- **D4 Dev 파일은 고치지 않는다.** Dev 파일이 린트·타입·도달 불가 분기로 게이트를 못 넘으면 테스트로 우회하지 말고 멈추고 보고한다(설계 중 `ruff check`·`ruff format --check`는 15개 `.py` 모두 통과, mypy는 미실행 — 위험 1).
- **D5 격리는 `tests/conftest.py` autouse.** 요청 카운터는 `monkeypatch.setattr`로 `_counts`를 새 dict, `_window`를 -1로 바꾸고, `SETLISTER_YOUTUBE_API_KEY`는 `delenv`한다(기존 `tracking_disabled`와 같은 모양). 제품 코드에 테스트용 초기화 함수를 넣지 않는다(R7).
- **D6 116 T3 먼저.** 118 구현은 116 T3이 이 브랜치에 병합된 뒤 시작한다. T3이 바꾼 `live_tracking_fixtures.py`·`test_analysis_hooks_isolation.py`의 `as_completed` 패치도 T3(118) 목록에 포함된다. T3 병합 뒤 `rg -n "orchestrator.as_completed" tests` 결과가 contract 5.3의 7곳과 다르면 시작 전에 이 문서를 고친다.
- **D7 프런트 Dev 테스트도 바이트 그대로.** 커버리지가 모자라면 Dev 테스트 파일을 고치지 않고 새 파일 `frontend/src/components/submit-panel.playback.test.tsx`에 보탠다(설계 분석상 기존 테스트 + Dev `it.each` 3건으로 분기가 덮일 것으로 본다 — 위험 3).
- **D8 Dev 런처는 118 밖.** `uvicorn` root path·프록시 헤더·액세스 로그를 맞춘 Dev 전용 런처는 118 뒤 별도 스펙이다. 118은 `scripts/`를 건드리지 않는다.
- **D9 공유 문서 정리는 118 태스크 밖.** 116 spec 관찰 1의 `as_completed` 격리 목록, `specs/README.md` 현황 행·"다음 차례", `docs/contracts`의 REST 오류(429·422 객체 detail), PRD의 인증 제한·다시보기 연결 기록은 118 구현 뒤 총괄의 문서 커밋(1169256 같은 reconcile)으로 맞춘다. 그때까지 이 스펙 contract 2절이 받아들인 동작의 기준이다.

## 위험·미결

1. **mypy 미확인.** 설계 중 Dev 파일에 mypy를 돌리지 않았다(테스트·게이트 실행 금지). `analysis_queue.enqueue`의 PEP 695 `[**P]`·`monitors.py`의 `insert(...).returning(SourceRecord)` 타입이 후보의 mypy 설정에서 실패하면 D4대로 멈추고 보고한다.
2. **전역 풀.** `analyses`는 모듈 전역 2-워커 풀이다. 테스트는 이 실제 풀을 쓴다(교체하면 R3 검증이 약해짐). 메모리 SQLite는 `StaticPool`·`check_same_thread=False`라 스레드를 건너도 된다(`db/database.py:25`).
3. **프런트 커버리지 추정.** 422 응답 목에 `json`이 없어 `catch` 분기가 기존 테스트로 덮이고, `submittedUrl` 기본값은 파일 제출로 덮인다고 봤다. 게이트가 빈 분기를 보이면 D7.
4. **PANNs 수치.** 마지막 조각에 프레임이 생기므로 D(분할 평가) Dev 대조 수치가 달라질 수 있다(보고서 3절). 비교할 때 기록만 한다 — 118 범위 밖.

## 검증 기록 — 미완료 (2026-12-24, Claude spec-verify, 후보 HEAD `e8c8c59`)

**판정: 미완료(Done 아님).** 프런트 3단계 `pnpm test`가 부하 속 시간 초과로 통과하지 못해 build·Playwright E2E를 실행하지 않았다. 단언·5초 제한·커버리지 설정은 바꾸지 않았다.
커밋 범위 `58bd1e6..e8c8c59`(116 T3 병합 뒤 118 T1~T7). 환경 `CI=1 UV_OFFLINE=1 UV_NO_SYNC=1 COREPACK_ENABLE_NETWORK=0 PYTHONUTF8=1`, `.venv/Scripts` PATH 앞, Node 22.24.0·corepack pnpm 10.30.1, `SETLISTER_*`·`MLFLOW_*` 제거. 원문 로그 `.agent-reports/118-verify/`(git 밖).

### 백엔드 test-pipeline (7단계 모두 통과)

| 단계 | 결과 |
| --- | --- |
| 1 `ruff check .` | All checks passed |
| 2 `ruff format --check .` | 900 files already formatted |
| 3 `mypy` | no issues found in 122 source files |
| 4 `pytest -m unit --no-cov -v` | 1978 passed, 854 deselected |
| 5 `pytest -m integration --no-cov -v` | 846 passed, 2 skipped(기존 Windows 건너뜀), 1984 deselected |
| 6 `pytest -q` | 2817 passed, 2 skipped, 13 deselected — TOTAL 8531문·0 miss·1906분기·0 부분, 100% |
| 7 `pytest -m e2e --no-cov -v -rs` | 12 passed, 1 skipped(`test_e2e_panns` — checkpoint 없음, 내려받지 않음). 격리 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`·`SETLISTER_DATA_ROOT=data/e2e-sources`·임시 JWT 비밀값, 실행 뒤 `data/e2e.db` 삭제 |

17개 파일 커버리지(6단계, 문·miss·분기·부분): auth 67·0·12·0, auth_limits 21·0·4·0, mailer 35·0·8·0, routers/email_auth 88·0·18·0, routers/jobs 130·0·20·0, routers/monitors 58·0·12·0, analysis_queue 6·0·0·0, live 55·0·14·0, monitor 138·0·28·0, orchestrator 32·0·6·0, resume 54·0·14·0, size_check 47·0·10·0, youtube 34·0·10·0, youtube_metadata 22·0·2·0, panns 62·0·10·0 — 모두 100%.

### 프런트 test-pipeline (미완료)

| 단계 | 결과 |
| --- | --- |
| 1 `pnpm lint` | 통과 |
| 2 `pnpm typecheck` | 통과 |
| 3 `pnpm test` 1회 | 3 failed·483 passed(486) — `segment-timeline` "assembles overview and detail waveforms…" 6719ms, `waveform-detail` "keeps a touch long press from seeking" 5047ms(둘 다 5초 시간 초과), `notification-bell` "shows unread notices…" 역할 찾기 실패 |
| 3 재실행 | 4 failed·482 passed — `job-list` 5215ms, `segment-timeline` 8088ms, `email-signup-form` 5075ms, `pricing-faq` 5727ms(모두 시간 초과) |
| 3 `--maxWorkers=2`(총괄 지시, 한 번) | 1 failed·485 passed — `segment-timeline` 같은 테스트 6537ms 시간 초과. Duration 658.85s(T7 성공 192.25s) |
| 4 `pnpm build`·5 `pnpm test:e2e` | **실행 안 함**(3단계 미통과, 총괄 중지 지시) |

- 실패 테스트는 실행마다 다르고 모두 118이 건드리지 않은 파일이다. `frontend/`는 T7 커밋 `e80d69b` 이후 변경 0(`git diff c50756f..HEAD -- frontend`는 T7 두 파일뿐). 측정 시 CPU 사용률 90%(다른 사용자 프로세스 실행 중, 종료하지 않음).
- 같은 소스의 T7 성공 증거(이 검증의 실행 아님): `.agent-reports/118-T7/` — `pnpm test` 88 files·486 passed·구문 1679·분기 1494·함수 472·라인 1456 모두 100%, build 통과, 격리 Playwright Chromium 50 passed.
- 이번 실행에서 프런트 커버리지 수치는 실패로 출력되지 않아 기록하지 못했다.

### AC 대조

| AC | 근거 | 결과 |
| --- | --- | --- |
| AC-1~6 | tasks.md T1~T6 테스트 줄이 4·5·6단계 실행 목록에 포함, 전부 통과 | 통과 |
| AC-7 | 프런트 게이트(커버리지·build·Playwright) | **이번 검증에서 미확인** — T7 로그만 있음 |
| AC-8 | 백엔드 파이프라인 통과·17행 대조·스모크·`as_completed` 0·충돌 표식 0 | 프런트 파이프라인 미완료라 **미충족** |

- 통합 스모크(contract 6절) `tests/test_dev_release_smoke.py` 3건은 5·6단계에서 통과.
- contract 4절 17행: `git ls-tree`·`git show HEAD:<경로> | sha256sum`이 표와 모두 같다. 16개는 `dev-source.sha256`과 같고 `dev-release-source` 원본과 `cmp` 일치, `monitor.py`는 병합본 blob `08ef429c…`·sha256 `c1f3a1a0…`(Dev 원본 `76fe885d…`와 계약 3절 차이만).
- `rg -n "orchestrator.as_completed" tests` 0건, `monitor.py` 충돌 표식 0개. `git diff --stat 58bd1e6..HEAD -- deploy scripts pyproject.toml uv.lock frontend/package.json frontend/pnpm-lock.yaml` 비어 있음(`c50756f..HEAD`의 `scripts/live_tracking.py`는 116 T3 `9cfd71b`).
- 화면 확인: 실행하지 않음(프런트 게이트 미완료). T7 관찰 5(탭 전환 시 연결 해제)도 브라우저로 확인하지 못했다.

**남은 일**: 부하가 낮은 환경에서 프런트 3단계부터(`pnpm test` → build → 격리 E2E) 다시 실행하고 화면을 확인한 뒤 Done 처리.

## Dev 배포 기록 — 예외 배포 (2026-12-24, 총괄)

**판정은 위 검증 기록 그대로 미완료다.** 사용자가 배포 재개를 지시해, 프런트 `pnpm test` 485/486(파형 테스트 1건 5초 시간 초과) 상태를 **Dev 서버에 한한 예외**로 두고 배포했다. 시연·운영 배포와 `develop` 병합의 근거로 쓰지 않는다.
출처: 총괄 Dev 배포 기록(`../qa/.agent-reports/orca-handoff/dev-deployment.md`, git 밖). 운영 서버 변경·새 VM·push 없음.

- 후보: 로컬 통합 브랜치 `integration/dev-tracksync`의 `6bc4da9`(전체 40자 SHA를 이미지 태그로 사용). 이 브랜치의 `e9213e9`와 파일 트리가 같다. 118의 17개 파일 변경이 들어 있다.
- 릴리스 일치(120 계약 5절 G1 대체 절차): 서버 아카이브 359개 파일 해시가 후보와 일치, 앱 이미지 두 개의 이미지 ID와 실행 태그 대조 완료.
- 보존: 이전 릴리스 `e7ef372` 디렉터리와 이전 이미지, proxy, 서버 전용 gcp·SMTP 설정(차이 0)을 그대로 두었다.
- 배포 전: 배포 잠금과 활성 분석 0건 확인, 앱 DB 사본 0600·`quick_check` ok.
- 배포 뒤: 로그인 페이지와 `/api/health` HTTP 200. 실제 계정 로그인·실제 사용자 신규 업로드는 **미검증**이다. 그래서 contract 2절의 인증 제한·다시보기 연결 동작은 Dev에서 직접 확인되지 않았다.
- 복구: 활성 분석이 없을 때 이전 릴리스 경로·이전 SHA로 backend·frontend만 다시 만든다. DB 자동 복원 없음. 별도 임시 DB에서만 확인했고 실서비스 전체 복구는 실행하지 않았다([deploy/README.md](../../deploy/README.md#백업과-복구)).

**Done 조건(그대로)**: 부하가 낮은 환경에서 프런트 3단계부터(`pnpm test` → build → 격리 E2E) 통과와 화면 확인. 시간 초과 테스트의 지연 원인은 후속 과제(파형 검사 지연)다.

## 검증 기록 (2027-01-01, 마무리)

- 2026-12-24 검증에서 못 맞춘 것은 프런트 게이트(AC-7)와 그에 묶인 AC-8뿐이었다(전체 실행 부하로 `pnpm test` 시간 초과).
- 이후 118 코드는 develop에 들어갔고, 프런트 게이트 전체(커버리지 100%·build·Playwright)가 CI에서 계속 통과한다: develop `abeedcb`이 들어간 PR #20 CI 실행 52996547050(커밋 `13e4e83`): 백엔드 단위·통합·e2e 통과, `Required test coverage of 100% reached. Total coverage: 100.00%`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, build, Playwright `56 passed`.
- AC-8의 나머지(백엔드 파이프라인·17행 대조·스모크·`as_completed` 0·충돌 표식 0)는 2026-12-24 기록대로 통과.
- Dev는 이후 정식 릴리스(`05bdb86`~`67fc329`)로 예외 배포 상태를 벗어났다.

| AC | 결과 |
|---|---|
| AC-1~AC-6 | 2026-12-24 기록대로 통과 |
| AC-7 | CI 프런트 게이트 통과 |
| AC-8 | 통과(위) |
