---
id: "142"
title: 대체된 진행 이벤트를 보냄 표시할 때 오류로 보지 않기(#19), 분석 실패를 한 줄 경고로 남기기(#23)
status: Planned
milestone: Post-MVP
domains: [ING]
prd: [FR-07, NFR-10]
depends_on: ["111", "116", "136"]
---

# 142 — 추적 송신 경쟁 상태와 분석 실패 로그

## 배경

### #19 간헐 실패 테스트

- `tests/test_live_tracking_activation.py::test_activated_app_uploads_a_fresh_analysis_end_to_end`가 전체 실행에서 가끔 실패한다(로컬 단독 3번 중 1번, PR #24 CI 백엔드 1번). 로그에는 `WARNING setlister.tracking:sender.py:87 OutboxError`만 남는다.
- 원인(코드 확인): 송신기(`OutboxSender._send_events`, `src/setlister/tracking/sender.py` 172~179줄)가 진행 이벤트를 MLflow로 보낸 뒤 `mark_event_sent`를 부르기 전에, 분석 스레드가 새 진행을 기록하면 `_append`(`src/setlister/tracking/outbox.py` 369줄)가 이전 대기 진행 이벤트를 `superseded`로 바꾼다. 그러면 `_send_event`의 `_pending` 조건이 맞지 않아 `OutboxError("event is not pending")`이 나고, `run_once`는 `STORE_ERROR`로 끝나며 임대(120초)를 쥔 채 남는다.
- 운영에서는 120초 뒤 다시 잡아 보내므로 데이터는 잃지 않지만 업로드가 늦고 경고가 남는다. 테스트는 시계가 멈춰 있어 영원히 다시 잡지 못해 `fake.completed.wait(5)`가 실패한다.
- 기존 동작 중 유지할 것: 이미 `sent`인 이벤트를 다시 보냄 표시하면 `event is not pending`(`tests/test_tracking_outbox.py` 411줄).

### #23 분석 실패 예외 추적

- `process_youtube_job`·`process_upload_job`(`src/setlister/ingest/pipeline.py`)은 실패를 `failed`로 저장·알림·정리한 뒤 예외를 다시 던진다. `run_youtube_job`·`run_upload_job`이 그대로 올리고, `analysis_queue.enqueue`가 Future를 기다리므로 FastAPI `BackgroundTasks` 밖으로 나가 `Exception in ASGI application`과 전체 예외 추적이 로그에 남는다(Dev 작업 5).

## 요구사항

- R1. `TrackingOutbox.mark_event_sent`는 그 이벤트가 그 사이 `superseded`가 됐으면 오류 없이 아무것도 바꾸지 않는다. 그 밖의 "대기 아님"(이미 `sent` 등)은 지금처럼 `OutboxError`.
- R2. 그래서 송신기는 보내는 도중 진행이 새로 기록돼도 `STORE_ERROR` 없이 그 패스를 마치고, 새 진행 이벤트는 다음 패스에서 보낸다.
- R3. `run_youtube_job`·`run_upload_job`은 `process_*`가 던진 예외를 잡아 `WARNING`으로 `Analysis failed for source <id>: <예외 종류 이름>` 한 줄만 남기고 다시 던지지 않는다(예외 추적·메시지 원문 없음). `process_*`의 실패 저장·알림·정리·다시 던지기는 그대로.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 진행 이벤트 1을 잡은 뒤 새 진행이 기록돼 1이 `superseded`, When `mark_event_sent(claim, 1)`, Then 오류 없음, 1은 `superseded` 그대로(`sent_ms` 없음), 새 이벤트는 `pending` | R1 | integration |
| AC-2 | Given 이미 `sent`인 이벤트, When 다시 `mark_event_sent`, Then 지금처럼 `OutboxError("event is not pending")` | R1 | integration |
| AC-3 | Given 가짜 MLflow가 진행 지표 요청을 받는 순간 새 진행을 기록, When `run_once`, Then 결과가 `STORE_ERROR`가 아니고 임대가 풀리며, 다음 `run_once`가 새 진행을 보낸다 | R2 | integration |
| AC-4 | Given `process_youtube_job`·`process_upload_job`이 `RuntimeError`를 던짐, When `run_youtube_job`·`run_upload_job`, Then 예외가 밖으로 나오지 않고 `setlister.ingest.pipeline` WARNING 1개 `Analysis failed for source 7: RuntimeError`, `exc_info` 없음 | R3 | unit |
| AC-5 | 백엔드 전체 테스트 통과, 커버리지 100%. `test_activated_app_uploads_a_fresh_analysis_end_to_end` 단독 20번 통과 | R1~R3 | integration |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음.

## 범위 밖

- `STORE_ERROR` 뒤 임대를 바로 푸는 일반 처리(다른 저장소 오류는 지금처럼 임대 만료를 기다린다).
- 시작 시 복구·녹화 완료 경로(`analyses.submit`을 직접 쓰는 곳)의 로그.

## 미결 사항

없음.

## 검증 기록

spec-verify가 채운다.
