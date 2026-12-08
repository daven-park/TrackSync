---
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-02, FR-05]
depends_on: [005, 073, 074]
---

# 088 — YouTube 링크 접수 검증

YouTube 링크 제출은 단일 영상 주소만 받고 메타데이터 조회에 시간 상한을 둔다.

| AC | Given / When / Then | 티어 |
| --- | --- | --- |
| AC-1 | 인증된 사용자가 지원 밖 주소를 제출 / 접수 / 422를 반환하고 수집기 호출과 작업 생성을 생략 | integration |
| AC-2 | 지원하는 링크 형태 / 접수 / 조회·저장·작업 예약 모두 동일한 표준 영상 주소 사용 | integration |
| AC-3 | 메타데이터 조회 시간 초과, 실행 실패 또는 잘못된 응답 / 조회 / 안전한 오류를 반환하고 작업을 만들지 않음 | unit, integration |

## 미결 사항

없음

## 검증 기록

2026-12-03 · `ecac72b..d672312`. Ruff, 포맷 검사, mypy를 통과했다. 단위 833개와 통합 198개, 라인·브랜치 커버리지 100%, E2E 8개 통과.

| AC | 실제 검증 | 결과 |
| --- | --- | --- |
| AC-1 | `test_submit_youtube_job_rejects_invalid_url_before_probe` | 지원하지 않는 입력 3종에 422 반환. 조회·저장·예약 없음 |
| AC-2 | `test_submit_youtube_job_stores_video_metadata`, `test_submit_youtube_job_schedules_background_processing` | 단축 주소를 표준 주소로 변환해 조회·저장·예약에 사용 |
| AC-3 | `test_probe_youtube_returns_title_duration_and_size_verdict`, `test_probe_youtube_reports_timeout`, `test_probe_youtube_handles_failure_to_start`, `test_probe_youtube_rejects_unreadable_metadata`, `test_submit_youtube_job_timeout_does_not_queue_a_job`, `test_submit_youtube_job_rejects_unreadable_link_with_422` | 30초 상한, 읽기 실패, 422 응답과 작업 미생성 확인 |

접수 API의 202·401·413·422 응답을 확인했다. E2E는 기존 PANNs 체크포인트와 로컬 서버에서 실행했다. 실제 GCP의 YouTube 접근과 Google 로그인은 별도 시연 검증에 남았다.
