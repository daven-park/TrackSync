---
status: In Progress
milestone: Post-MVP
domains: [ING]
prd: [FR-02, FR-05]
depends_on: [005, 073, 074]
---

# 075 — YouTube 링크 접수 검증

YouTube 링크 제출은 단일 영상 주소만 받고 메타데이터 조회에 시간 상한을 둔다.

| AC | Given / When / Then | 티어 |
| --- | --- | --- |
| AC-1 | 인증된 사용자가 지원 밖 주소를 제출 / 접수 / 422를 반환하고 수집기 호출과 작업 생성을 생략 | integration |
| AC-2 | 지원하는 링크 형태 / 접수 / 조회·저장·작업 예약 모두 동일한 표준 영상 주소 사용 | integration |
| AC-3 | 메타데이터 조회 시간 초과, 실행 실패 또는 잘못된 응답 / 조회 / 안전한 오류를 반환하고 작업을 만들지 않음 | unit, integration |

## 미결 사항

없음

## 검증 기록

검증 단계에서 작성한다.
