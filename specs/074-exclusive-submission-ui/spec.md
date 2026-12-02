---
status: Done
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

2026-12-02 · `5672022..65de0c9`. ESLint, 타입 검사, 프로덕션 빌드가 통과했다. Vitest 231개 및 라인·브랜치·함수·구문 커버리지 100%, Playwright 30개 통과. 이전에 저장하거나 073 API로 접수한 재생 참조도 동작을 확인했다.

| AC | 실제 검증 | 결과 |
| --- | --- | --- |
| AC-1 | `uploads the chosen file`, `uploading a wav file opens its result page` | 파일만 전송하고 작업 결과로 이동 |
| AC-2 | `offers file-only submission after a failed YouTube link`, `shows a busy button while the request is pending` | 처리 중 전환 방지, 오류 후 파일 단독 전송 |
| AC-3 | `submits a YouTube link` | 파일을 이전 탭에서 고른 경우에도 URL만 전송 |

1280px 라이트와 375px 다크에서 파일 입력만 표시되고 가로 넘침이 없음을 확인했다. Orca 로컬 탭에 새 화면을 열었다.
