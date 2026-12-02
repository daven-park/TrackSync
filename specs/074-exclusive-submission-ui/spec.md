---
status: In Progress
milestone: Post-MVP
domains: [ING, UI]
prd: [FR-02, FR-03, FR-05]
depends_on: [009, 073]
---

# 074 — 링크 제출과 파일 업로드 선택

한 번에 YouTube 주소 또는 파일 하나만 준비하면 분석을 시작한다. 073의 파일 탭 재생 링크 입력을 제거한다. 저장된 재생 참조와 API 계약은 유지한다.

| AC | Given / When / Then | 티어 |
| --- | --- | --- |
| AC-1 | 파일 탭과 파일 / 분석 시작 / 파일만 multipart 전송, 링크 입력 없음 | unit, e2e |
| AC-2 | YouTube 링크 요청 / 처리 중 및 422 뒤 파일로 전환 / 처리 중에는 탭 전환을 막고, 오류 이후 파일 하나를 제출할 수 있다 | unit |
| AC-3 | 유효한 YouTube 링크만 준비 / 분석 시작 / 기존 JSON 제출 유지 | unit |

## 미결 사항

없음

## 검증 기록

검증 단계에서 작성한다.
