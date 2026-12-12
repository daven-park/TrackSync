# 074 태스크

| AC | 태스크 |
| --- | --- |
| AC-1 | T1, T2 |
| AC-2, AC-3 | T1 |

### T1 각 탭은 필요한 입력 하나를 제출한다

- 테스트: unit · `submit-panel.test.tsx`의 `offers file-only submission after a failed YouTube link`, `submits a YouTube link`, `shows a busy button while the request is pending`
- 수정 파일: `frontend/src/components/submit-panel.tsx`
- 커밋: `fix(ui): keep link and file submission separate`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 실제 파일 탭과 073 호환 API를 각각 확인한다

- 유형: 확인 테스트 — T1 및 073 API에서 구현
- 테스트: e2e · `submit.spec.ts`의 일반 파일 제출, 연결 API를 통한 기존 결과 재생
- 수정 파일: `frontend/e2e/submit.spec.ts`
- 커밋: `test(e2e): verify file-only submission UI`
- [x] RED — N/A (동작 확인)
- [x] GREEN
- [x] VERIFY
- [x] COMMIT
