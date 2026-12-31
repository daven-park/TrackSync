---
id: "135"
title: 분석 진행 로그 — 앱 로그 설정, 구간 분류 조각별 완료·실패, 곡명 추천 요약
status: Done
milestone: Post-MVP
domains: [ING, REC]
prd: [NFR-10]
depends_on: ["129"]
---

# 135 — 분석 진행 로그

이슈 [#16](https://github.com/daven-park/TrackSync/issues/16). 브랜치 `feature/chunk-progress-logs`(develop `22cb6b8`에서 시작).

## 배경

2026-12-30 Dev 분석(작업 4, 조각 27개)을 구간 분류 중에 확인했을 때 `docker logs tracksync-backend-1`에는 PANNs 모델 로드 두 줄뿐이었다.

- **앱 로그 설정이 없다.** 백엔드는 `uvicorn setlister.api.main:app`으로 뜨고(`deploy/backend.Dockerfile` CMD), uvicorn은 자기 로거만 설정한다.
  `setlister.*` 로거는 처리기가 없어 WARNING 이상만 파이썬 기본 출력(lastResort)으로 나오고 INFO는 버려진다. `api/main.py`의 `logger.info("Added columns: …")`도 서버에서 보이지 않는다.
- **조각 진행이 보이지 않는다.** `ingest/orchestrator.py` `process_chunks`는 SQLite 쓰기 잠금을 피하려고 모든 조각이 끝난 뒤 한꺼번에 `DONE`/`FAILED`를 쓴다(의도된 설계). 그래서 DB 조각 상태로도 중간 진행을 볼 수 없다.
- **조각 실패 원인이 사라진다.** `except Exception:` 뒤 `chunk.status = ChunkStatus.FAILED`만 남기고 예외는 버린다.
- **곡명 추천 단계도 로그가 없다.** 시간·창 수는 MLflow에만 있다(129).

## 요구사항

- R1. 환경값 `SETLISTER_LOG_LEVEL`이 있으면 앱 시작 때 `setlister` 로거에 그 수준과 표준 오류 출력 처리기를 붙인다. 값이 없으면 아무것도 바꾸지 않는다(테스트·로컬 동작 그대로). 백엔드 이미지는 `INFO`로 둔다.
- R2. 구간 분류는 시작 한 줄, 조각이 끝날 때마다(끝난 순서대로) 한 줄, 끝에 요약 한 줄을 남긴다. 실패한 조각은 예외 종류와 스택이 담긴 경고 한 줄을 남긴다.
- R3. 곡명 추천은 SUGGEST일 때 끝에 요약 한 줄(후보·추천·건너뜀 이유별 수, 창 수, 걸린 시간)을 남긴다.
- R4. 로그에는 작업 id·조각 번호·수·시간만 넣는다. 영상 제목·URL·파일 경로·사용자 정보는 넣지 않는다.
- R5. DB 쓰기 시점·저장 결과·진행 바·MLflow 기록은 바꾸지 않는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `SETLISTER_LOG_LEVEL=INFO`, When `configure_logging`, Then `setlister` 로거 수준 INFO·처리기 1개(두 번 불러도 1개). 값 없음 → 로거 그대로. 모르는 값(`LOUD`) → `ValueError` | R1 | unit |
| AC-2 | Given 앱 시작(lifespan), When 환경값 INFO, Then `configure_logging`이 `jwt_secret()` 다음 첫 단계로 불린다 | R1 | integration |
| AC-3 | Given 조각 3개(가운데 하나 예외), When `process_chunks`, Then INFO 시작 1줄·완료 2줄·요약 1줄, WARNING 실패 1줄(`exc_info` 있음), 메시지는 contract 1절 원문 | R2, R4 | unit |
| AC-4 | Given 같은 입력, When `process_chunks`, Then 조각 상태·저장 구간·커밋 시점이 이전과 같다(기존 테스트 통과) | R5 | unit |
| AC-5 | Given SUGGEST·후보 3개(추천 1·빈 결과 1·창 없음 1), When `recognize_candidates`, Then INFO 요약 1줄(contract 2절 원문). OFF면 로그 없음 | R3, R4 | unit |
| AC-6 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R5 | unit |
| AC-7 | Given Dev 릴리스, When 분석 1건, Then `docker logs`에 구간 분류 시작·조각별 완료·요약, 곡명 추천 요약이 보인다 | R1~R3 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음.

## 범위 밖

- 로그를 파일·외부 수집기로 보내기, JSON 로그.
- 진행 바·화면 변경, 조각 상태를 중간에 DB에 쓰기.
- yt-dlp 다운로드 실패 시 API가 500을 내는 문제(`RuntimeError: yt-dlp failed to download: access`가 ASGI 예외로 남음) — 별도 이슈로 다룬다.

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-30~2027-01-01. 커밋 범위: `7e4a84b..2aeebbb`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1·AC-2 | `tests/test_log_setup.py`, `tests/test_log_setup_lifespan.py` | 통과 |
| AC-3·AC-4 | `test_process_chunks_logs_start_each_chunk_and_summary`, `test_process_chunks_logs_nothing_for_no_chunks`, 기존 orchestrator 테스트 | 통과 |
| AC-5 | `test_finalize_logs_one_suggestion_summary_for_all_tracks`, `test_recognize_candidates_logs_no_summary` | 통과 |
| AC-6 | 전체·커버리지 100% | 통과 |
| AC-7 | Dev 작업 7(조각 25개 로그, 요약은 이때 43줄 → T5로 고침)·작업 8(조각 42개 로그·요약 1줄) | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 설계 누락 2건을 고쳤다: 실행기 안에서 Future를 기다리면 테스트용 실행기가 멈춤 → 완료 콜백(T2 재설계), 곡명 추천 요약이 트랙마다 찍힘 → 파이프라인으로 옮김(T5).

