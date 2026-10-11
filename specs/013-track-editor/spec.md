---
id: "013"
title: 트랙 편집 화면
status: Done
milestone: M2
domains: [TRK, UI]
prd: [FR-11]
depends_on: ["010", "011", "012"]
---

# 013 트랙 편집 화면

## 배경
결과 화면의 결과 영역(011)은 비어 있다. 트랙 API(012)로 목록을 보여주고 직접 추가·수정·삭제하게 한다.
와이어프레임 결과 화면 오른쪽 트랙 카드 목록과 "직접 곡 추가"에 해당한다.

## 사용자 스토리
- 사용자로서 방송을 보며 곡이 시작한 시각과 곡명을 빠르게 적어 넣고, 틀린 걸 바로 고치고 싶다.

## 요구사항
- R1. 시각 입력은 `HH:MM:SS`, `MM:SS`, `SS` 형식을 받는다. 표시는 영상 길이 규칙(1시간 이상 `HH:MM:SS`)을 따른다.
- R2. 트랙 행: 시작 시각(모노 폰트), 길이(끝 시각이 있을 때만 `M:SS`), 곡명, 아티스트, 수정·삭제 버튼.
- R3. 트랙이 없으면 빈 상태 안내.
- R4. 추가 폼: 시작 시각(필수)·끝 시각·곡명(필수)·아티스트. 성공하면 목록의 시각 순 자리에 들어가고 폼이 비워진다.
- R5. 시각 형식이 틀리면 요청하지 않고 알려준다. 서버 422는 입력 확인 안내로 보여준다.
- R6. 수정: 행을 편집 모드로 바꿔 바뀐 필드만 `PATCH`. 취소하면 원래 값으로.
- R7. 삭제: 한 번 더 확인한 뒤 `DELETE`.
- R8. 헤더에 총 곡 수와 총 가창시간(끝 시각 있는 트랙 길이 합, 0이면 숨김).
- R9. 홈 작업 목록의 끝난 작업 행에 "N곡"을 보여준다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `parseTimestamp("1:02:03") = 3723`, `("14:32") = 872`, `("45") = 45`, `("1:60")`·`("abc")`·`("")` → null; `formatTimestamp(872, true) = "00:14:32"`, `(872, false) = "14:32"` | R1 | unit |
| AC-2 | Given 트랙 2개(하나는 끝 시각 없음), Then 시각순 행에 시각·곡명·아티스트가 보이고 길이는 끝 시각 있는 행에만 있다 | R2 | unit |
| AC-3 | Given 트랙 0개, Then "아직 트랙이 없어요"가 보인다 | R3 | unit |
| AC-4 | Given 추가 폼에 `14:32`·곡명 입력, When "추가", Then `POST`(startTime 872) 후 새 행이 시각 순 자리에 들어가고 폼이 비워진다 | R4 | unit |
| AC-5 | Given 시작 시각 `1:60`, When "추가"(추가 폼) 또는 "저장"(편집 행), Then "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요"가 보이고 요청하지 않는다 | R5 | unit |
| AC-6 | Given 서버 422(추가 폼·편집 행 모두), Then "입력값을 확인해 주세요"(문자열 detail이면 그것)가 보인다. 그 밖의 실패는 "트랙을 저장하지 못했어요" _(2026-10-11 014에서 갱신: 문자열 detail은 그대로 보이지 않고 알려진 세 문구만 한국어로, 나머지는 "입력값을 확인해 주세요" — [014 AC-16·17](../014-comment-export/spec.md))_ | R5 | unit |
| AC-7 | Given 행 편집에서 곡명만 바꿈, When "저장", Then `PATCH` 본문은 `{title}` 하나이고 행이 갱신된다. 끝 시각·아티스트를 비우면 `null`로 보낸다 | R6 | unit |
| AC-8 | When 편집 중 "취소", Then 원래 값이 보이고 요청하지 않는다 | R6 | unit |
| AC-9 | When "삭제" → 확인 "삭제", Then `DELETE` 후 행이 사라진다. 확인에서 "취소"면 요청하지 않는다. 실패하면 "트랙을 삭제하지 못했어요" | R7 | unit |
| AC-10 | Given 끝 시각 있는 트랙 길이 합 6480초·트랙 3개, Then 헤더에 "총 3곡", "총 가창시간 1시간 48분"이 보인다 | R8 | unit |
| AC-11 | Given `done` 작업 `trackCount: 18`, Then 작업 목록 행 상태가 "완료 · 18곡"이다 | R9 | unit |
| AC-12 | Given 로그인 상태에서 처리 끝난 작업, When 결과 화면에서 트랙을 추가하면, Then 새로고침 후에도 그 트랙이 보인다 | R4 | e2e |
| AC-13 | When 편집·삭제 확인을 열면, Then 포커스가 입력(편집)·"취소"(삭제 확인)로 가고, `Escape`·"취소"로 닫으면 연 버튼으로 돌아온다 | R6, R7 | unit |

## 계약
[contract.md](contract.md). API: [012](../012-track-api/contract.md).

## 데이터 변경
없음.

## 범위 밖
- 재생 버튼·재생 중 하이라이트, 검색·필터, 장르·키, 메모·챕터 (Post-MVP)
- 신뢰도 배지 — 수동 트랙엔 없음. 표시는 ML 보류 020

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-11. 커밋 범위 `c3c8df5..HEAD` (시작 커밋 `c3c8df5`; 그 앞에 계약·태스크 갱신 `01a4b74`, `99a1b6d`). 구현 T1~T24 24개 + 문서 갱신 커밋.
- 백엔드는 코드를 고치지 않았다(012 이후 그대로). 파이프라인은 전부 돌렸다: `ruff check`·`ruff format --check`·`mypy` 통과, unit `145 passed`, integration `109 passed`,
  전체 게이트 `254 passed, 4 deselected`(라인·브랜치 TOTAL 1021 stmts / 148 branches, Miss 0, 파일 전부 100%), e2e(`pytest -m e2e`) `4 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `21 files, 130 passed`, Statements 387/387, Branches 363/363, Functions 111/111, Lines 341/341
  (새·바뀐 파일: `lib/timecode.ts` 16/16 br, `lib/tracks.ts` 32/32, `components/track-form.tsx` 14/14, `components/track-list.tsx` 61/61, `components/job-view.tsx` 75/75,
  `components/job-list.tsx` 55/55, `components/result-header.tsx` 10/10, `components/result-area.tsx` 0/0 — 전부 100%), `pnpm build` 통과, Playwright `15 passed`.

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | timecode.test.ts::parseTimestamp parses timestamps / rejects what is not a timestamp, ::formatTimestamp formats timestamps | PASSED |
| AC-2 | track-list.test.tsx::renders tracks in time order, job-view.test.tsx::lists the timeline tracks in the result area | PASSED |
| AC-3 | track-list.test.tsx::shows an empty state | PASSED |
| AC-4 | track-form.test.tsx::adds a track, ::sends the optional fields when filled, job-view.test.tsx::inserts an added track in time order | PASSED |
| AC-5 | track-form.test.tsx::rejects malformed timestamps, track-list.test.tsx::rejects malformed timestamps while editing | PASSED |
| AC-6 | track-form.test.tsx::shows server errors, track-list.test.tsx::shows server errors while editing, tracks.test.ts::reports validation and other failures | PASSED |
| AC-7 | track-list.test.tsx::saves only edited fields, ::sends null when clearing optional fields, ::moves an edited track to its place in time, tracks.test.ts::patches only the given keys | PASSED |
| AC-8 | track-list.test.tsx::cancels an edit | PASSED |
| AC-9 | track-list.test.tsx::deletes a track after confirmation, ::keeps the track when deletion is cancelled, ::shows an error when deletion fails, tracks.test.ts::deletes a track | PASSED |
| AC-10 | result-header.test.tsx::shows track count and singing time, job-view.test.tsx::passes the track totals to the header, tracks.test.ts::sums the lengths of tracks that have an end | PASSED |
| AC-11 | job-list.test.tsx::shows track counts for finished jobs | PASSED |
| AC-12 | e2e/track-editor.spec.ts::keeps a manually added track after a reload (+ ::edits and deletes a track) | PASSED |
| AC-13 | track-list.test.tsx::moves focus into the edit form and back, ::moves focus into the delete confirmation and back | PASSED |

- 계약 대조: `lib/tracks.ts`·`lib/timecode.ts`의 시그니처, `TrackForm`·`TrackList`·`ResultArea`·`ResultHeader`·`JobList`의 문구와 마크업이 contract.md와 같다.
  PATCH는 바뀐 키만 싣고 끝 시각·아티스트를 비우면 `null`(실서버 e2e로도 확인: 영상 길이를 넘는 시작 시각에 서버의 문자열 422가 행 안에 그대로 보임).
  422는 문자열 detail이면 그대로, 배열이면 "입력값을 확인해 주세요". `formatTotal`은 만들지 않고 `formatDuration`을 쓴다. 트랙 상태는 계약대로 `JobView`가 갖는다.
  CONTRIBUTING.md 3.1: diff에 `any`·`@ts-ignore`·단언 `as`(`as const`만)·`window.confirm`·hex 색 없음, 응답은 전부 타입 가드(`isTrack`·`isTrackList`·`isJobSummary`의 `trackCount`)로 좁힘.
- 화면 확인: 임시 SQLite DB(`scratchpad/013/shot.db`)에 완료 작업 + 트랙 4개(하나는 끝 시각 없음)를 시드하고, 실제 백엔드(테스트용 비밀키, 그 프로세스 환경에서만)와 프로덕션 빌드 프런트를 띄워 Playwright(Chromium)로 확인했다.
  라이트·다크, 1280px와 375px(가로 스크롤 없음: 보기·편집·삭제 확인 모두 scrollWidth 375), 편집 모드, 삭제 확인, 시각 형식 오류, 홈 목록의 "완료 · 4곡"·"부분 완료 · 2곡". 콘솔·페이지 에러 없음.
  키보드: 수정 → 시작 시각 입력에 포커스, `Escape` → "수정" 버튼으로 복귀, 삭제 → "취소"에 포커스.
  확인 못 함: 진행 중(`segmenting`) 작업의 홈 목록 행(시드한 작업이 서버 시작 시 복구 처리로 끝나 버림 — 011 화면이고 이 스펙에서 바뀌지 않음), 실제 스크린 리더 낭독.
