# 024 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인+브랜치 100%).
- 프론트엔드 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (100%). pnpm/node 명령은 node 22 PATH로 실행한다.
- 백엔드 테스트는 `tests/test_job_status.py`의 `authed_client` 픽스처(in-memory SQLite + `TestClient`, integration)를 쓴다.
- 프론트 테스트는 `job-view.test.tsx`의 `stubApi`·`jobBody` 도우미로 `fetch`를 목 처리한다. 상태 응답 `progress`를 넘길 땐 `jobBody(status, { progress })`.
- e2e는 실제 백엔드로 파일을 제출해 진짜 `jobId`를 얻고, 상태 요청 하나만 `page.route`의 `route.fetch()` + 본문 교체로 `segmenting`(2/5)으로 바꾼다
  (실제 처리는 스텁 처리기라 순식간에 끝나서 진행 중 화면을 실서버로는 붙잡을 수 없다 — CORS 헤더는 실제 응답 것을 그대로 쓴다).

## 기존 테스트 변경 (의도한 계약 변경)

| 태스크 | 파일 · 테스트 | 무엇을 | 왜 |
|---|---|---|---|
| T1 | tests/test_job_status.py › `test_get_job_status_reports_progress_from_completed_chunk_count` | `steps`의 `done` 기대값 `[T,T,T,T]` → `[T,T,T,F]` | segmenting의 마지막 단계는 아직 끝나지 않았다 (R1) |
| T1 | tests/test_job_status.py › `test_get_job_status_marks_no_steps_done_for_a_still_queued_source` | 기대값 `[T,F,F,F]` → `[F,F,F,F]`, 이름의 "no steps"와 이제 일치 | `queued`는 진행 중인 단계라 아직 끝난 단계가 없다 (R1) |
| T1 | 같은 파일 › `…every_step_done_for_a_finished_source`, `…no_step_done_for_a_failed_source` | 새 파라미터화 테스트(`done`·`partial`·`failed` 포함)가 덮으므로 중복 둘을 지운다 | 같은 동작을 한 테스트가 상태 7가지로 고정 |
| T4 | frontend/src/components/job-view.test.tsx › `jobBody` | 기본 응답에 `progress: null` 추가 | 가드가 `progress`를 요구한다 (R2) |
| T6 | 같은 파일 › `shows progress while the job runs` | `extracting_audio` 응답의 `steps(3)` → `steps(2)`, 바 3/4 → 2/4 | 새 규칙에서 오디오 추출 중엔 앞 둘만 끝났다 (R1, R4) |

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T4 (T3은 AC 없는 선행 리팩터링) |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |

## 태스크

### T1 단계는 끝난 뒤에만 완료로 표시한다
- AC: AC-1
- 테스트: integration — tests/test_job_status.py::test_get_job_status_marks_a_step_done_only_after_its_stage_finished (7개 상태 파라미터화) + 위 "기존 테스트 변경"
- 수정 파일: src/setlister/api/routers/jobs.py (`_steps`, docstring)
- 커밋: fix(api): mark a step done only after its stage has finished
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 작업 상태 응답에 청크 진행을 싣는다
- AC: AC-2, AC-3
- 테스트: integration — tests/test_job_status.py::test_get_job_status_reports_progress_from_completed_chunk_count (progress 단언 추가), ::test_get_job_status_reports_no_progress_without_chunks
- 수정 파일: src/setlister/api/schemas.py (`JobProgressOut`을 `JobStatusOut` 위로, `progress` 필드), src/setlister/api/routers/jobs.py (`_chunk_progress`, `_progress_text`가 공유)
- 커밋: feat(api): expose chunk progress on the job status response
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 청크 진행 가드를 목록과 결과 화면이 함께 쓰도록 lib로 옮긴다
- AC: — (선행 리팩터링: T4가 같은 가드를 쓴다. 동작 변경 없음, 기존 job-list 테스트가 고정)
- 테스트: 기존 frontend/src/components/job-list.test.tsx 전체가 그대로 통과 (RED 없음)
- 수정 파일: frontend/src/lib/job-status.ts (`ChunkProgress`, `isChunkProgress`), frontend/src/components/job-list.tsx
- 커밋: refactor(ui): share the chunk progress guard between the job list and the result page
- [x] RED N/A (리팩터링 — 기존 job-list 테스트가 동작을 고정)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 결과 화면은 모양이 틀린 `progress`를 불러오기 실패로 본다
- AC: AC-4
- 테스트: unit — frontend/src/components/job-view.test.tsx › "shows a load failure when the progress field is malformed" + 위 `jobBody` 변경
- 수정 파일: frontend/src/components/job-view.tsx (`JobStatusBody.progress`, 가드)
- 커밋: feat(ui): require a well-formed progress field in the job status body
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 분석 중에는 진행 바가 청크 진행을 보여준다
- AC: AC-5
- 테스트: unit — frontend/src/components/job-view.test.tsx › "shows chunk progress in the bar while segmenting"
- 수정 파일: frontend/src/components/job-progress.tsx (props `status`·`progress`, 바 값), frontend/src/components/job-view.tsx (두 props 전달)
- 커밋: fix(ui): show chunk progress in the bar while segmenting
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 다른 진행 중 상태에서는 진행 바가 끝난 단계 수를 보여준다
- AC: AC-6
- 테스트: unit — frontend/src/components/job-view.test.tsx › "bars finished steps out of four when there is no chunk progress" (queued 0/4, downloading 1/4, extracting_audio 2/4, progress 없는 segmenting 3/4) + 위 "기존 테스트 변경"
- 유형: 확인 테스트 — T5의 조건 분기가 이미 이 경로를 만든다 (RED는 N/A)
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): pin the step-based bar for stages without chunk progress
- [x] RED N/A (T5에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 e2e: 분석 중 화면이 청크 진행과 앞 셋의 체크를 보여준다
- AC: AC-7
- 테스트: e2e — frontend/e2e/job-progress.spec.ts › "shows chunk progress while a job is segmenting"
- 유형: 확인 테스트 — T2(백엔드 필드)·T5(바)가 있으면 통과
- 수정 파일: 없음 (테스트만)
- 커밋: test(e2e): show chunk progress while a job is segmenting
- [x] RED N/A (T2·T5에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
