# 013 태스크

공통: 프론트엔드만 건드린다 (백엔드 변경 없음). `fetch`는 `vi.stubGlobal("fetch", vi.fn(...))`로 목 처리하고 `afterEach`에서 `vi.unstubAllGlobals()`. 사용자 조작은 `fireEvent` (user-event 미설치). 요청 본문은 `JSON.parse(init.body)`로 확인한다.
VERIFY = `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (100% 게이트). e2e 태스크는 그 e2e 파일도.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T4, T6 |
| AC-3 | T5 |
| AC-4 | T8, T9 |
| AC-5 | T10, T14 |
| AC-6 | T11, T15 |
| AC-7 | T13 |
| AC-8 | T16 |
| AC-9 | T18, T19, T20 |
| AC-10 | T22 |
| AC-11 | T23 |
| AC-12 | T24 |
| AC-13 | T17, T21 |

## 태스크

### T1 시각 문자열을 초로 바꾸고 초를 표기 규칙대로 쓴다
- AC: AC-1
- 테스트: unit — frontend/src/lib/timecode.test.ts ("parses timestamps", "formats timestamps")
- 수정 파일: frontend/src/lib/timecode.ts
- 커밋: feat(ui): parse and format track timestamps
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 행의 시각 표기 형식과 길이를 정한다
- AC: — (선행: AC-2의 행 표기. `useHoursFor`·`formatLength`)
- 테스트: unit — timecode.test.ts ("picks the hour format from the duration or the latest start", "formats a track length")
- 수정 파일: frontend/src/lib/timecode.ts
- 커밋: feat(ui): choose the timestamp format for a track list
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 트랙 응답을 타입 가드로 좁히고 시각순으로 정렬한다
- AC: — (선행: AC-2·AC-4가 쓰는 `Track`·`isTrackList`·`sortTracks`)
- 테스트: unit — frontend/src/lib/tracks.test.ts ("narrows track bodies", "sorts by start time then id")
- 수정 파일: frontend/src/lib/tracks.ts
- 커밋: feat(ui): add the track type guard and ordering
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 트랙 행을 렌더하고 길이는 끝 시각이 있을 때만 보여준다
- AC: AC-2
- 테스트: unit — frontend/src/components/track-list.test.tsx ("renders tracks in time order": 끝 시각 없는 행엔 길이 없음, 영상 길이 ≥ 1시간이면 `HH:MM:SS`, 곡명 null이면 "제목 없음")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): list tracks with their lengths
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 트랙이 없으면 빈 상태 안내를 보여준다
- AC: AC-3
- 테스트: unit — track-list.test.tsx ("shows an empty state")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): show an empty track list state
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 결과 화면이 타임라인의 트랙 목록을 보여준다
- AC: AC-2
- 테스트: unit — frontend/src/components/job-view.test.tsx ("lists the timeline tracks in the result area", "fails when the timeline has malformed tracks")
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): list tracks on the result page
- 메모: 기존 테스트 변경: ResultArea의 임시 문구 "처리가 끝났어요"가 사라지므로 job-view.test.tsx의 그 단언 6곳을 `region "분석 결과"` 단언으로, 타임라인 목 본문에 `tracks: []`를 추가한다. frontend/e2e/job-progress.spec.ts의 `getByText("처리가 끝났어요")`는 `getByRole("region", { name: "분석 결과" })`로 바꾸고 그 파일도 이 태스크에서 실행한다 (수정 파일 3개: 같은 변경의 소비자).
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 트랙 추가 요청(POST)과 응답 처리를 만든다
- AC: — (선행: AC-4·AC-6이 쓰는 `createTrack`)
- 테스트: unit — frontend/src/lib/tracks.test.ts ("posts a new track" 201 본문 가드·요청 본문·`credentials`, "reports validation and other failures" 422 문자열·422 배열·422 그 밖 모양·500·가드 실패·네트워크 오류)
- 수정 파일: frontend/src/lib/tracks.ts
- 커밋: feat(ui): request track creation
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 추가 폼으로 트랙을 추가하면 폼이 비워진다
- AC: AC-4
- 테스트: unit — frontend/src/components/track-form.test.tsx ("adds a track": `startTime` 872·`title`만 보내고 `endTime`·`artist` 키 없음, `onAdded` 호출, 입력이 비워짐; "sends the optional fields when filled")
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): add tracks from a form
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 추가한 트랙이 목록의 시각 순 자리에 들어간다
- AC: AC-4
- 테스트: unit — job-view.test.tsx ("inserts an added track in time order": 폼 제출 후 행이 시각순 중간에 나타남) — `jobId`·`onChange`를 `ResultArea`에 넘긴다
- 수정 파일: frontend/src/components/result-area.tsx, frontend/src/components/job-view.tsx
- 커밋: feat(ui): put added tracks in time order
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 시각 형식이 틀리면 요청 없이 알려준다
- AC: AC-5
- 테스트: unit — track-form.test.tsx ("rejects malformed timestamps": 시작 `1:60`·끝 `abc` 각각 안내가 보이고 `fetch`를 부르지 않음)
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): validate track timestamps before saving
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 서버 검증 실패와 저장 실패를 보여준다
- AC: AC-6
- 테스트: unit — track-form.test.tsx ("shows server validation errors": 422 문자열 detail 그대로, 422 배열 "입력값을 확인해 주세요", 500 "트랙을 저장하지 못했어요", 요청 중 "추가" 비활성)
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): show track save errors from the server
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 트랙 수정(PATCH)·삭제(DELETE) 요청을 만든다
- AC: — (선행: AC-7·AC-9가 쓰는 `updateTrack`·`deleteTrack`)
- 테스트: unit — tracks.test.ts ("patches only the given keys" `{title}`만 / `{endTime: null}` 본문 그대로, 가드·422·실패는 T7과 같은 함수 `requestTrack`을 지난다; "deletes a track" 204 true, 그 밖 false, 네트워크 오류 false)
- 수정 파일: frontend/src/lib/tracks.ts
- 커밋: feat(ui): request track updates and deletion
- 메모: T7의 `requestTrack`이 이미 `"POST" | "PATCH"`를 받는다 — `updateTrack`은 그걸 한 줄로 부른다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 행을 편집해 바뀐 필드만 저장한다
- AC: AC-7
- 테스트: unit — track-list.test.tsx ("saves only edited fields": 곡명만 바꾸면 본문 `{title}` 하나, 행 갱신·`onChange`가 정렬된 목록; "sends null when clearing optional fields": 끝 시각·아티스트 비움 → `null`, 키가 없는 필드는 안 실림, 초 미만 시각은 건드리지 않으면 안 실림)
- 수정 파일: frontend/src/components/track-list.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): edit tracks inline
- 메모: `TrackList`에 `jobId`·`onChange` props를 더하고 `ResultArea`가 넘긴다. 기존 T4·T5 테스트의 render 호출에 두 props가 붙는다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 편집 중 시각 형식이 틀리면 요청 없이 알려준다
- AC: AC-5
- 테스트: unit — track-list.test.tsx ("rejects malformed timestamps while editing")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): validate timestamps while editing tracks
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T15 편집 중 서버 검증 실패와 저장 실패를 보여준다
- AC: AC-6
- 테스트: unit — track-list.test.tsx ("shows server errors while editing": 422 문자열·배열, 500, 저장 중 버튼 비활성)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): show track edit errors from the server
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T16 편집을 취소하면 원래 값으로 돌아간다
- AC: AC-8
- 테스트: unit — track-list.test.tsx ("cancels an edit": 입력을 바꾼 뒤 "취소" → 원래 값, `fetch` 안 부름)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): cancel track edits
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T17 편집을 열고 닫을 때 포커스가 따라간다
- AC: AC-13
- 테스트: unit — track-list.test.tsx ("moves focus into the edit form and back": 열면 시작 시각 입력, "취소"·`Escape`·저장 성공이면 "<곡명> 수정" 버튼)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): manage focus while editing tracks
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T18 한 번 더 확인한 뒤 트랙을 지운다
- AC: AC-9
- 테스트: unit — track-list.test.tsx ("deletes a track after confirmation": "삭제" → "삭제할까요?" → "삭제", `DELETE` 호출·행 사라짐·`onChange`·포커스가 `트랙 목록` 영역으로)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): delete tracks after confirmation
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T19 삭제 확인에서 취소하면 요청하지 않는다
- AC: AC-9
- 테스트: unit — track-list.test.tsx ("keeps the track when deletion is cancelled")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): cancel track deletion
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T20 삭제가 실패하면 알려준다
- AC: AC-9
- 테스트: unit — track-list.test.tsx ("shows an error when deletion fails": 확인이 열린 채 "트랙을 삭제하지 못했어요")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): show track deletion errors
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T21 삭제 확인을 열고 닫을 때 포커스가 따라간다
- AC: AC-13
- 테스트: unit — track-list.test.tsx ("moves focus into the delete confirmation and back": 열면 "취소", "취소"·`Escape`면 "<곡명> 삭제" 버튼)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): manage focus while confirming deletion
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T22 헤더에 총 곡 수와 총 가창시간을 보여준다
- AC: AC-10
- 테스트: unit — result-header.test.tsx ("shows track count and singing time": 0이면 가창시간 숨김), tracks.test.ts ("sums the lengths of tracks that have an end"), job-view.test.tsx ("passes the track totals to the header")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx, frontend/src/lib/tracks.ts
- 커밋: feat(ui): show track count and total singing time
- 메모: 수정 파일 3개: `singingSeconds`(순수 함수)·헤더 props·JobView 연결이 한 동작의 세 면이다. 기존 result-header 테스트의 render 호출에 두 props가 붙는다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T23 작업 목록의 끝난 작업에 곡 수를 보여준다
- AC: AC-11
- 테스트: unit — job-list.test.tsx ("shows track counts for finished jobs": `done`·`partial`만 " · N곡", 진행 중·실패는 없음; 가드가 `trackCount` 없는 본문을 거절)
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): show track counts in the job list
- 메모: 기존 테스트 변경: job-list.test.tsx의 `job()` 기본값에 `trackCount: 0`을 추가하고, 홈 page.test.tsx에 목 본문이 있으면 같이 맞춘다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T24 결과 화면에서 추가한 트랙이 새로고침 후에도 남는다 (e2e)
- AC: AC-12
- 유형: 확인 테스트 — T9 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/track-editor.spec.ts ("keeps a manually added track after a reload": 파일을 올려 `done`까지 기다림 → 시작 `0:01`·고유한 곡명 추가 → 행 보임 → 새로고침 → 그 행이 그대로; "edits and deletes a track": 곡명만 수정, 영상 길이를 넘는 시작 시각은 서버의 문자열 422가 행 안에 보임, 삭제 확인 후 새로고침해도 없음)
- 수정 파일: frontend/e2e/track-editor.spec.ts
- 커밋: test(e2e): persist manually added tracks
- [x] RED N/A (T9에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
