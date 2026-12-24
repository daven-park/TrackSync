---
id: "118"
title: Dev 릴리스 e7ef372 호환 반영 (Dev 원본 17개 파일을 후보 브랜치에 넣기 — 16개 바이트 그대로, monitor.py는 큐·측정기 병합)
status: Planned        # 2026-12-24 설계(Claude). 구현 시작 조건: 116 T3이 integration/dev-tracksync에 병합됨(tasks 공통)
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
