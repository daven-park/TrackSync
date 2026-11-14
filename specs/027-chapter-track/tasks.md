# 027 태스크

공통: 순차 TDD, 태스크마다 커밋. backend는 메모리 SQLite·isolated_data_root, frontend fetch는 vi.stubGlobal mock을 기존 경계에서 사용. 실제 yt-dlp 호출 없음.
VERIFY: 변경 파일 테스트 전체 후 backend ruff check → format --check → mypy → unit → integration → pytest -q(100%). frontend lint → typecheck → test(전 항목100%). e2e는 bash에서 사용자 지정 mkdir 잠금 래퍼로 실행(포트 8099/3000/8000), 다른 명령을 잠금 안에서 실행하지 않음.
기존 테스트 변경: T1에서 TrackOut에 kind가 추가되므로 test_tracks_api/test_timeline 딕셔너리에 song 추가. T4에서 Track 필수 kind로 모든 Track 팩토리/JobView 응답 리터럴 갱신, T7에서 ExportTrack 팩토리도 갱신. 동작 기대는 유지.
T10은 확인 테스트(T1~T9 구현)이며 RED N/A를 허용한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1, T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-7 | T4 |
| AC-8 | T5 |
| AC-9 | T6 |
| AC-10 | T7 |
| AC-11 | T8 |
| AC-12 | T9 |
| AC-13 | T10 |

## 태스크

### T1 트랙 생성·조회에 종류를 저장하고 챕터 입력을 검증한다
- AC: AC-1, AC-2
- 테스트: integration — tests/test_tracks_api.py::test_create_track_kind (매개변수), ::test_create_chapter_rejects_invalid_values (매개변수). timeline 왕복도 test_create_track_kind에서 검증.
- 수정 파일: src/setlister/db/models.py, src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py, src/setlister/api/schemas.py (예외: API 왕복 동작 하나에 필요한 4계층)
- 커밋: feat(tracklist): create song and chapter tracks
- [x] RED (4 failed, 5 passed; 잘못된 종류의 기존 검증은 확인 테스트 N/A)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 부분 수정의 종류 전환을 검증하고 정정 스냅샷에 남긴다
- AC: AC-2, AC-3, AC-4, AC-5
- 테스트: integration — tests/test_tracks_api.py::test_patch_track_kind (매개변수), ::test_kind_conversion_records_a_correction. 기존 소유권 테스트 요청에도 kind chapter를 추가하여 401/404 확인; timeline 기존 인증 테스트 재사용(확인 테스트).
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py
- 커밋: feat(tracklist): validate chapter conversions and record their kind
- [x] RED (4 failed, 3 passed; 빈 PATCH/잘못된 kind 기존 검증은 N/A)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 챕터와 겹치는 구간에도 song 후보를 재생성한다
- AC: AC-6
- 테스트: unit — tests/test_tracklist_service.py::test_chapters_do_not_block_song_candidates (두 번 재생성, 보존/종류 확인).
- 수정 파일: src/setlister/tracklist/service.py
- 커밋: feat(tracklist): keep chapters out of song candidate generation
- [x] RED (1 failed: 챕터와 겹친 노래 후보가 누락됨)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 프론트 트랙 종류를 검증한다
- AC: AC-7
- 테스트: unit — frontend/src/lib/tracks.test.ts, narrows track kinds. 기존 Track 리터럴/가드 입력을 song으로 갱신.
- 수정 파일: frontend/src/lib/tracks.ts
- 커밋: feat(web): validate track kinds
- [x] RED (1 failed: 알 수 없는 kind를 통과시킴)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 챕터 추가 모드에서 아티스트 없이 생성한다
- AC: AC-8
- 테스트: unit — frontend/src/components/track-form.test.tsx, adds a chapter without an artist; keeps chapter input on failure and disables mode changes while saving.
- 수정 파일: frontend/src/components/track-form.tsx (Playwright 헬퍼의 기존 추가 버튼 조회는 exact:true로 갱신하여 새 모드 버튼과 구분)
- 커밋: feat(web): add a chapter creation mode
- [x] RED (2 failed: 챕터 추가 버튼 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 챕터 행에 마이크 표시와 전용 제목 편집을 제공한다
- AC: AC-9
- 테스트: unit — frontend/src/components/track-list.test.tsx, renders and edits a chapter without an artist; deletes a chapter.
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(web): distinguish chapter rows in the editor
- [x] RED (2 failed: 마이크 표시 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 댓글에 챕터를 시간순 마이크 줄로 내보낸다
- AC: AC-10
- 테스트: unit — frontend/src/lib/export.test.ts, exports chapters alongside songs. 기존 ExportTrack 리터럴에 kind song 추가. CSV 그대로 확인.
- 수정 파일: frontend/src/lib/export.ts
- 커밋: feat(web): export chapter comment lines
- [x] RED (1 failed: 챕터 줄에 마이크 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 챕터를 결과 헤더의 곡 수와 가창시간에서 제외한다
- AC: AC-11
- 테스트: unit — frontend/src/lib/tracks.test.ts, excludes chapters from singing time; frontend/src/components/job-view.test.tsx, excludes chapters from the song count.
- 수정 파일: frontend/src/lib/tracks.ts, frontend/src/components/job-view.tsx
- 커밋: feat(web): exclude chapters from song statistics
- [x] RED (2 failed: 챕터를 곡 수와 가창시간에 더함)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 최근 작업의 곡 수에서 챕터를 제외한다
- AC: AC-12
- 테스트: integration — tests/test_job_list.py::test_job_track_count_excludes_chapters.
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): count only song tracks in job summaries
- [x] RED (1 failed: 최근 작업이 챕터도 곡 수에 포함)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 실제 서버에서 챕터를 편집하고 댓글로 복사한다
- AC: AC-13
- 테스트: e2e — frontend/e2e/manual-tracklist.spec.ts, copies and edits a chapter alongside songs.
- 수정 파일: frontend/e2e/manual-tracklist.spec.ts
- 커밋: test(e2e): edit and copy chapter tracks
- [x] RED (N/A 확인 테스트: T1~T9 구현, 실제 서버 첫 실행 3 passed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
