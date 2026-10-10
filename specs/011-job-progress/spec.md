---
id: "011"
title: 결과 화면 — 진행 상태와 헤더
status: Done
milestone: M2
domains: [ING, UI]
prd: [FR-06, FR-09]
depends_on: ["002", "005", "009"]
---

# 011 결과 화면 — 진행 상태와 헤더

## 배경
제출 후 이동하는 `/jobs/{jobId}` 화면이 없다. 처리 중이면 진행 상황을, 끝나면 결과 영역을 보여줘야 한다.
트랙 목록(013)과 내보내기(014)는 이 화면의 결과 영역에 붙는다.

이 화면을 만들면서 두 가지 불일치를 함께 바로잡는다 (사용자 요청).
- **상태 문구가 곳곳에서 다르다.** 홈 목록(`frontend/src/components/job-list.tsx`의 `StatusCell`)은 청크가 없는 진행 중 작업을 전부 "대기 중"으로
  보여서, 다운로드·오디오 추출 중인 작업이 멈춘 것처럼 보인다. 백엔드 `progressText`(`api/routers/jobs.py`의 `_STATUS_TEXT`)와
  `docs/contracts/domains/ingestion.md`는 `segmenting`을 "처리 중"이라고 부르고 목록은 "분석 중"이라고 부른다. 결과 화면까지 세 번째 어휘를 만들지 않도록 한 벌로 통일한다.
- **날짜시간 표기가 섞여 있다.** 010에서 새로 만든 응답 스키마는 `UtcDateTime`(`api/schemas.py`)으로 `Z`가 붙지만,
  `GET /jobs/{id}`의 `JobStatusOut.updatedAt`은 여전히 시간대 없이 나가서 브라우저가 로컬 시각으로 읽는다. 결과 화면의 "분석 완료" 시각이 이 값을 쓴다.

## 사용자 스토리
- 영상을 제출한 사용자로서 처리가 어디까지 왔는지 보고, 끝나면 바로 결과를 보고 싶다.

## 요구사항
- R1. 라우트 `/jobs/[jobId]`. 숫자가 아닌 id는 Next.js not found.
- R2. 헤더: 제목(없으면 "제목 없음"), 플랫폼 배지, 길이, 상태 문구, 분석이 끝났으면(`done`·`partial`) "분석 완료 YYYY.MM.DD HH:mm". `failed`는 완료 시각을 보이지 않는다.
- R3. 끝나지 않았으면 `progressText`, 단계 체크리스트, 진행 바를 보여주고 4초마다 상태를 다시 부른다.
- R4. `done`·`partial`이 되면 폴링을 멈추고 타임라인을 다시 불러 결과 영역을 보여준다. `partial`이면 안내를 덧붙인다.
- R5. `failed`면 폴링을 멈추고 실패 안내와 홈 링크를 보여준다.
- R6. 404면 "작업을 찾을 수 없어요" + 홈 링크, 401이면 로그인 안내, 그 밖의 실패(5xx·네트워크·형식 오류)면 "작업 상태를 불러오지 못했어요"를 보여주고 폴링을 멈춘다.
- R7. **상태 문구는 한 벌이다.** 백엔드 `progressText`, 홈 목록, 결과 화면이 같은 단어를 쓴다: `queued` 대기 중, `downloading` 다운로드 중,
  `extracting_audio` 오디오 추출 중, `segmenting` 분석 중, `done` 완료, `partial` 부분 완료, `failed` 실패. 백엔드는 청크가 있으면 ` (완료/전체)`를 붙인다.
- R8. API가 돌려주는 모든 날짜시간 필드는 UTC 표기(`Z` 또는 `+00:00`)를 가진다.
- R9. 프론트엔드는 상태 → 문구·색 매핑을 `lib/job-status.ts` 한 곳에 정의하고, 홈 목록과 결과 헤더가 그것을 쓴다. 목록은 상태 문구를 보여주고,
  `segmenting`이면서 진행값이 있을 때만 "2/5"와 진행 바를 덧붙인다.
- R10. 프론트엔드는 응답의 UTC 시각을 뷰어의 로컬 시각 `YYYY.MM.DD HH:mm`으로 보여주고, 포매터는 `lib/format.ts` 하나를 목록과 헤더가 함께 쓴다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `segmenting` 응답, Then `progressText`·단계 4개(완료 표시 포함)·진행 바가 보인다 | R3 | unit |
| AC-2 | Given 진행 중, When 4초 지나면, Then `GET /jobs/{id}`를 다시 부른다 | R3 | unit |
| AC-3 | Given 다음 응답이 `done`, Then 폴링이 멈추고 타임라인을 다시 부르며 결과 영역("처리가 끝났어요")이 보인다 | R4 | unit |
| AC-4 | Given `partial`, Then 결과 영역과 "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요"가 보인다 | R4 | unit |
| AC-5 | Given `failed`, Then 폴링이 멈추고 "분석에 실패했어요"와 홈 링크가 보인다 | R5 | unit |
| AC-6 | Given 404 / 401, Then "작업을 찾을 수 없어요" / "로그인이 필요해요"가 보인다 | R6 | unit |
| AC-7 | Given 타임라인 `sourceTitle`·`platform`·`durationSeconds`, Then 헤더에 제목·배지·길이가 보이고, 제목이 null이면 "제목 없음"이다 | R2 | unit |
| AC-8 | Given `done`·`partial`과 `updatedAt`, Then 헤더에 "분석 완료" 시각이 보이고, `failed`·진행 중이면 보이지 않는다 | R2 | unit |
| AC-9 | Given 로그인 상태에서 짧은 wav를 제출, When 결과 화면에서 기다리면, Then "처리가 끝났어요"가 보인다 | R3, R4 | e2e |
| AC-10 | Given 상태 7가지(`queued`…`failed`)의 작업, When `GET /jobs/{id}`, Then `progressText`는 R7의 단어이고 청크가 있으면 ` (완료/전체)`가 붙는다 (`segmenting`은 "분석 중") | R7 | integration |
| AC-11 | Given 작업, When `GET /jobs/{id}`·`GET /jobs`, Then 응답의 모든 날짜시간 필드(`updatedAt`, `createdAt`)가 `Z` 또는 `+00:00`으로 끝나고, 응답 스키마의 모든 datetime 필드가 UTC 표기 타입이다 (타임라인 응답에는 날짜시간 필드가 없다) | R8 | integration |
| AC-12 | Given `queued`·`downloading`·`extracting_audio`·`segmenting`(진행 2/5)·`segmenting`(진행 null) 작업, When 목록 렌더, Then 각각 "대기 중"·"다운로드 중"·"오디오 추출 중"·"분석 중 2/5"+진행 바·"분석 중"(바 없음)이다 | R7, R9 | unit |
| AC-13 | Given UTC(`Z`) ISO 문자열, When 포매터, Then 뷰어의 시간대로 바꾼 `YYYY.MM.DD HH:mm`을 돌려준다 (서울 `…T03:05:00Z` → `12:05`, 로스앤젤레스 → `20:05`) | R10 | unit |
| AC-14 | Given 각 상태의 작업, Then 결과 헤더에 R7의 상태 문구가 목록과 같은 매핑으로 보인다 | R7, R9 | unit |
| AC-15 | Given `GET /jobs/{id}`가 500 / 네트워크 오류 / 형식이 틀린 본문, Then "작업 상태를 불러오지 못했어요"가 보이고 더 부르지 않는다 | R6 | unit |
| AC-16 | Given `/jobs/abc`, When 열면, Then Next.js 404 응답이다 | R1 | e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 트랙 목록·편집(013), 내보내기(014), 썸네일·채널명·플레이어·파형 (Post-MVP)

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-10. 커밋 범위 `3244395..HEAD` (스펙·태스크·계약 문서 갱신 7개 + 구현 T1~T18 18개 — T7 배지 리팩터링과 T18 e2e 직렬화는 구현 중 추가). 시작 커밋 `3244395`.
- 백엔드: `ruff check`·`ruff format --check`·`mypy` 통과, unit `140 passed`, integration `56 passed`, 전체 게이트 `196 passed`
  (라인·브랜치 TOTAL 875 stmts / 124 branches, Miss 0, 파일 전부 100% — `api/routers/jobs.py` 89/0/16/0, `api/schemas.py` 63/0/0/0), e2e(`pytest -m e2e`) `3 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `17 files, 85 passed`, 라인·브랜치·함수·구문 100%
  (Statements 211/211, Branches 222/222, Functions 60/60, Lines 189/189; `job-view.tsx` 52/52·69/69·11/11·47/47, `job-list.tsx` 35/35·52/52·12/12·30/30,
  `result-header.tsx` 1/1·8/8·1/1·1/1, `job-progress.tsx` 4/4·8/8·3/3·3/3, `lib/format.ts` 8/8·4/4·3/3·6/6, `lib/job-status.ts` 5/5·3/3·3/3·4/4),
  `pnpm build` 통과 (`/jobs/[jobId]` 동적 라우트), Playwright `12 passed` (연속 3회 모두 통과, 11.8~12.0초; 새 스펙의 업로드→완료 e2e는 약 4.8초).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | job-view.test.tsx › shows progress while the job runs | PASSED |
| AC-2 | job-view.test.tsx › polls every four seconds until the job finishes, …stops polling and ignores a late answer after unmounting | PASSED |
| AC-3 | job-view.test.tsx › stops polling and shows results when done, …does not reload the timeline for a job that was already finished | PASSED |
| AC-4 | job-view.test.tsx › notes partial results | PASSED |
| AC-5 | job-view.test.tsx › shows failed jobs | PASSED |
| AC-6 | job-view.test.tsx › handles missing jobs and signed-out users, …stops polling when a refresh says the job is gone | PASSED |
| AC-7 | result-header.test.tsx › shows title, platform, and length / job-view.test.tsx › loads the timeline for the header | PASSED |
| AC-8 | result-header.test.tsx › shows when analysis finished / job-view.test.tsx › shows the finish time for done and partial jobs only | PASSED |
| AC-9 | e2e/job-progress.spec.ts › follows a submitted job until it finishes | PASSED |
| AC-10 | test_job_status.py::test_get_job_status_uses_the_shared_status_words[7개 상태], ::test_get_job_status_reports_progress_from_completed_chunk_count | PASSED |
| AC-11 | test_utc_datetimes.py::test_job_status_and_job_list_timestamps_end_with_a_utc_marker, test_schema_datetimes.py::test_every_datetime_field_in_response_schemas_uses_utc_datetime | PASSED |
| AC-12 | job-list.test.tsx › labels every in-progress stage with its own word | PASSED |
| AC-13 | lib/format.test.ts › formats a UTC timestamp in the viewer's local time, …formats durations | PASSED |
| AC-14 | result-header.test.tsx › shows the shared status word for every status / job-view.test.tsx › shows the stage word in the header while the job runs | PASSED |
| AC-15 | job-view.test.tsx › shows a load failure when the response is unusable, …stops polling when a refresh fails | PASSED |
| AC-16 | e2e/job-progress.spec.ts › shows not found for a non-numeric job id | PASSED |

- 계약 대조: 상태 문구 한 벌(백엔드 `_STATUS_TEXT` ↔ 프론트 `JOB_STATUS` ↔ ingestion.md 7개 단어 일치, "처리 중" 제거), `UtcDateTime`(`JobStatusOut.updatedAt`, `JobSummaryOut.createdAt/updatedAt`,
  타임라인엔 날짜시간 필드 없음), `lib/format.ts`(`formatDateTime`·`formatDuration`), `lib/guards.ts`, `lib/job-status.ts`, `platform-badge.tsx`, 라우트(`/^[1-9]\d*$/` + 안전한 정수, `notFound()`),
  `JobView`의 상태 8가지(로딩·401·404·실패·진행 중·`done`·`partial`·`failed`)와 문구, 폴링 4초·정지·언마운트 정리, 타임라인 마운트 1회 + 진행 중이던 작업이 `done`·`partial`이 될 때 1회,
  `ResultHeader`·`JobProgress`·`ResultArea` props — 코드와 일치. 도메인 계약(ingestion.md)·ERD: 데이터 변경 없음. CONTRIBUTING.md 3.1: diff에 `Any`·`any`·`@ts-ignore`·`type: ignore`·단언(`as const` 제외)·hex 색 없음,
  백엔드는 enum(`SourceStatus`)만 사용, API 본문은 `isJobStatusBody`·`isTimeline` 가드로 좁힘, 새 추상화 없음(공유 모듈 3개는 둘 이상이 쓴다). `api/auth.py`·`api/main.py`·`tests/conftest.py`·README는 건드리지 않았다.
- 구현 중 보정: (1) `ResultArea`의 `jobId`·`timeline` props는 011에서 쓰이지 않아 계약에서 뺐다(013이 추가). (2) T15(불러오기 실패)와 T16(404·401)의 순서를 바꿨다 — 분기를 테스트 없이 커밋하지 않으려고. (3) 헤더의 완료 시각은 `done`·`partial`만
  (계약 갱신). (4) 전체 Playwright 실행에서 `job-list.spec.ts`가 실패했다 — 병렬 워커의 `job-progress.spec.ts`가 같은 순간 올린 파일이 맨 위로 올라와서(010의 "알려진 잔여"가 현실화). T18에서 `workers: 1`로 직렬화, 이후 3회 연속 통과.
- 데이터 격리: e2e·백엔드 e2e 전체 실행 전후 `data/sources` 수정 시각이 그대로다 (Sep 7 14:18). 실행 전후 `data/setlister.db`에 작업 행 없음 (e2e는 `data/e2e.db`·`data/e2e-sources`).
- 화면 확인 (Playwright Chromium 스크립트, 쿠키는 e2e CLI 토큰, 백엔드는 임시 DB(`…/scratchpad/011/verify.db`)를 띄운 뒤 작업 7개를 직접 넣음 — 대기 중·다운로드 중·오디오 추출 중·분석 중 2/5·완료·부분 완료·실패,
  `pnpm build && pnpm start`, 브라우저 시간대 Asia/Seoul): `result-progress-light.png`(라이트 1280px, 분석 중 — 헤더·`분석 중 (2/5)`·단계 4개·진행 바), `result-done-dark.png`(다크, 헤더 + "분석 완료 2026.10.10 12:42" — DB의 `03:42Z`가 로컬로 바뀐 값),
  `result-partial.png`(안내 + "처리가 끝났어요"), `result-failed.png`(실패 안내 + "홈으로"), `result-375.png`(375px, 가로 스크롤 0), `home-list-statuses.png`(홈 목록: "다운로드 중"·"오디오 추출 중"·"분석 중 2/5"+바·"대기 중"은 `queued`만),
  `result-downloading.png`, `result-404.png`, `result-401.png`(비로그인), `result-abc.png`(Next 404). 실시간 폴링: 페이지를 연 채 DB 상태를 바꾸면 새로고침 없이 4초 안에 헤더가 "다운로드 중 → 오디오 추출 중 → 완료"로 바뀌고,
  끝 상태가 된 뒤 9초 동안 추가 요청 0개, 타임라인은 마운트 1회 + 끝날 때 1회(총 2회). 콘솔: 로그인 상태의 모든 화면에서 error·warning 없음 (404·401 화면의 "Failed to load resource … 404/401"은 의도한 응답에 대한 브라우저 네트워크 로그).
  스크린샷은 커밋하지 않음(`/private/tmp/…/scratchpad/011/`). 확인 못 함: 실제 YouTube 작업의 단계 변화(e2e는 네트워크를 쓰지 않고 진행 중 상태는 DB에 직접 넣은 값), 실제 처리 중 `segmenting` 청크 진행(스텁 처리기는 순식간에 끝남).
- 알려진 잔여 (결정 필요): `steps`의 의미(ingestion.md "현재 단계까지 `done: true`") 때문에 `segmenting`에서 단계 4개가 모두 ✓이고 진행 바가 100%다 — `분석 중 (2/5)`와 함께 보이면 거의 끝난 것처럼 보인다. 다운로드 중에도 "다운로드"에 ✓.
  계약("완료 단계 수 / 4")대로 구현했으므로 이 스펙의 AC는 통과한다. 권장: `GET /jobs/{id}`의 `steps`에서 현재 진행 중인 단계를 `done: false`로 바꾸고(001·ingestion.md 갱신) 단계 선택이 끝난 `done`·`partial`만 전부 true로 — UI 변경 없이 바와 체크가 맞아진다. → 024에서 해소 (바는 `segmenting`에서 청크 진행으로 바뀌어 UI도 함께 고침).
