# 013 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T9 |
| AC-10 | T10 |
| AC-11 | T11 |
| AC-12 | T12 |

## 태스크

### T1 시각 문자열을 초로 바꾸고 초를 표기 규칙대로 쓴다
- AC: AC-1
- 테스트: unit — frontend/src/lib/timecode.test.ts
- 수정 파일: frontend/src/lib/timecode.ts
- 커밋: feat(ui): parse and format track timestamps
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 트랙 행을 시각순으로 렌더하고 길이는 끝 시각이 있을 때만 보여준다
- AC: AC-2
- 테스트: unit — frontend/src/components/track-list.test.tsx ("renders tracks in time order")
- 수정 파일: frontend/src/components/track-list.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): list tracks on the result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 트랙이 없으면 빈 상태 안내를 보여준다
- AC: AC-3
- 테스트: unit — track-list.test.tsx ("shows an empty state")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): show an empty track list state
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 추가 폼으로 트랙을 추가하면 시각 순 자리에 들어간다
- AC: AC-4
- 테스트: unit — frontend/src/components/track-form.test.tsx ("adds a track"), track-list.test.tsx ("inserts added tracks in order")
- 수정 파일: frontend/src/components/track-form.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): add tracks from the result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 시각 형식이 틀리면 요청 없이 알려준다
- AC: AC-5
- 테스트: unit — track-form.test.tsx ("rejects malformed timestamps")
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): validate track timestamps before saving
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 서버 검증 실패를 보여준다
- AC: AC-6
- 테스트: unit — track-form.test.tsx ("shows server validation errors")
- 수정 파일: frontend/src/components/track-form.tsx
- 커밋: feat(ui): show track validation errors from the server
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 행을 편집해 바뀐 필드만 저장한다
- AC: AC-7
- 테스트: unit — track-list.test.tsx ("saves only edited fields")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): edit tracks inline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 편집을 취소하면 원래 값으로 돌아간다
- AC: AC-8
- 테스트: unit — track-list.test.tsx ("cancels an edit")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): cancel track edits
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 한 번 더 확인한 뒤 트랙을 지운다
- AC: AC-9
- 테스트: unit — track-list.test.tsx ("deletes a track after confirmation")
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): delete tracks after confirmation
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 헤더에 총 곡 수와 총 가창시간을 보여준다
- AC: AC-10
- 테스트: unit — frontend/src/components/result-header.test.tsx ("shows track count and singing time")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): show track count and total singing time
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T11 작업 목록의 끝난 작업에 곡 수를 보여준다
- AC: AC-11
- 테스트: unit — frontend/src/components/job-list.test.tsx ("shows track counts for finished jobs")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): show track counts in the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T12 결과 화면에서 추가한 트랙이 새로고침 후에도 남는다 (e2e)
- AC: AC-12
- 유형: 확인 테스트 — T4 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/track-editor.spec.ts
- 수정 파일: frontend/e2e/track-editor.spec.ts
- 커밋: test(e2e): persist manually added tracks
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
