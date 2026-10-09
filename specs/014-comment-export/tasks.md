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
| AC-12 | T11 |
| AC-13 | T12 |

## 태스크

### T1 트랙을 `시각 아티스트 - 곡명` 줄로 시각순 정렬해 만든다
- AC: AC-1
- 테스트: unit — frontend/src/lib/export.test.ts ("formats tracks as YouTube comment lines")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): format tracks as YouTube comment timestamps
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 영상 길이(모르면 가장 늦은 시작)로 시각 형식을 고른다
- AC: AC-2, AC-3
- 테스트: unit — export.test.ts ("uses MM:SS under an hour", "falls back to the latest start time")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): pick the timestamp format from the video length
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 곡명 없는 트랙은 빼고, 아티스트 없으면 곡명만 쓴다
- AC: AC-4
- 테스트: unit — export.test.ts ("skips untitled tracks and handles missing artists")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): skip untitled tracks in the comment export
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 CSV를 BOM·CRLF·따옴표 규칙으로 만든다
- AC: AC-5
- 테스트: unit — export.test.ts ("builds an Excel-friendly CSV")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): export tracks as CSV
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 내보내기 파일 이름을 안전하게 만든다
- AC: AC-6
- 테스트: unit — export.test.ts ("builds safe export file names")
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(ui): build safe export file names
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 결과 영역에 댓글 미리보기를 보여준다
- AC: AC-7
- 테스트: unit — frontend/src/components/comment-preview.test.tsx ("previews the comment text")
- 수정 파일: frontend/src/components/comment-preview.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): preview the YouTube comment text
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 "전체 복사"가 클립보드에 쓰고 2초간 완료를 알린다
- AC: AC-8
- 테스트: unit — comment-preview.test.tsx ("copies and confirms", `navigator.clipboard` mock, fake timers), frontend/src/lib/clipboard.test.ts
- 수정 파일: frontend/src/components/comment-preview.tsx, frontend/src/lib/clipboard.ts
- 커밋: feat(ui): copy the comment text in one click
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 클립보드 쓰기에 실패하면 직접 복사하도록 안내한다
- AC: AC-9
- 테스트: unit — comment-preview.test.tsx ("explains a failed copy")
- 수정 파일: frontend/src/components/comment-preview.tsx
- 커밋: feat(ui): explain failed clipboard copies
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 헤더의 "타임스탬프 복사"도 같은 텍스트를 복사한다
- AC: AC-10
- 테스트: unit — frontend/src/components/result-header.test.tsx ("copies timestamps from the header")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): copy timestamps from the result header
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 TXT·CSV를 내려받는다
- AC: AC-11
- 테스트: unit — frontend/src/components/export-buttons.test.tsx (`URL.createObjectURL` mock)
- 수정 파일: frontend/src/components/export-buttons.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): download the track list as TXT or CSV
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T11 내보낼 곡이 없으면 버튼을 비활성화하고 안내한다
- AC: AC-12
- 테스트: unit — comment-preview.test.tsx, export-buttons.test.tsx ("disables export with nothing to export")
- 수정 파일: frontend/src/components/comment-preview.tsx, frontend/src/components/export-buttons.tsx
- 커밋: feat(ui): disable export when there is nothing to export
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T12 제출부터 복사까지 한 흐름으로 동작한다 (e2e, MVP 1차 완성 시나리오)
- AC: AC-13
- 유형: 확인 테스트 — T7 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/manual-tracklist.spec.ts (`context.grantPermissions(["clipboard-read", "clipboard-write"])`)
- 수정 파일: frontend/e2e/manual-tracklist.spec.ts
- 커밋: test(e2e): cover submitting, adding a track, and copying the comment
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
