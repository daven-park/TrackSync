---
id: "004"
title: 처리 후 오디오 정리
status: Done
milestone: M1
domains: [ING]
prd: [FR-08]
depends_on: ["002", "003"]
---

# 004 처리 후 오디오 정리

## 배경
원본 오디오와 청크 wav가 `data/sources/<id>/`에 계속 쌓인다. 오디오를 보관하지 않는다는 원칙(PRD NFR-04,
DESIGN.md 9장)과 디스크 사용 모두 문제다.

## 사용자 스토리
- 영상을 맡긴 사용자로서, 내 영상 오디오가 처리 후 서버에 남지 않길 원한다.

## 요구사항
- R1. 작업이 `done`/`partial`로 끝나면 `data/sources/<id>/`를 지운다.
- R2. 처리 중 예외로 `failed`가 되어도 지운다 (다운로드 실패, 손상 파일, 모든 청크 실패).
- R3. 시작 시 복구가 `failed`로 끝낸 작업(003 R3)도 지운다.
- R4. 디렉터리가 이미 없으면 아무 일도 하지 않고 작업 상태를 바꾸지 않는다.
- R5. 처리 도중(끝 상태 전)에는 지우지 않는다 — 재처리(003)에 필요하다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 업로드 작업이 `done`(또는 `partial`)으로 끝남, Then 작업 디렉터리가 없다 (두 경우 parametrize) | R1 | unit |
| AC-2 | Given 손상된 업로드 파일로 `failed`, Then 작업 디렉터리가 없고 예외는 그대로 전파된다 | R2 | unit |
| AC-3 | Given YouTube 다운로드가 영구 실패로 `failed`, Then 작업 디렉터리가 없다 | R2 | unit |
| AC-4 | Given 청크 전 단계에서 멈춘 작업, When 시작 시 복구로 `failed`, Then 작업 디렉터리가 없다 | R3 | unit |
| AC-5 | Given 작업 디렉터리가 없음, When 끝 상태 처리, Then 오류 없이 상태가 정해진다 | R4 | unit |
| AC-6 | Given `segmenting` 작업, When 시작 시 복구, Then 그 작업 디렉터리는 남아 있다 (재처리가 청크 파일을 써야 함) | R5 | unit |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음. `chunks.audio_path` 값은 남지만 파일은 없다 ([erd.md](../../docs/erd.md#chunks--구현됨)).

## 범위 밖
- 오래된 작업 디렉터리 일괄 청소(크론) — Post-MVP

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-10
- 커밋 범위: `0ff998e..1e27b90` (스펙·태스크 갱신 `39f278b`, `f32db38` + 태스크 T1~T5)
- 백엔드 test-pipeline (고정 7단계 전부 통과)
  - ruff check / ruff format --check / mypy: 통과 (35 source files)
  - unit `97 passed`, integration `36 passed`, 커버리지 게이트 `133 passed` — 라인·브랜치 100.00%
    (`ingest/pipeline.py` 72 stmts·6 branches, `ingest/resume.py` 40 stmts·10 branches 0 miss)
  - e2e `3 passed` (실제 ffmpeg·프로세스 풀로 `done`까지 가는 작업 포함 — 이제 끝나면 디렉터리도 지워짐)
- 수용 기준

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | test_upload_pipeline.py::test_process_upload_job_removes_source_dir_when_finished (done / partial 2건) | 통과 |
  | AC-2 | test_upload_pipeline.py::test_process_upload_job_removes_source_dir_after_failure | 통과 |
  | AC-3 | test_youtube_pipeline.py::test_process_youtube_job_removes_source_dir_after_failure | 통과 |
  | AC-4 | test_resume.py::test_recover_incomplete_sources_removes_dirs_of_failed_jobs | 통과 |
  | AC-5 | test_upload_pipeline.py::test_finalize_source_tolerates_missing_source_dir (확인 테스트) | 통과 |
  | AC-6 | test_resume.py::test_recover_incomplete_sources_removes_dirs_of_failed_jobs (`segmenting` 디렉터리 유지) | 통과 |
- 계약 대조: `remove_source_dir(source_id: int) -> None`(없으면 무시, 그 밖의 오류는 전파), 호출 지점 —
  `finalize_source` 끝, `process_youtube_job`/`process_upload_job`의 `except`에서 `raise` 전,
  `recover_incomplete_sources` 커밋 후 — contract.md와 일치. 도메인 계약 `ingestion.md` 포트 목록에 추가.
- 화면 확인: 해당 없음 (UI 도메인 없는 스펙).
- 구현 중 정리: 정리 코드가 들어가면 기존 테스트도 `DATA_ROOT/<id>`를 지우게 되고 in-memory 작업 id가 실제
  `data/sources/<id>`와 겹치므로, 파이프라인·복구 테스트 4개 파일에 `DATA_ROOT` 격리 fixture를 넣음.
  AC-5 확인 테스트는 `suppress`를 빼면 `FileNotFoundError`로 실패함을 직접 확인함.
