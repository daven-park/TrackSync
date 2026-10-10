---
id: "003"
title: 재시작 재처리
status: Done
milestone: M1
domains: [ING]
prd: [FR-07]
depends_on: ["002"]
---

# 003 재시작 재처리

## 배경
`ingest/resume.py`의 `recover_incomplete_sources`는 멈춘 청크를 `pending`으로 되돌리기만 하고 다시 처리하지
않는다. 서버가 처리 도중 재시작되면 그 작업은 영원히 `segmenting`에 머문다. 청크가 생기기 전 단계
(`queued`/`downloading`/`extracting_audio`)에서 멈춘 작업도 이어갈 방법이 없어 영원히 진행 중으로 보인다.

## 사용자 스토리
- 영상을 제출한 사용자로서, 서버가 재시작돼도 내 작업이 끝까지 처리되거나 실패로 명확히 끝나길 원한다.

## 요구사항
- R1. 앱 시작 시 `segmenting` 작업의 `done`이 아닌 청크를 다시 처리하고, 이미 `done`인 청크는 건너뛴다.
- R2. 재처리가 끝나면 002의 `finalize_source`로 끝 상태를 정한다.
- R3. 청크가 생기기 전 단계에서 멈춘 작업은 이어갈 입력이 보장되지 않으므로 `failed`로 끝낸다.
- R4. 재처리는 백그라운드 스레드에서 돌고, 앱은 재처리를 기다리지 않고 요청을 받는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `segmenting` 작업에 `done` 청크 1개와 `pending` 청크 1개, When 재처리, Then 처리기는 `pending` 청크에만 한 번 호출되고 그 청크가 `done`이 된다 | R1 | unit |
| AC-2 | Given AC-1 상황, When 재처리가 끝나면, Then Source는 `done`이다 (처리기 실패 시 `partial`) | R2 | unit |
| AC-3 | Given 청크 없이 `downloading`에서 멈춘 작업, When 시작 시 복구, Then Source는 `failed`다 | R3 | unit |
| AC-4 | Given 재처리가 오래 걸리는 상황(처리기가 이벤트를 기다림), When 앱이 시작되면, Then 재처리가 끝나기 전에 `/health`가 200을 준다 | R4 | integration |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 청크 전 단계 작업의 자동 재다운로드 (원본 URL 저장은 005에 생기지만 재시도 정책은 Post-MVP)
- 청크별 최대 시도 횟수 (`attempt_count` 활용) — Post-MVP

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-10
- 커밋 범위: `c41615b..69c25c5` (계약 갱신 `d613c6e` + 태스크 T1~T4)
- 백엔드 test-pipeline (고정 7단계 전부 통과)
  - ruff check / ruff format --check / mypy: 통과 (35 source files)
  - unit `91 passed`, integration `36 passed`, 커버리지 게이트 `127 passed` — 라인·브랜치 100.00%
    (`ingest/resume.py` 36 stmts·8 branches 0 miss)
  - e2e `3 passed` (재시작 동작이 바뀐 실제 서버 기동 포함)
- 수용 기준

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | test_resume.py::test_reprocess_sources_processes_only_unfinished_chunks | 통과 |
  | AC-2 | test_resume.py::test_reprocess_sources_finalizes_source_status (done / partial 2건) | 통과 |
  | AC-3 | test_resume.py::test_recover_incomplete_sources_fails_jobs_stuck_before_chunking | 통과 |
  | AC-4 | test_startup_recovery.py::test_startup_does_not_wait_for_reprocessing | 통과 (integration) |
- 계약 대조: `recover_incomplete_sources -> list[int]`, `reprocess_sources`(모듈 설정 `pipeline.CHUNK_EXECUTOR_FACTORY` 사용),
  `recover_on_startup -> threading.Thread`(데몬 스레드, 자기 세션), lifespan은 호출만 — contract.md와 일치.
  도메인 계약 `ingestion.md`의 상태도에 `queued → failed`(재시작 시 청크 전 중단)와 복구 포트 시그니처를 반영.
- 화면 확인: 해당 없음 (UI 도메인 없는 스펙).
- 구현 중 정리: 존재할 수 없는 "작업 없음" 분기를 넣지 않고 `session.get_one` 사용. 기존 시작 복구 테스트는 스레드가
  돌기 전에 읽어 우연히 통과하던 것을 `join()` 후 최종 상태를 확인하도록 고침 (경합 제거).
