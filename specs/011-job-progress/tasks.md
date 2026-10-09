# 011 태스크

컴포넌트 테스트: `frontend/src/components/job-view.test.tsx` (`fetch` mock, 폴링은 `vi.useFakeTimers()`),
`frontend/src/components/result-header.test.tsx`.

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

## 태스크

### T1 진행 중이면 진행 문구·단계·진행 바를 보여준다
- AC: AC-1
- 테스트: unit — job-view.test.tsx ("shows progress while the job runs")
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/job-progress.tsx, frontend/src/app/jobs/[jobId]/page.tsx
- 커밋: feat(ui): show job progress on the result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 진행 중이면 4초마다 상태를 다시 부른다
- AC: AC-2
- 테스트: unit — job-view.test.tsx ("polls every four seconds")
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): poll job status every four seconds
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 `done`이 되면 폴링을 멈추고 결과 영역을 보여준다
- AC: AC-3
- 테스트: unit — job-view.test.tsx ("stops polling and shows results when done")
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): show the result area when a job finishes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 `partial`이면 결과 영역에 일부 실패 안내를 붙인다
- AC: AC-4
- 테스트: unit — job-view.test.tsx ("notes partial results")
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): explain partially processed jobs
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 `failed`면 폴링을 멈추고 실패 안내를 보여준다
- AC: AC-5
- 테스트: unit — job-view.test.tsx ("shows failed jobs")
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): show failed jobs on the result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 404와 401을 구분해 안내한다
- AC: AC-6
- 테스트: unit — job-view.test.tsx ("handles missing jobs and signed-out users")
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): handle missing jobs and signed-out users on the result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 헤더에 제목·플랫폼·길이를 보여준다
- AC: AC-7
- 테스트: unit — result-header.test.tsx ("shows title, platform, and length")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx
- 커밋: feat(ui): show video title and length in the result header
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 끝난 작업은 헤더에 분석 완료 시각을 보여준다
- AC: AC-8
- 테스트: unit — result-header.test.tsx ("shows when analysis finished")
- 수정 파일: frontend/src/components/result-header.tsx
- 커밋: feat(ui): show the finish time in the result header
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 제출한 wav가 결과 화면에서 처리 완료까지 보인다 (e2e)
- AC: AC-9
- 유형: 확인 테스트 — 002·T3 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/job-progress.spec.ts (타임아웃 60초)
- 수정 파일: frontend/e2e/job-progress.spec.ts
- 커밋: test(e2e): follow a submitted job until it finishes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
