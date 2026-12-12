---
status: Done
milestone: Post-MVP
domains: [ING, UI]
prd: [FR-02, FR-03, FR-04, FR-05, FR-06, FR-08, NFR-04]
depends_on: [005, 009, 029, 072]
---

# 073 — YouTube 다시보기와 분석 파일 연결

GCP에서 두 공개 YouTube 영상의 서버 정보 조회가 막혔다. 파일 제출과 분석은 검증됐다. 사용자가 이미 보유한 영상 또는 오디오 파일에 YouTube 링크를 연결하면 기존 파일 분석으로 작업을 마치고 결과에서 해당 다시보기를 재생할 수 있다.

## 요구사항

- R1 (FR-02~06, FR-08, NFR-04) 인증된 파일 제출에서 선택적인 YouTube 재생 링크를 함께 받는다. 파일은 기존 업로드 경로로만 분석하고 링크는 결과의 재생 참조로 저장한다.
- R2 (FR-03, FR-05) 파일 탭에서 재생 링크를 추가할 수 있다. YouTube 링크 제출이 422라면 붙여넣은 링크를 파일 탭으로 가져올 수 있다.
- R3 (FR-02, FR-06) 작업 결과에서 연결된 영상을 기존 IFrame으로 재생하고 트랙 시각으로 이동한다.

## 수용 기준

| AC | Given / When / Then | R | 티어 |
| --- | --- | --- | --- |
| AC-1 | 로그인과 파일, 유효 링크 / 제출 / YouTube 조회 없이 202, 파일 경로 예약, 업로드 상태·제목·진행 유지, 정규 URL을 소유자의 타임라인에서 반환 | R1 | integration |
| AC-2 | 파일과 잘못된 링크 / 제출 / 422, 작업 행·파일·분석 예약이 없음 | R1 | integration |
| AC-3 | 링크 없는 기존 파일 또는 비인증 파일 제출 / 제출 / 각각 기존 202 또는 401 규칙 유지 | R1 | integration |
| AC-4 | 파일 탭에서 유효 링크를 함께 선택하거나 기존 링크가 422 / 제출 또는 전환 / multipart에 링크 포함 또는 URL을 유지한 채 파일 탭 이동 | R2 | unit |
| AC-5 | 파일 경로와 원본 URL 또는 링크 없는 파일 결과 / 확인 / 원본 IFrame과 트랙 탐색을 표시하거나 플레이어 공간 없이 결과를 표시 | R3 | unit, e2e |

## 범위

링크는 유효한 영상 주소 형식만 확인한다. 재생 가능 여부는 YouTube의 공개 및 임베드 정책에 따른다. 업로드 파일은 0:00부터 영상과 같은 타임라인이어야 한다. 영상 메타데이터 조회, 자동 다운로드 수리, 오프셋 추정, 모델 변경은 후속 범위다.

## 미결 사항

없음

## 검증 기록

2026-12-02 · `24d313f..47c77ad`

- 백엔드 Ruff, 포맷, mypy 통과. 단위 828개, 통합 194개, 합산 1,022개 및 라인·브랜치 커버리지 100%. 기존 체크포인트를 사용한 E2E 8개 통과.
- 프론트엔드 ESLint, 타입 검사, 프로덕션 빌드 통과. Vitest 232개 및 라인·브랜치·함수·구문 커버리지 100%, Playwright 30개 통과.
- Playwright에서 실제 FastAPI와 Next.js를 사용해 업로드와 타임라인을 확인했다. YouTube IFrame API는 테스트 대체 구현으로 영상 ID 전달과 트랙 시각 이동을 확인했다. 업로드와 결과의 375px 화면, 결과의 라이트·다크 스크린샷을 점검했다. 플레이어 실제 네트워크 응답과 GCP 재배포는 미검증이다.

| AC | 확인한 테스트 | 결과 |
| --- | --- | --- |
| AC-1 | `test_submit_video_with_youtube_playback` | URL 형식 5종, 정규화, 타임라인 및 업로드 진행, 외부 호출 없음 |
| AC-2 | `test_invalid_youtube_playback_creates_no_job` | 잘못된 주소 11종을 거절하고 파일·행을 만들지 않음 |
| AC-3 | 기존 업로드 제목·인증·용량 테스트 | 링크 없는 202, 비인증 401, 용량 초과 413 |
| AC-4 | `carries a failed YouTube link to the file upload`, `reports an invalid linked playback URL` | 링크 전달 및 오류 안내 |
| AC-5 | `shows the video player for a linked upload`, `linked file upload plays the submitted YouTube video` | 업로드 완료, 영상 ID 전달, 0:01 이동 및 재생 |
