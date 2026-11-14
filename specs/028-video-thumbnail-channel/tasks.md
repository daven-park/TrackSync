# 028 태스크

공통
- yt-dlp는 `subprocess.run`을 patch한다(`tests/test_size_check.py`), 라우터 테스트는
  `setlister.api.routers.jobs.probe_youtube`를 patch한다(`tests/test_jobs_youtube.py`) — 005와 같은 경계.
- `YoutubeProbe`는 `ConfigDict(frozen=True)`의 pydantic `BaseModel`이다. 028의 새 필드 2개에는 `None` 기본값을
  두었다(T2). `tests/test_jobs_youtube.py`의 `_probe()` 헬퍼에는 T3에서 명시적인 fixture 값을 추가한다.
- `ResultHeader`(`frontend/src/components/result-header.tsx`)의 `Props`도 전부 필수이고 빌더 헬퍼가 없다 — T9에서
  `thumbnailUrl`·`channelName`을 추가하면 `result-header.test.tsx`의 모든 `<ResultHeader .../>` 호출부에 그 두
  prop을 더해야 한다(아래 "기존 테스트 변경"). `job-view.test.tsx`의 `timelineBody()`는 overrides 패턴이라
  기본값만 추가하면 되고 호출부는 그대로 둔다.
- 프론트 커밋 전: `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`를 붙인다(Node 22 필요, sdd 스킬 "환경" 절).

기존 테스트 변경
- T2: `tests/test_size_check.py::test_probe_youtube_returns_title_duration_and_size_verdict`의 `YoutubeProbe(...)`
  동등 비교에 `thumbnail_url=None`·`channel_name=None`을 추가한다(계약과 다르게 구현: 새 필드 2개는 `= None`
  기본값을 둔다 — 안 그러면 `_probe()` 헬퍼를 쓰는 테스트 4개가 T2 커밋에서 바로 깨진다. contract.md도 이 기본값을
  반영하도록 고쳤다).
- T3: `tests/test_jobs_youtube.py`의 `_probe()` 헬퍼에 `thumbnail_url`·`channel_name` 기본값을 추가한다. 이 헬퍼를
  쓰는 기존 테스트 전부(오버사이즈 거절·202 생성·배경 처리 예약 등)는 수정 없이 다시 통과한다.
- T5: `tests/test_job_list.py::test_list_jobs_returns_my_jobs_newest_first`의 `body["jobs"][0]` 전체 비교 딕셔너리에
  `"thumbnailUrl": None`을 추가한다(새 필드가 응답에 나타나므로 전체 비교가 그 키 없이는 깨진다).
- T6: `tests/test_timeline.py::test_get_timeline_includes_video_metadata`의 응답 전체 비교 딕셔너리에
  `"channelName": None`을 추가한다(같은 이유). 이 테스트의 Source엔 `thumbnail_url`·`channel_name`을 안 넣으므로
  AC-9(005 이전 작업은 둘 다 null)도 이 테스트가 같이 덮는다.
- T9: `frontend/src/components/result-header.test.tsx`의 기존 `<ResultHeader .../>` 호출부 전체에
  `thumbnailUrl={null} channelName={null}`을 추가한다(새 필수 prop).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T4 |
| AC-7 | T5 |
| AC-8 | T6 |
| AC-9 | T6, T11 (005 이전 작업 확인 테스트) |
| AC-10 | T8 |
| AC-11 | T8 |
| AC-12 | T9, T12 |
| AC-13 | T9 |
| AC-14 | T9 |
| AC-15 | T10, T12 |

## 태스크

### T1 Source가 썸네일 URL과 채널명을 저장한다
- AC: AC-1
- 테스트: unit — tests/test_ingestion_models.py::test_source_record_persists_thumbnail_and_channel_name
  (005의 `test_source_record_persists_video_metadata`와 같은 모양 — 값을 넣은 Source와 안 넣은 Source를
  저장·재조회해서 비교)
- 수정 파일: src/setlister/db/models.py
- 커밋: feat(db): add thumbnail_url and channel_name to sources
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 YouTube 정보 조회가 썸네일 URL과 채널명을 함께 돌려준다
- AC: AC-2, AC-3, AC-4
- 테스트: unit —
  tests/test_size_check.py::test_probe_youtube_returns_thumbnail_and_channel_name (AC-2, `thumbnail`·`uploader` 있음),
  ::test_probe_youtube_falls_back_to_channel_when_uploader_missing (AC-3, `uploader` 없고 `channel`만 있음),
  ::test_probe_youtube_leaves_thumbnail_and_channel_name_none_when_missing (AC-4, 둘 다 없음)
  (기존 ::test_probe_youtube_returns_title_duration_and_size_verdict는 위 "기존 테스트 변경"대로 고친다)
- 수정 파일: src/setlister/ingest/size_check.py
- 커밋: feat(ingest): read thumbnail and channel name from the yt-dlp probe
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 YouTube 제출이 썸네일 URL과 채널명을 Source에 저장한다
- AC: AC-5
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_stores_video_metadata
  (기존 테스트에 `source.thumbnail_url`·`source.channel_name` 단언 2개를 추가. `_probe()` 헬퍼 변경은 위
  "기존 테스트 변경" — T3의 RED는 이 헬퍼를 먼저 고친 뒤에야 의미가 있다)
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store thumbnail and channel name from a youtube submission
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 업로드 작업은 썸네일·채널명이 null로 남는다
- AC: AC-6
- 유형: 확인 테스트 — T1 이후 이미 통과한다(`SourceRecord`의 두 컬럼이 기본값 `None`이고 업로드 라우트는 그 필드를
  채우지 않으므로 T1만으로 충분, 새 프로덕션 코드 없음). 그래도 그 사실을 고정하는 테스트를 커밋한다.
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_stores_filename_as_title
  (기존 테스트에 `source.thumbnail_url is None`·`source.channel_name is None` 단언 2개를 추가)
- 수정 파일: 없음(테스트만)
- 커밋: test(api): confirm an uploaded job has no thumbnail or channel name
- [x] RED(N/A, T1 이후 이미 GREEN)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 `GET /jobs`의 각 행에 `thumbnailUrl`이 보인다
- AC: AC-7
- 테스트: integration — tests/test_job_list.py::test_list_jobs_includes_thumbnail_url
  (005의 `test_get_timeline_includes_video_metadata`와 같은 모양 — 썸네일이 있는 작업과 없는 작업을 하나씩 넣고
  각 행의 `thumbnailUrl`이 그 값·null인지 확인)
  (기존 ::test_list_jobs_returns_my_jobs_newest_first는 위 "기존 테스트 변경"대로 고친다)
- 수정 파일: src/setlister/api/schemas.py (`JobSummaryOut.thumbnail_url`), src/setlister/api/routers/jobs.py
  (`list_jobs`가 `source.thumbnail_url`을 넘긴다)
- 커밋: feat(api): include thumbnailUrl in GET /jobs rows
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 `GET /timeline/{id}`가 썸네일 URL을 채우고 채널명을 돌려준다
- AC: AC-8, AC-9
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_thumbnail_and_channel_name
  (AC-8, 썸네일·채널명이 있는 Source)
  (기존 ::test_get_timeline_includes_video_metadata는 위 "기존 테스트 변경"대로 고친다 — 그 테스트의 Source는
  썸네일·채널명을 안 넣으므로 이 변경 하나로 AC-9도 함께 확인된다)
- 수정 파일: src/setlister/api/schemas.py (`TimelineOut.channel_name`), src/setlister/api/routers/timeline.py
  (`get_timeline`이 `source.thumbnail_url`·`source.channel_name`을 넘긴다)
- 커밋: feat(api): fill thumbnailUrl and add channelName in GET /timeline
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 공유 `Thumbnail` 컴포넌트와 https 신뢰 경계
- AC: — (선행 구현: AC-10·11·12·13·14가 함께 쓰는 컴포넌트, `platform-badge.tsx`처럼 전용 테스트 파일을 둔다 —
  028 계약의 D7·D8·R8·R9)
- 테스트: frontend/src/components/thumbnail.test.tsx (새 파일) —
  "renders an https url as a fixed-size img" / "renders a placeholder box for a null url" /
  "renders a placeholder box for a non-https url" (`http://`, `javascript:`, 빈 문자열을 각각 확인)
- 수정 파일: frontend/src/components/thumbnail.tsx (새 파일 — `Thumbnail` 컴포넌트, `isHttpsUrl` 가드)
- 커밋: feat(ui): add a shared Thumbnail component with an https-only trust boundary
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 작업 목록 행이 썸네일을 보인다
- AC: AC-10, AC-11
- 테스트: frontend/src/components/job-list.test.tsx — "shows a thumbnail image or a placeholder box per row"
  (썸네일이 있는 행은 `<img>`, null인 행과 `http://`(비 https) 값을 가진 행은 둘 다 placeholder — AC-10·AC-11을
  한 테스트의 세 가지 경우로 덮는다)
- 수정 파일: frontend/src/components/job-list.tsx (`JobSummary` 타입·`isJobSummary` 가드에 `thumbnailUrl` 추가,
  행 마크업 앞에 `<Thumbnail>` 호출)
- 커밋: feat(ui): show a thumbnail at the left of each job-list row
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 결과 헤더가 썸네일과 채널명을 보인다
- AC: AC-12, AC-13, AC-14
- 테스트: frontend/src/components/result-header.test.tsx —
  "shows a thumbnail and channel name near the title"(AC-12, https 값 둘 다 있음),
  "hides the thumbnail and channel name when absent"(AC-13, 둘 다 null — placeholder 없이 요소 자체가 없음),
  "hides the thumbnail for a non-https url"(AC-14, `http://...`)
- 수정 파일: frontend/src/components/result-header.tsx (`Props`에 `thumbnailUrl`·`channelName` 추가 + 렌더),
  frontend/src/components/job-view.tsx (`Timeline` 타입·`isTimeline` 가드에 두 필드 추가, `<ResultHeader>` 호출에
  전달)
- 커밋: feat(ui): show the result header's thumbnail and channel name
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 실제 작업을 끝까지 돌려도 콘솔 에러 없이 결과 화면이 보인다
- AC: AC-15
- 유형: 확인 테스트 — T1~T9 이후 통과한다(업로드 작업이라 썸네일·채널명이 null인 e2e 픽스처가 그대로
  placeholder/숨김 경로를 탄다). 새 프로덕션 코드 없음.
- 테스트: frontend/e2e/job-progress.spec.ts::"follows a submitted job until it finishes" (기존 테스트에 콘솔
  `error`·`pageerror` 리스너를 테스트 시작부터 달고, 끝에서 빈 배열인지 확인하는 단언을 추가)
- 수정 파일: 없음(e2e 테스트만)
- 커밋: test(e2e): confirm the result screen stays console-clean with no thumbnail
- [x] RED(N/A, T1~T9 이후 이미 GREEN)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT


### T11 fix: 005 이전 작업의 썸네일·채널명 null 응답을 직접 검증한다
- AC: AC-9
- 유형: 확인 테스트 — T1·T6 이후 이미 통과한다. T6의 기존 fixture는 `platform="youtube"`라서 AC-9의
  `platform=null` 전제를 직접 검증하지 않았다. 정확한 이전 작업 fixture를 추가한다(프로덕션 코드 변경 없음).
- 테스트: integration — tests/test_timeline.py::test_get_timeline_leaves_pre_metadata_job_thumbnail_and_channel_null
- 수정 파일: 없음(테스트만)
- 커밋: test(api): confirm pre-metadata jobs have no thumbnail or channel
- [x] RED(N/A, T1·T6 이후 이미 GREEN)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT


### T12 fix: 결과 헤더 썸네일이 반응형 화면에서도 고정 크기를 유지한다
- AC: AC-12, AC-15 (R8, D7의 고정 크기 및 화면 확인에서 발견한 회귀)
- 테스트: e2e — frontend/e2e/thumbnail.spec.ts::"keeps the result thumbnail fixed-size at 1280px" /
  "keeps the result thumbnail fixed-size at 375px". 실제 업로드 완료 후 타임라인 메타데이터·HTTPS 이미지 응답만
  mock하고 실제 렌더 크기 120×68px, 375px에서 제목 위 배치, 채널명, 콘솔 오류 없음을 확인한다.
- 수정 파일: frontend/src/components/thumbnail.tsx, frontend/src/components/result-header.tsx
- 커밋: fix(ui): keep thumbnails fixed-size across responsive headers
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
