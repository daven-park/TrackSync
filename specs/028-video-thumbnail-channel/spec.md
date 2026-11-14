---
id: "028"
title: 썸네일·채널명
status: Done
milestone: Post-MVP
domains: [ING, UI]
prd: [FR-09]
depends_on: ["005", "010", "011"]
---

# 028 썸네일·채널명

## 배경
작업 목록(010)과 결과 화면 헤더(011)엔 지금 제목·플랫폼·길이만 보인다. yt-dlp가 한 번의 `--dump-json` 호출(005의
`probe_youtube`, `ingest/size_check.py`)로 이미 `thumbnail`·`uploader`도 돌려주는데 쓰지 않는다. 005는 이 둘을
명시적으로 범위 밖으로 미뤘다(`thumbnailUrl`은 계속 null — `specs/005-video-metadata/spec.md` 범위 밖). `GET
/timeline/{videoId}`의 `TimelineOut.thumbnail_url`은 이미 필드로 있지만 코드가 채우지 않아 항상 null이다
(`api/schemas.py`, `api/routers/timeline.py`).

와이어프레임 W-33(작업 목록 행의 썸네일), W-51(결과 헤더의 썸네일·채널명)에 해당한다.

## 사용자 스토리
- 사용자로서 작업 목록과 결과 화면에서 영상 썸네일을 보고 어떤 영상인지 더 빠르게 알아보고 싶다.
- 사용자로서 결과 화면에서 어느 채널의 영상인지 보고 싶다.

## 결정 사항 (제품 결정 — 이미 확정, 질문하지 않음)
- **D1. 저장 위치**: 005가 이미 다루는 `sources`에 `thumbnail_url`, `channel_name`(둘 다 nullable) 컬럼을 추가한다.
  새 테이블을 만들지 않는다 — 작업 하나당 값 하나뿐이라 1:1 관계이고, `sources`가 이미 같은 성격의 메타데이터
  (title·platform·source_url·duration_seconds)를 담는다.
- **D2. 값의 원천**: `thumbnail_url` = yt-dlp `thumbnail`. `channel_name` = yt-dlp `uploader`, 없으면 `channel`.
  005와 같은 단일 `probe_youtube` 호출에서 함께 얻는다 — 추가 yt-dlp 호출이나 네트워크 비용이 없다.
- **D3. 범위**: 005 이전 작업과 업로드 작업(`platform == upload`)은 yt-dlp 메타데이터가 없으므로 둘 다 null로
  남는다 — 005가 title/platform/duration에 쓴 것과 같은 규칙.
- **D4. 노출 범위**: `GET /jobs`(010) 각 행에 `thumbnailUrl`을 추가한다(목록 행은 썸네일만 필요, W-33). `GET
  /timeline/{videoId}`(011이 결과 헤더에 쓰는 바로 그 응답)의 기존 `thumbnailUrl` 필드를 채우고 `channelName`을
  추가한다(헤더는 썸네일+채널명, W-51). `GET /jobs/{jobId}`(작업 상태 폴링 응답)는 영상 메타데이터를 담지
  않으므로(011 계약 참고 — 헤더 데이터는 타임라인에서 온다) 건드리지 않는다.
- **D5. 목록 행 UI**: 썸네일은 행 왼쪽, 고정 크기 상자. null이면 깨진 이미지 아이콘 대신 같은 크기의 중립
  placeholder 상자(배경 토큰 색)를 보인다 — 로딩 중처럼 보이지 않게 레이아웃 흔들림 없이.
- **D6. 헤더 UI**: 썸네일과 채널명을 제목 근처에 보인다. 둘 다 null이면 그 요소 자체를 숨긴다(목록과 달리
  헤더엔 placeholder 상자를 두지 않는다 — 헤더는 한 번만 보이는 요약이라 "없음" 상자보다 생략이 자연스럽다).
- **D7. 렌더링 방식**: 순수 `<img>` (`alt`, `loading="lazy"`, 고정 width/height). `next/image`를 쓰지 않는다 —
  외부(YouTube) 도메인마다 `next.config.ts`의 `images.remotePatterns`를 등록해야 하고, 그 설정 유지 비용이
  이 기능의 가치보다 크다. ESLint `@next/next/no-img-element`가 걸리면 그 줄에 이유를 적은
  `eslint-disable-next-line`을 둔다.
- **D8. 신뢰 경계**: `thumbnail_url`은 yt-dlp가 돌려준 값을 그대로 저장한다(서버가 검증·가공하지 않음). 프론트
  엔드는 그 값이 `https://`로 시작할 때만 `<img src>`로 쓰고, 그 밖의 값(`javascript:`, `data:`, 빈 문자열, 상대
  경로 등)은 null과 똑같이 취급한다(placeholder 또는 숨김) — 서버가 돌려준 문자열을 검증 없이 그대로 DOM에
  심지 않는다는 신뢰 경계다.
- **D9. 새 의존성 없음**: 백엔드·프론트엔드 모두 기존 라이브러리로 충분하다(yt-dlp는 이미 쓰고 있고, `<img>`는
  플랫폼 기본 요소다).

## 요구사항
- R1. `sources`에 `thumbnail_url`, `channel_name`(둘 다 nullable)을 둔다.
- R2. YouTube 제출 시 `probe_youtube`가 함께 돌려준 썸네일 URL과 채널명(`uploader`, 없으면 `channel`)을
  저장한다.
- R3. 업로드 제출과 005 이전 작업은 둘 다 null로 남는다.
- R4. `GET /jobs`의 각 행에 `thumbnailUrl`(nullable)을 추가한다.
- R5. `GET /timeline/{videoId}`의 `thumbnailUrl`을 채우고 `channelName`(nullable)을 추가한다.
- R6. 작업 목록 행은 왼쪽에 고정 크기 썸네일을 보이고, 값이 없으면 같은 크기의 중립 placeholder 상자를 보인다.
- R7. 결과 헤더는 썸네일과 채널명을 제목 근처에 보이고, 값이 없으면 그 요소를 보이지 않는다.
- R8. 썸네일은 `<img>`(`alt`, `loading="lazy"`, 고정 width/height)로 그린다.
- R9. 프론트엔드는 `https://`로 시작하지 않는 썸네일 URL을 null처럼 취급한다(렌더링하지 않음).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `thumbnail_url`·`channel_name`을 넣은 Source, When 저장 후 읽으면, Then 값이 보존되고 안 넣으면 둘 다 None이다 | R1 | unit |
| AC-2 | Given yt-dlp `--dump-json`이 `thumbnail`·`uploader`를 줌, When `probe_youtube`, Then 그 값들을 돌려준다 | R2 | unit |
| AC-3 | Given yt-dlp가 `uploader` 없이 `channel`만 줌, When `probe_youtube`, Then `channel_name`은 `channel` 값이다 | R2 | unit |
| AC-4 | Given yt-dlp가 둘 다 안 줌, When `probe_youtube`, Then `thumbnail_url`·`channel_name` 둘 다 None이다 | R2 | unit |
| AC-5 | Given 정상 YouTube 링크, When `POST /jobs/youtube`, Then Source에 썸네일 URL과 채널명이 저장된다 | R2 | integration |
| AC-6 | Given `clip.wav` 업로드, When `POST /jobs/video`, Then Source의 `thumbnail_url`·`channel_name`이 둘 다 null이다 | R3 | integration |
| AC-7 | Given 썸네일이 있는 작업과 없는 작업, When `GET /jobs`, Then 각 행의 `thumbnailUrl`이 그 값 또는 null이다 | R4 | integration |
| AC-8 | Given 썸네일·채널명이 있는 Source, When `GET /timeline/{id}`, Then `thumbnailUrl`·`channelName`이 채워진다 | R5 | integration |
| AC-9 | Given 005 이전 작업(platform null), When `GET /timeline/{id}`, Then `thumbnailUrl`·`channelName` 둘 다 null이다 | R5 | integration |
| AC-10 | Given 목록 행 중 썸네일이 있는 것과 없는 것, When 렌더, Then 있는 행은 이미지, 없는 행은 같은 크기의 placeholder 상자가 보인다 | R6 | unit |
| AC-11 | Given `thumbnailUrl`이 `https://`가 아닌 값(`http://`, `javascript:`, 빈 문자열), When 목록 행 렌더, Then placeholder 상자가 보인다(이미지로 그리지 않는다) | R9 | unit |
| AC-12 | Given 결과 헤더에 썸네일·채널명이 있음, When 렌더, Then 이미지와 채널명이 제목 근처에 보인다 | R7 | unit |
| AC-13 | Given 결과 헤더에 썸네일·채널명이 없음(null), When 렌더, Then 그 요소들이 보이지 않는다(placeholder 없음) | R7 | unit |
| AC-14 | Given 결과 헤더의 `thumbnailUrl`이 `https://`가 아님, When 렌더, Then 썸네일 요소가 보이지 않는다 | R9 | unit |
| AC-15 | Given 로그인 상태에서 YouTube 또는 wav를 제출해 작업을 끝까지 돌림, When 결과 화면을 열면, Then 콘솔 에러 없이 화면이 보인다(썸네일이 없는 e2e 픽스처라 placeholder/숨김 경로) | R6, R7 | e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
[erd.md](../../docs/erd.md#sources--구현됨-005-028) `sources`에 `thumbnail_url`, `channel_name` 컬럼 추가. 마이그레이션
도구가 없으므로(005와 같은 상황) 기존 로컬 `data/setlister.db`는 지우고 다시 시드하거나 `ALTER TABLE sources ADD
COLUMN`으로 두 컬럼을 추가해야 한다 — 검증 기록에 안내를 남긴다.

## 범위 밖
- 채널 아바타·채널 링크·채널 구독자 수 — yt-dlp가 더 주는 값이지만 와이어프레임에 없다.
- 목록 행에 채널명 표시 — W-33은 썸네일만 명시한다. 필요해지면 새 스펙.
- 썸네일 화질 선택(yt-dlp가 주는 `thumbnail`은 이미 "가장 좋은 하나"를 고른 단일 URL) — 여러 해상도 중 고르는 기능은 안 한다.

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-11-14 (KST), 검증 범위: `9a67127..cd5cc48` (첫 구현 커밋 `107e2f5`의 부모부터).
- define 확인 모드: FR-09·R·AC 연결, AC 15개의 티어, 미결 사항 없음, 계약 존재, 의존 005·010·011 Done 확인.
- 2→3 게이트: AC-1~15가 모두 태스크에 연결되고 테스트·수정 파일·커밋 줄이 있다.
- 3→4 게이트: T1~T12의 RED/GREEN/VERIFY/COMMIT 체크 완료(확인 테스트 T4·T10·T11은 RED N/A),
  검증 진입 시 관련 미커밋 변경 없음.
- T11 추가: T6의 기존 null fixture는 `platform="youtube"`라 AC-9의 005 이전 작업을 직접 검사하지 않았다.
  `platform=null`의 이전 작업 확인 테스트를 추가했고 처음부터 GREEN임을 확인했다(프로덕션 변경 없음).

- T12 추가: UI 스크린샷에서 결과 헤더 썸네일이 flex 교차축으로 늘어나는 것을 발견했다. 회귀 e2e는
  수정 전 1280px에서 높이 72px, 375px에서 196px로 실패했다(기대 68px, `2 failed`). CSS width/height를
  고정하고 모바일 헤더를 세로로 배치한 뒤 같은 테스트가 `2 passed`했다(`cd5cc48`).

### 고정 파이프라인 결과

백엔드: ruff check → format check(184 files) → mypy(45 source files) → unit → integration →
전체 커버리지 → e2e 순서. unit `191 passed`, integration `138 passed`, 전체 `329 passed`, e2e `4 passed`.
백엔드 e2e 직전 개발 DB의 `sources`는 0행이었다(미완료 행 없음).
최종 e2e는 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`로 격리했다.
e2e와 UI Playwright는 `/tmp/setlister-e2e.lock` 래퍼로 직렬화했다.

```text
Name                                           Stmts   Miss Branch BrPart  Cover   Missing
------------------------------------------------------------------------------------------
src/setlister/__init__.py                          0      0      0      0   100%
src/setlister/api/__init__.py                      0      0      0      0   100%
src/setlister/api/auth.py                         50      0      8      0   100%
src/setlister/api/e2e_session.py                  32      0      6      0   100%
src/setlister/api/main.py                         29      0      0      0   100%
src/setlister/api/ownership.py                    16      0      2      0   100%
src/setlister/api/routers/__init__.py              0      0      0      0   100%
src/setlister/api/routers/auth.py                 38      0      2      0   100%
src/setlister/api/routers/jobs.py                 92      0     16      0   100%
src/setlister/api/routers/songs.py                17      0      2      0   100%
src/setlister/api/routers/timeline.py             13      0      0      0   100%
src/setlister/api/routers/tracks.py               34      0      2      0   100%
src/setlister/api/schemas.py                      78      0      0      0   100%
src/setlister/api/seed.py                         17      0      2      0   100%
src/setlister/catalog/__init__.py                  0      0      0      0   100%
src/setlister/catalog/models.py                   13      0      0      0   100%
src/setlister/catalog/seed_catalog.py              9      0      0      0   100%
src/setlister/db/__init__.py                       0      0      0      0   100%
src/setlister/db/database.py                      22      0      4      0   100%
src/setlister/db/models.py                       104      0      0      0   100%
src/setlister/features/__init__.py                 0      0      0      0   100%
src/setlister/features/base.py                     6      0      0      0   100%
src/setlister/features/chroma.py                  17      0      2      0   100%
src/setlister/features/datacos_loader.py          16      0      6      0   100%
src/setlister/features/synthetic.py               25      0      2      0   100%
src/setlister/index/__init__.py                    0      0      0      0   100%
src/setlister/index/vector_store.py               56      0     18      0   100%
src/setlister/ingest/__init__.py                   0      0      0      0   100%
src/setlister/ingest/ffmpeg.py                    31      0      6      0   100%
src/setlister/ingest/orchestrator.py              23      0      2      0   100%
src/setlister/ingest/pipeline.py                  82      0      8      0   100%
src/setlister/ingest/resume.py                    40      0     10      0   100%
src/setlister/ingest/retry.py                     13      0      4      0   100%
src/setlister/ingest/size_check.py                31      0      8      0   100%
src/setlister/ingest/youtube.py                   19      0      6      0   100%
src/setlister/pipeline/__init__.py                 0      0      0      0   100%
src/setlister/pipeline/build_reference_db.py      28      0      2      0   100%
src/setlister/pipeline/compare_audio.py           18      0      0      0   100%
src/setlister/pipeline/evaluate.py                42      0     12      0   100%
src/setlister/segmentation/__init__.py             0      0      0      0   100%
src/setlister/segmentation/spans.py               40      0      8      0   100%
src/setlister/segmentation/store.py               21      0      0      0   100%
src/setlister/tracklist/__init__.py                0      0      0      0   100%
src/setlister/tracklist/schemas.py                33      0      4      0   100%
src/setlister/tracklist/service.py                57      0     16      0   100%
------------------------------------------------------------------------------------------
TOTAL                                           1162      0    158      0   100%
Required test coverage of 100% reached. Total coverage: 100.00%
329 passed, 4 deselected, 8 warnings in 7.26s
```

프론트: lint → typecheck → Vitest → production build → Playwright 순서로 통과.
`pnpm test --reporter=verbose`로 AC 테스트 이름도 확인했다. 전체 Playwright `21 passed`.

```text
Test Files  28 passed (28)
Tests  173 passed (173)
Statements   : 100% ( 457/457 )
Branches     : 100% ( 419/419 )
Functions    : 100% ( 139/139 )
Lines        : 100% ( 398/398 )
```

Vitest 5의 에이전트 출력은 100% 파일을 숨기므로 같은 실행의 `coverage-final.json`을 설치된 공식
`@vitest/istanbul-lib-report` text 리포터(`skipFull:false`)로 출력했다. 아래는 그 원문이다.
`app/jobs/[jobId]/page.tsx`는 기존 정책에 따른 얇은 async 래퍼로 statement/branch/function이 모두 0개이며,
표의 0은 미실행 코드가 아니라 빈 측정 대상이다. 실제 경로는 Playwright에서 검증했다.

```text
----------------------|---------|----------|---------|---------|-------------------
File                  | % Stmts | % Branch | % Funcs | % Lines | Uncovered Line #s
----------------------|---------|----------|---------|---------|-------------------
All files             |     100 |      100 |     100 |     100 |
 app                  |     100 |      100 |     100 |     100 |
  fonts.ts            |     100 |      100 |     100 |     100 |
  layout.tsx          |     100 |      100 |     100 |     100 |
  page.tsx            |     100 |      100 |     100 |     100 |
 app/jobs/[jobId]     |       0 |        0 |       0 |       0 |
  page.tsx            |       0 |        0 |       0 |       0 |
 app/login            |     100 |      100 |     100 |     100 |
  page.tsx            |     100 |      100 |     100 |     100 |
 components           |     100 |      100 |     100 |     100 |
  app-shell.tsx       |     100 |      100 |     100 |     100 |
  comment-preview.tsx |     100 |      100 |     100 |     100 |
  copy-button.tsx     |     100 |      100 |     100 |     100 |
  export-buttons.tsx  |     100 |      100 |     100 |     100 |
  job-list.tsx        |     100 |      100 |     100 |     100 |
  job-progress.tsx    |     100 |      100 |     100 |     100 |
  job-view.tsx        |     100 |      100 |     100 |     100 |
  logo.tsx            |     100 |      100 |     100 |     100 |
  platform-badge.tsx  |     100 |      100 |     100 |     100 |
  result-area.tsx     |     100 |      100 |     100 |     100 |
  result-header.tsx   |     100 |      100 |     100 |     100 |
  sidebar.tsx         |     100 |      100 |     100 |     100 |
  submit-panel.tsx    |     100 |      100 |     100 |     100 |
  thumbnail.tsx       |     100 |      100 |     100 |     100 |
  topbar.tsx          |     100 |      100 |     100 |     100 |
  track-form.tsx      |     100 |      100 |     100 |     100 |
  track-list.tsx      |     100 |      100 |     100 |     100 |
 lib                  |     100 |      100 |     100 |     100 |
  auth.ts             |     100 |      100 |     100 |     100 |
  clipboard.ts        |     100 |      100 |     100 |     100 |
  export.ts           |     100 |      100 |     100 |     100 |
  format.ts           |     100 |      100 |     100 |     100 |
  guards.ts           |     100 |      100 |     100 |     100 |
  job-status.ts       |     100 |      100 |     100 |     100 |
  segments.ts         |     100 |      100 |     100 |     100 |
  timecode.ts         |     100 |      100 |     100 |     100 |
  tracks.ts           |     100 |      100 |     100 |     100 |
----------------------|---------|----------|---------|---------|-------------------
```

### AC → 실제 실행 테스트 → 결과

| AC | 실제 실행된 테스트 | 결과 |
|---|---|---|
| AC-1 | `tests/test_ingestion_models.py` — `test_source_record_persists_thumbnail_and_channel_name` | PASS |
| AC-2 | `tests/test_size_check.py` — `test_probe_youtube_returns_thumbnail_and_channel_name` | PASS |
| AC-3 | `tests/test_size_check.py` — `test_probe_youtube_falls_back_to_channel_when_uploader_missing` | PASS |
| AC-4 | `tests/test_size_check.py` — `test_probe_youtube_leaves_thumbnail_and_channel_name_none_when_missing` | PASS |
| AC-5 | `tests/test_jobs_youtube.py` — `test_submit_youtube_job_stores_video_metadata` | PASS |
| AC-6 | `tests/test_jobs_video.py` — `test_submit_video_job_stores_filename_as_title` | PASS |
| AC-7 | `tests/test_job_list.py` — `test_list_jobs_includes_thumbnail_url` | PASS |
| AC-8 | `tests/test_timeline.py` — `test_get_timeline_includes_thumbnail_and_channel_name` | PASS |
| AC-9 | `tests/test_timeline.py` — `test_get_timeline_leaves_pre_metadata_job_thumbnail_and_channel_null` | PASS |
| AC-10 | `frontend/src/components/job-list.test.tsx` — `shows a thumbnail image or a placeholder box per row` | PASS |
| AC-11 | `frontend/src/components/job-list.test.tsx + thumbnail.test.tsx` — `shows a thumbnail image or a placeholder box per row + renders a placeholder box for a non-https url (http/javascript/빈 문자열)` | PASS |
| AC-12 | `frontend/src/components/result-header.test.tsx` — `shows a thumbnail and channel name near the title` + `frontend/e2e/thumbnail.spec.ts`의 1280/375px 고정 크기 확인 | PASS |
| AC-13 | `frontend/src/components/result-header.test.tsx` — `hides the thumbnail and channel name when absent` | PASS |
| AC-14 | `frontend/src/components/result-header.test.tsx` — `hides the thumbnail for a non-https url` | PASS |
| AC-15 | `frontend/e2e/job-progress.spec.ts` — `follows a submitted job until it finishes` + `thumbnail.spec.ts`의 두 콘솔 검증 | PASS |

### 계약·문서·설계 대조

- nullable ORM 컬럼, yt-dlp 단일 probe의 `thumbnail`·`uploader or channel`, 업로드/이전 작업 null을 확인했다.
- `GET /jobs`의 `thumbnailUrl`, `GET /timeline/{videoId}`의 `thumbnailUrl`·`channelName` alias가 계약과 같다.
  인증·소유권·기존 오류 계약과 작업 상태 폴링 `GET /jobs/{jobId}`는 기존 계약을 유지한다(D4).
- `<img>`의 alt·lazy·고정 크기, HTTPS 신뢰 경계, 목록 placeholder, 헤더 null/비 HTTPS 숨김이 계약과 같다.
- PRD FR-09, ERD의 다이어그램·컬럼 표, 005·010·011·028 계약을 대조했다. ING 도메인 설명·028 계약 색인·
  README의 현황/새 컴포넌트를 보완했고, 쓰이지 않는 `className` prop 문구와 tasks의 기본값 설명을 바로잡았다.
- 프로덕션 diff에 `Any`·맨 컬렉션·ignore 우회·새 문자열 상태·도메인→API 의존·단일 구현 추상화 없음.
- 새 제품 결정 없음. 확정된 D1~D9를 유지했다.

### 화면 확인

- preview_start 도구 대신 Playwright webServer를 사용했다. `.claude/launch.json`과 같은 8000/3000 포트에서
  격리 e2e DB의 백엔드와 실제 프로덕션 프론트를 띄우고 007 CLI 세션 쿠키로 로그인했다.
- UI 데이터·HTTPS SVG 썸네일은 임시 Playwright route mock이다. 실제 yt-dlp/YouTube 네트워크는 호출하지 않았다.
  실제 업로드→결과 완주는 전체 e2e의 AC-15가 별도로 검증했다.
- 추가 UI 확인 `4 passed`: 1280px 라이트/다크, 375px 라이트/다크. 목록 정상·빈·로딩·오류,
  결과 정상·null·비 HTTPS·오류를 재현해 스크린샷 32개를 임시 디렉터리에 남겼다.
- 목록 이미지/null/비 HTTPS placeholder 모두 64×36px이고, 4개 설정·모든 촬영 상태에서 가로 넘침 없음. 헤더 이미지는 120×68px 고정이며 375px에서 제목 위에 쌓인다.
  4개 설정의 console error·pageerror 수집 결과는 모두 `[]`였다. 스크린샷을 직접 열어 배치를 확인했다.
- 증거: `/tmp/setlister-028-verify/` (`*-list.png`, `*-result.png`, `*-result-absent.png` 등).
  대표: [라이트 목록](/tmp/setlister-028-verify/desktop-light-list.png),
  [다크 결과](/tmp/setlister-028-verify/desktop-dark-result.png),
  [375px 목록](/tmp/setlister-028-verify/mobile-light-list.png),
  [375px 다크 결과](/tmp/setlister-028-verify/mobile-dark-result.png).
- 확인 못 함: 실제 YouTube CDN 이미지/yt-dlp 네트워크, 기존 설치 DB의 수동 마이그레이션.
  기존 DB는 `create_all`로 컬럼이 추가되지 않으므로, 028 이전 설치에는 백업 후 두 nullable 컬럼 추가 또는 재시드가 필요하다.
  검증 중 개발 DB·개발 소스에 대한 수동 변경은 하지 않았다.
