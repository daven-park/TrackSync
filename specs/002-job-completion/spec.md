---
id: "002"
title: 작업 완료 처리 (청크 처리 연결 + 끝 상태 결정)
status: In Progress
milestone: M1
domains: [ING]
prd: [FR-06]
depends_on: ["001"]
---

# 002 작업 완료 처리

## 배경
`ingest/pipeline.py`의 `_extract_chunks_and_finish`는 청크를 기록하고 `segmenting`으로 바꾼 뒤 끝난다.
`ingest/orchestrator.py`의 `process_chunks`는 어디서도 호출되지 않아 모든 작업이 `segmenting`에서 멈추고,
화면의 폴링도 끝나지 않는다.

## 사용자 스토리
- 영상을 제출한 사용자로서, 처리가 끝났는지(성공/일부 성공/실패) 알고 싶다. 그래야 결과를 보러 갈 수 있다.

## 요구사항
- R1. 청크 기록 직후 같은 백그라운드 작업 안에서 모든 청크를 처리한다 (YouTube·업로드 공통).
- R2. 처리 결과로 끝 상태를 정한다: 모든 청크 `done` → `done`, 일부 `failed` → `partial`, 모두 `failed` → `failed`.
- R3. 처리기와 실행기는 주입 가능하다 (기본값: 스텁 처리기, `ProcessPoolExecutor`).
- R4. 실제 ffmpeg로 만든 청크와 실제 프로세스 풀로도 `done`까지 간다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 청크 2개로 나뉘는 업로드 작업, When `process_upload_job`이 끝나면, Then 두 청크 모두 처리기가 호출되고 `done`이다 | R1, R3 | unit |
| AC-2 | Given 모든 청크 처리가 성공, When 작업이 끝나면, Then Source는 `done`이다 | R2 | unit |
| AC-3 | Given 청크 2개 중 1개 처리기가 예외, When 작업이 끝나면, Then Source는 `partial`이다 | R2 | unit |
| AC-4 | Given 모든 청크 처리기가 예외, When 작업이 끝나면, Then Source는 `failed`이다 | R2 | unit |
| AC-5 | Given YouTube 작업, When `process_youtube_job`이 끝나면, Then 청크가 처리되고 Source는 `done`이다 | R1 | unit |
| AC-6 | Given ffmpeg로 만든 70초 합성 wav 업로드, When 기본 처리기·기본 실행기로 `process_upload_job`, Then Source는 `done`이고 청크는 모두 `done`이다 | R4 | e2e |

## 계약
[contract.md](contract.md). 도메인: [ingestion.md](../../docs/contracts/domains/ingestion.md).

## 데이터 변경
없음.

## 범위 밖
- 재시작 후 재처리 (003), 오디오 삭제 (004), 실제 분류기 (ML 보류).

## 미결 사항
없음.

## 검증 기록
