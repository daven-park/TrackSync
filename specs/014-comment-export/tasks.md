# 014 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2, AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T7 |
| AC-9 | T8 |
| AC-10 | T9 |
| AC-11 | T10 |
| AC-12 | T11, T12 |
| AC-13 | T13 |
| AC-14 | T14 |
| AC-15 | T6, T14 |
| AC-16, AC-17, AC-18 | T15 |

## 공통
- 프론트엔드만 바꾼다. 백엔드는 건드리지 않는다 (영어 `detail`은 012 계약). VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (100% 커버리지 게이트 포함). 이 환경에서는 `PATH=/Users/buschanny/.nvm/versions/node/v22.21.1/bin:$PATH`를 앞에 붙인다.
- mock: 클립보드는 `Object.defineProperty(navigator, "clipboard", { value: { writeText: vi.fn() }, configurable: true })`, 다운로드는 `URL.createObjectURL`·`URL.revokeObjectURL`을 `vi.fn()`으로 바꾸고 `HTMLAnchorElement.prototype.click`을 spy한다. 2초 알림은 `vi.useFakeTimers()`.
- 시각 표기는 `lib/timecode.ts`의 `formatTimestamp`·`useHoursFor`를 쓴다 (다시 구현하지 않는다).
- T7은 알림을 항상 성공으로 보이게 하는 최소 구현으로 시작하고, 실패 분기는 T8이 테스트와 함께 넣는다 (각 커밋이 100%).
- 한국어 문구는 contract.md 그대로, 레이아웃은 `break-keep`, 색은 토큰 클래스만.

## 기존 테스트 변경
| 태스크 | 파일 | 무엇을·왜 |
|---|---|---|
| T9 | `result-header.test.tsx` | `ResultHeader`에 필수 prop `commentText`가 붙어 모든 렌더에 `commentText=""`를 더한다 (동작 단언은 그대로) |
| T14 | `result-header.test.tsx` "shows track count and singing time" | `toHaveClass("font-mono")` → `not.toHaveClass("font-mono")` — 헤더 메타 줄은 본문 폰트 + `tabular-nums` (R7) |
| T15 | `lib/tracks.test.ts` "reports validation and other failures" | 영어 `detail`을 그대로 돌려주던 단언을 한국어 문구 단언으로 바꾸고, 알려지지 않은 문자열·`Object.prototype` 이름 케이스를 더한다 |
| T15 | `components/track-form.test.tsx` "shows server errors", `components/track-list.test.tsx` "shows server errors while editing" | `"endTime must be greater than startTime"`가 화면에 보이던 단언을 "끝 시각은 시작 시각보다 늦어야 해요"로 바꾼다 |
| T15 | `e2e/track-editor.spec.ts` "edits and deletes a track" | 실서버 422 `"startTime must be less than the video duration"` 단언을 "시작 시각이 영상 길이를 넘어요"로 바꾼다 |

## 태스크

### T1 트랙을 `시각 아티스트 - 곡명` 줄로 시각순 정렬해 만든다
- AC: AC-1
- 테스트: unit — frontend/src/lib/export.test.ts ("formats tracks as YouTube comment lines")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): format tracks as YouTube comment timestamps
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 영상 길이(모르면 가장 늦은 시작)로 시각 형식을 고른다
- AC: AC-2, AC-3
- 유형: 확인 테스트 — T1이 `useHoursFor`를 이미 쓰므로 처음부터 통과한다 (RED는 `N/A (T1에서 구현)`)
- 테스트: unit — export.test.ts ("uses MM:SS under an hour", "falls back to the latest start time")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): pick the timestamp format from the video length
- [x] RED N/A (T1에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 곡명 없는 트랙은 빼고, 아티스트 없으면 곡명만 쓴다
- AC: AC-4
- 테스트: unit — export.test.ts ("skips untitled tracks and handles missing artists")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): skip untitled tracks in the comment export
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 CSV를 BOM·CRLF·따옴표 규칙으로 만든다
- AC: AC-5
- 테스트: unit — export.test.ts ("builds an Excel-friendly CSV")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): export tracks as CSV
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 내보내기 파일 이름을 안전하게 만든다
- AC: AC-6
- 테스트: unit — export.test.ts ("builds safe export file names")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): build safe export file names
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 결과 영역에 댓글 미리보기를 보여준다
- AC: AC-7
- 테스트: unit — frontend/src/components/comment-preview.test.tsx ("previews the comment text": 문구·안내·`<pre>`의 `font-mono`(AC-15)), job-view.test.tsx ("shows the comment preview of the tracks")
- 수정 파일: frontend/src/components/comment-preview.tsx, frontend/src/components/result-area.tsx (`sourceTitle` prop이 붙어 frontend/src/components/job-view.tsx도 한 줄 고친다)
- 커밋: feat(ui): preview the YouTube comment text
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 "전체 복사"가 클립보드에 쓰고 2초간 완료를 알린다
- AC: AC-8
- 테스트: unit — comment-preview.test.tsx ("copies and confirms": `navigator.clipboard` mock, fake timers, 2초 뒤 사라짐, 언마운트 정리), frontend/src/lib/clipboard.test.ts ("writes text to the clipboard", "reports failure when writing is refused or unsupported")
- 수정 파일: frontend/src/lib/clipboard.ts, frontend/src/components/copy-button.tsx, frontend/src/components/comment-preview.tsx (3개: 복사 동작과 그 버튼을 한 번에 만든다)
- 커밋: feat(ui): copy the comment text in one click
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 클립보드 쓰기에 실패하면 직접 복사하도록 안내한다
- AC: AC-9
- 테스트: unit — comment-preview.test.tsx ("explains a failed copy")
- 수정 파일: frontend/src/components/copy-button.tsx
- 커밋: feat(ui): explain failed clipboard copies
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 헤더의 "타임스탬프 복사"도 같은 텍스트를 복사한다
- AC: AC-10
- 테스트: unit — frontend/src/components/result-header.test.tsx ("copies timestamps from the header"), job-view.test.tsx ("copies the tracklist from the header")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx (`commentText`를 만들어 넘긴다)
- 커밋: feat(ui): copy timestamps from the result header
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 TXT·CSV를 내려받는다
- AC: AC-11
- 테스트: unit — frontend/src/components/export-buttons.test.tsx ("downloads the comment as TXT", "downloads the tracks as CSV": `URL.createObjectURL` mock, 내용·파일 이름·MIME, `revokeObjectURL` 호출)
- 수정 파일: frontend/src/components/export-buttons.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): download the track list as TXT or CSV
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 내보낼 곡이 없으면 복사 버튼을 비활성화하고 안내한다
- AC: AC-12 (복사 쪽)
- 테스트: unit — comment-preview.test.tsx ("shows a hint and disables copy with nothing to export"), result-header.test.tsx ("disables the header copy with nothing to export")
- 수정 파일: frontend/src/components/copy-button.tsx, frontend/src/components/comment-preview.tsx
- 커밋: feat(ui): disable copying when there is nothing to export
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 내보낼 곡이 없으면 TXT를, 트랙이 없으면 CSV를 비활성화한다
- AC: AC-12 (다운로드 쪽)
- 테스트: unit — export-buttons.test.tsx ("disables export with nothing to export": 곡명 있는 트랙 0개 → TXT 비활성·후보 트랙만이면 CSV 활성, 트랙 0개 → 둘 다 비활성)
- 수정 파일: frontend/src/components/export-buttons.tsx
- 커밋: feat(ui): disable downloads when there is nothing to export
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 제출부터 복사까지 한 흐름으로 동작한다 (e2e, MVP 1차 완성 시나리오)
- AC: AC-13
- 유형: 확인 테스트 — T7 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/manual-tracklist.spec.ts (`test.use({ permissions: ["clipboard-read", "clipboard-write"] })`, 짧은 wav 제출 → 완료 대기 → 트랙 추가 → "전체 복사" → `navigator.clipboard.readText()`에 그 줄)
- 수정 파일: frontend/e2e/manual-tracklist.spec.ts
- 커밋: test(e2e): cover submitting, adding a track, and copying the comment
- [x] RED N/A (T7에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 결과 헤더 메타 줄을 본문 폰트로 바꾼다 (모노는 시각·미리보기에만)
- AC: AC-14, AC-15 (행 시각 쪽)
- 테스트: unit — result-header.test.tsx ("uses the body font for the meta line": 메타 줄 요소에 `font-mono` 없음, 컨테이너 `tabular-nums`), track-list.test.tsx ("keeps the monospace font on start times" — 확인 테스트: 013에서 이미 구현, RED는 `N/A (013에서 구현)`)
- 수정 파일: frontend/src/components/result-header.tsx
- 커밋: fix(ui): set the result header meta line in the body font
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T15 서버 422를 한국어 문구로 바꿔 보여준다
- AC: AC-16, AC-17, AC-18
- 테스트: unit — lib/tracks.test.ts ("shows Korean messages for the known validation errors", "never passes an unknown server string through"), track-form.test.tsx ("shows server errors"), track-list.test.tsx ("shows server errors while editing"); e2e — e2e/track-editor.spec.ts ("edits and deletes a track")
- 수정 파일: frontend/src/lib/tracks.ts (한 곳에서만 변환)
- 기존 테스트 변경: 위 표 (T15 행 4개). 계약이 바뀌어 영어 단언이 틀려지므로 같은 커밋에서 고친다.
- 커밋: fix(ui): show Korean messages for server validation errors
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
