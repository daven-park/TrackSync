---
id: "005"
title: 영상 메타데이터 + 링크 검증 + 업로드 파일명 안전 처리
status: In Progress
milestone: M1
domains: [ING]
prd: [FR-05, FR-09]
depends_on: ["002"]
---

# 005 영상 메타데이터

## 배경
- 작업 목록(010)과 결과 화면 헤더(011)에 제목·플랫폼·길이가 필요한데 `sources`에 없다.
- `POST /jobs/youtube`는 yt-dlp가 정보를 못 가져오면(잘못된 링크, 비공개 영상) 처리되지 않은 예외로 500을 낸다.
- `POST /jobs/video`는 업로드 파일명을 그대로 저장 경로에 쓴다(`api/routers/jobs.py`). `../../x` 같은 파일명이면
  `data/sources/<id>/upload/` 밖에 쓸 수 있다 — **경로 조작 취약점**.

## 사용자 스토리
- 사용자로서 작업 목록과 결과 화면에서 어떤 영상인지 제목과 길이로 알아보고 싶다.
- 잘못된 링크를 넣었을 때 왜 안 되는지 바로 알고 싶다.

## 요구사항
- R1. `sources`에 `title`, `platform`, `source_url`, `duration_seconds`(모두 nullable)를 둔다.
- R2. YouTube 정보 조회는 한 번의 yt-dlp 호출로 용량 판정과 제목·길이를 함께 돌려준다.
- R3. YouTube 제출 시 제목·길이·`platform=youtube`·`source_url`을 저장한다.
- R4. yt-dlp가 정보를 못 가져오면 422로 거절하고 작업을 만들지 않는다.
- R5. 업로드 제출 시 원래 파일명을 제목으로, `platform=upload`를 저장한다.
- R6. 업로드 저장 경로에는 파일명의 마지막 경로 요소만 쓴다 (빈 이름이면 `upload`).
- R7. 청크 분할 후 `duration_seconds`가 비어 있으면 마지막 청크의 끝 시각으로 채운다.
- R8. `GET /timeline`이 `sourceTitle`, `durationSeconds`를 채우고 `platform`, `sourceUrl`을 추가로 준다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 제목·플랫폼·URL·길이를 넣은 Source, When 저장 후 읽으면, Then 값이 보존되고 안 넣으면 None이다 | R1 | unit |
| AC-2 | Given yt-dlp `--dump-json`이 `title`·`duration`·`filesize`를 줌, When `probe_youtube`, Then 제목·길이·예상 용량·한도 이내 여부를 돌려준다 | R2 | unit |
| AC-3 | Given 정상 링크, When `POST /jobs/youtube`, Then Source에 제목·길이·`youtube`·URL이 저장된다 | R3 | integration |
| AC-4 | Given yt-dlp가 실패하는 링크, When `POST /jobs/youtube`, Then 422 `{"detail": "could not read the YouTube video"}`이고 Source가 없다 | R4 | integration |
| AC-5 | Given `clip.wav` 업로드, When `POST /jobs/video`, Then Source 제목이 `clip.wav`, 플랫폼이 `upload`다 | R5 | integration |
| AC-6 | Given 파일명이 `../../evil.wav`, When 업로드, Then 파일은 `data/sources/<id>/upload/evil.wav`에 저장되고 그 밖에는 아무것도 생기지 않는다 | R6 | integration |
| AC-7 | Given 길이가 없는 업로드 작업, When 청크 분할이 끝나면, Then `duration_seconds` = 마지막 청크 끝 시각 | R7 | unit |
| AC-8 | Given 메타데이터가 있는 Source, When `GET /timeline/{id}`, Then `sourceTitle`·`durationSeconds`·`platform`·`sourceUrl`이 채워진다 | R8 | integration |

## 계약
[contract.md](contract.md).

## 데이터 변경
[erd.md](../../docs/erd.md#sources--구현됨-005) `sources`에 4개 컬럼 추가 (이미 ERD에 반영). 마이그레이션 도구가
없으므로 기존 로컬 `data/setlister.db`는 **지우고 다시 시드**하거나 4개 컬럼을 `ALTER TABLE sources ADD COLUMN`으로
추가해야 한다 (안 하면 서버 시작 시 복구 쿼리가 `no such column`으로 실패한다). 태스크 커밋 메시지는 tasks.md의
"커밋" 줄 그대로 쓰므로 이 안내는 아래 검증 기록에 남긴다.

## 범위 밖
- 썸네일·채널명 (yt-dlp `thumbnail`/`uploader`) — Post-MVP. `thumbnailUrl`은 계속 null.

## 미결 사항
없음.

## 검증 기록
