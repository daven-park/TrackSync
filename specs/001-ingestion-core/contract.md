# 001 계약 (구현된 그대로)

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 도메인 규칙은
[ingestion.md](../../docs/contracts/domains/ingestion.md). 이후 스펙이 바꾸는 부분은 "변경 예정"에 적었다.

## `POST /jobs/youtube`
- 인증: 필요
- 요청 `{"url": "https://www.youtube.com/watch?v=…"}`
- 응답 `202` `{"jobId": 12, "status": "queued"}`
- 에러
  | 상태 | 조건 | 본문 |
  |---|---|---|
  | 401 | 세션 없음/만료 | `{"detail": "not authenticated"}` 등 |
  | 413 | 예상 오디오 용량 > 500MB | `{"detail": "video exceeds the free tier size limit"}` |
  | 422 | 본문에 `url` 없음 | pydantic 검증 배열 |
  | 500 | yt-dlp가 정보를 못 가져옴 (잘못된 링크 등) | **변경 예정 → 005에서 422** |
- 동작: `sources` 행 생성(`queued`) → 백그라운드 `run_youtube_job`.

## `POST /jobs/video`
- 인증: 필요
- 요청 `multipart/form-data`, 필드 `file` (파일 하나)
- 응답 `202` `{"jobId": 13, "status": "queued"}`
- 에러
  | 상태 | 조건 | 본문 |
  |---|---|---|
  | 401 | 세션 없음/만료 | |
  | 413 | 수신 중 누적 > 500MB — 부분 파일과 `sources` 행을 지운다 | `{"detail": "upload exceeds the free tier size limit"}` |
  | 422 | `file` 필드 없음 | pydantic 검증 배열 |
- 동작: `data/sources/<id>/upload/<파일명>`에 저장 → 백그라운드 `run_upload_job`. 손상 파일은 처리 중 ffprobe
  실패로 `failed`가 된다(응답은 이미 202).

## `GET /jobs/{jobId}`
- 인증: 필요. 없거나 남의 작업이면 `404 {"detail": "no job with that id"}`
- 응답 `200`
  ```json
  {
    "status": "segmenting",
    "progressText": "분석 중 (2/3)",
    "steps": [
      {"label": "대기열 등록", "done": true},
      {"label": "다운로드", "done": true},
      {"label": "오디오 추출", "done": true},
      {"label": "세그먼트 생성", "done": true}
    ],
    "updatedAt": "2026-10-10T12:34:56Z"
  }
  ```
  진행 문구·단계 규칙은 [ingestion.md](../../docs/contracts/domains/ingestion.md#진행-표현-규칙-화면이-의존).

  > 024에서 갱신: `steps`는 끝난 단계만 `done: true`다 (위 예시의 `segmenting`은 마지막 단계가 `false`). 청크 진행을 구조화한 `progress: {done, total} | null`이 응답에 추가된다.
  > ([024 계약](../024-progress-accuracy/contract.md))

  > 2026-10-11 025에서 갱신: `platform`이 `upload`인 작업의 `steps`는 "다운로드"를 뺀 3개(대기열 등록, 오디오 추출, 세그먼트 생성)다. YouTube·`platform` null은 위 4개 그대로.
  > ([025 계약](../025-cleanup-bundle/contract.md))

## `GET /timeline/{videoId}`
- 인증: 필요. 없거나 남의 영상이면 `404 {"detail": "no video with that id"}`
- 응답 `200`
  ```json
  {
    "segments": [
      {"startTime": 0.0, "endTime": 615.0, "status": "done"},
      {"startTime": 600.0, "endTime": 1215.0, "status": "pending"}
    ],
    "sourceTitle": null,
    "thumbnailUrl": null,
    "durationSeconds": null
  }
  ```
  `segments`는 001 당시 **청크 목록**이었다 (`chunk_index` 순, 상태 포함). _015에서 구간 분류 결과로 바뀌었다 — [015 계약](../015-segment-pipeline/contract.md)._

## 변경 예정

| 스펙 | 변경 |
|---|---|
| 005 | `POST /jobs/youtube`의 yt-dlp 실패 → 422. 타임라인에 `sourceTitle`·`durationSeconds` 채움, `platform`·`sourceUrl` 추가 |
| 012 | 타임라인에 `tracks[]` 추가 |
| 011 | `progressText`의 `segmenting` 문구가 "처리 중" → "분석 중" (상태 문구 한 벌, [011 계약](../011-job-progress/contract.md)). `updatedAt`이 `Z`로 끝난다 (`UtcDateTime`) |
| 015 | 타임라인 `segments[]`가 청크 목록 → **구간 분류 결과**로 바뀐다 (화면은 이 필드의 모양만 검사하고 쓰지는 않는다 — 가드는 015에서 구간 모양으로 바뀐다) |
