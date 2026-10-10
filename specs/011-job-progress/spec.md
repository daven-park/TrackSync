---
id: "011"
title: 결과 화면 — 진행 상태와 헤더
status: In Progress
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
