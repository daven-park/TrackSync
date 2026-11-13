---
id: "028"
title: 썸네일·채널명
status: In Progress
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
spec-verify가 채운다: 날짜, 커밋 범위, `N passed`, 커버리지, 수용 기준별 결과.
