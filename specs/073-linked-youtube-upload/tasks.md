# 073 태스크

YouTube 네트워크 호출은 경계에서 확인한다. 브라우저 E2E는 실제 백엔드와 업로드 파일을 사용하며 IFrame API만 스텁 처리한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1~3 | T1 |
| AC-4 | T2 |
| AC-5 | T3, T4 |

### T1 파일 제출에 재생 링크를 저장한다

- AC: AC-1~3
- 테스트: integration — `tests/test_jobs_video.py::test_submit_video_with_youtube_playback`, `test_invalid_youtube_playback_creates_no_job` 및 기존 업로드 인증·용량 테스트
- 수정 파일: `src/setlister/api/routers/jobs.py`, `src/setlister/ingest/youtube_url.py`
- 커밋: `feat(ingest): link YouTube playback to file uploads`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 파일 탭에서 재생 링크를 함께 제출한다

- AC: AC-4
- 테스트: unit — `submit-panel.test.tsx`의 `carries a failed YouTube link to the file upload`, `reports an invalid linked playback URL`
- 수정 파일: `frontend/src/components/submit-panel.tsx`
- 커밋: `feat(ui): add YouTube playback to file submission`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 재생 링크와 연결된 결과에 플레이어를 표시한다

- AC: AC-5
- 테스트: unit — `job-view.test.tsx`의 `shows the video player for a linked upload`. 기존 업로드 플레이어 미표시 테스트는 링크 없는 업로드로 명시한다.
- 수정 파일: `frontend/src/components/job-view.tsx`
- 커밋: `feat(ui): play linked YouTube videos in upload results`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 실제 API를 통해 연결된 파일을 제출하고 재생한다

- AC: AC-5
- 유형: 확인 테스트 — T1~T3 이후 통과
- 테스트: e2e — `frontend/e2e/submit.spec.ts`의 `linked file upload plays the submitted YouTube video`
- 수정 파일: 같은 e2e 파일
- 커밋: `test(e2e): verify YouTube-linked file uploads`
- [x] RED — N/A (T1~T3 구현 확인)
- [x] GREEN
- [x] VERIFY
- [x] COMMIT
