# 071 태스크

### T1 추천 목록을 트랙 수명과 함께 저장한다
AC: AC-1
테스트: unit — tests/test_tracklist_service.py::test_suggestions_follow_track_lifetime
수정 파일: src/setlister/db/models.py, src/setlister/tracklist/service.py
커밋: `feat(tracklist): persist ranked song suggestions`
- [x] RED
- [x] GREEN
- [x] VERIFY — 992 passed, 100%
- [x] COMMIT

### T2 로컬 추천 모드에서 최대 세 곡의 순위를 남긴다
AC: AC-2
테스트: unit — tests/test_local_recognition_pipeline.py::test_finalize_saves_unconfirmed_suggestions, tests/test_local_recognition_launcher.py::test_frozen_recommender; 실측 GPU 스모크
수정 파일: scripts/local_recognition.py, src/setlister/ingest/pipeline.py
커밋: `feat(recognition): run local recognition in review mode`
- [x] RED
- [x] GREEN
- [x] VERIFY — 994 passed, 100%, actual CUDA rank
- [x] COMMIT

### T3 소유자의 후보 확정을 기록한다
AC: AC-3
테스트: integration — tests/test_api_track_suggestions.py::test_owner_confirms_once, test_rejects_invalid_access
수정 파일: src/setlister/tracklist/service.py, src/setlister/api/{schemas.py,routers/tracks.py,routers/timeline.py}
파일 예외: 기존 트랙 저장 서비스, 타임라인 직렬화, 소유권 API의 계약 경계를 한 번에 검증한다.
커밋: `feat(api): confirm a stored song suggestion`
- [x] RED
- [x] GREEN
- [x] VERIFY — 996 passed, 100%
- [x] COMMIT

### T4 결과 화면에서 한 후보를 선택해 확정한다
AC: AC-4
테스트: frontend unit — frontend/src/components/track-list.test.tsx의 추천 표시·선택·실패·저장, frontend/src/lib/tracks.test.ts의 새 응답 검증
수정 파일: frontend/src/components/track-list.tsx, frontend/src/lib/tracks.ts
커밋: `feat(ui): confirm a song from the result track list`
- [x] RED
- [x] GREEN
- [x] VERIFY — lint, typecheck, Vitest 100% statements/branches/functions/lines
- [x] COMMIT

### T5 새로고침 이후에도 확정한 곡을 보여 준다
AC: AC-4
테스트: e2e — frontend/e2e/song-suggestions.spec.ts
유형: 확인 테스트 — T4 이후 통과한다.
수정 파일: 없음
커밋: `test(e2e): verify suggestion confirmation on the job page`
- [x] RED — N/A (T4 확인 테스트)
- [x] GREEN
- [x] VERIFY — Chromium, persisted refresh, console, light and 375px dark
- [x] COMMIT

### T6 변경된 재생 범위의 옛 추천을 제거한다
AC: AC-1, AC-3
테스트: integration — tests/test_api_track_suggestions.py::test_timing_change_invalidates_old_suggestions
수정 파일: src/setlister/tracklist/service.py
커밋: `fix(tracklist): invalidate suggestions after a timing edit`
- [x] RED
- [x] GREEN
- [x] VERIFY — 998 passed, 100%, start/end edit and stale UUID
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1, T6 |
| AC-2 | T2 |
| AC-3 | T3, T6 |
| AC-4 | T4, T5 |
