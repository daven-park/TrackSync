---
status: Done
milestone: Post-MVP
domains: [IDN, ING, SEG, TRK]
prd: [FR-01, FR-03, FR-04, FR-06, FR-07, FR-08, NFR-01, NFR-02, NFR-05, NFR-06, NFR-07]
depends_on: [003, 004, 018, 023, 031, 071]
---

# 072 — 단일 Linux 호스트 비공개 시연 배포

## 배경

개발 서버는 브라우저에서 별도 API 포트로 요청한다. 배포에서는 브라우저와 OAuth가 동일한 HTTPS 출처를 써야 한다. `submit_video_job`은 수신 중인 파일을 최종 경로에 기록하고, `recover_incomplete_sources`는 청크 기록 이전의 작업을 실패시킨다. 서버가 업로드 완료 직후 끊겨도 재처리할 수 있도록 원본을 원자적으로 공개한다.

## 요구사항

- R1 (FR-01, NFR-02) 단일 HTTPS 출처에서 프론트엔드와 API를 제공하고 Google OAuth 콜백 및 두 종류의 세션 쿠키를 보호한다.
- R2 (FR-03, FR-04, FR-06, NFR-06) Linux CPU 이미지에서 잠금 파일과 검증된 PANNs 아티팩트를 사용해 앱 용량 한도까지 수신하고 기존 분석기로 처리한다.
- R3 (FR-03, FR-07, FR-08, NFR-05) 완료된 업로드 원본과 SQLite, 청크를 같은 영속 마운트에 두고 서비스 재시작 후 이어서 처리한다.
- R4 (NFR-01, NFR-07) 비밀 주입, 헬스 체크, 재시작, 백업·복원, 실측 및 중단·복귀 절차를 문서화한다.

## 수용 기준

| AC | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | HTTPS 전용 설정으로 OAuth 시작·콜백·로그아웃을 실행하면 외부 콜백은 `/api/auth/google/callback`이고 상태와 로그인 쿠키는 `Secure`, `HttpOnly`, `SameSite=Lax`다. | R1 | integration |
| AC-2 | 제공한 아티팩트 SHA-256과 의존성 잠금 파일로 Linux 이미지를 빌드하면 FFmpeg/ffprobe, CPU PANNs, 프로덕션 Next.js가 동작한다. 체크섬이 다르면 빌드가 실패한다. 프로덕션 이미지에는 개발 세션 발급기가 없다. | R2 | e2e |
| AC-3 | 격리 마운트에서 Compose를 검증하고 띄우면 HTTPS 프론트와 `/api/health`가 응답하고 같은 출처에서 인증 없는 API는 401이다. 업로드 프록시는 500 MiB 파일과 multipart 헤더를 수용한다. | R1, R2 | e2e |
| AC-4 | 업로드가 용량 검사를 통과할 때만 완료된 원본이 공개된다. 수신 중 중단된 원본은 복구 대상으로 공개되지 않는다. | R3 | integration |
| AC-5 | 업로드가 청크 생성 전에 끊기면 공개된 원본을 다시 처리한다. 미완료 파일은 다음 시작 시 실패 처리 및 삭제한다. 청크가 이미 기록된 경우 기존 재처리 경로를 탄다. | R3 | unit |
| AC-6 | HTTPS를 통해 합성 WAV를 제출하면 `panns@1` 구간이 기록되고 오디오가 정리된다. 처리 중 재시작 후 작업이 끝나며 완료 상태가 서비스 재시작 뒤에도 남는다. | R2, R3 | e2e |
| AC-7 | 운영자는 배포 문서만으로 같은 이미지와 설정으로 백업·복원 검증, 자원 실측, 중단 및 복귀 절차를 수행할 수 있다. | R4 | e2e |

## 범위

단일 호스트, 단일 API, 단일 Next.js와 HTTPS 프록시. 승인된 시연 참가자에게만 접속을 허용한다. 기존 PANNs와 사용자 직접 확정만 사용한다. AWS 리소스 생성, 운영 곡 인식, 021, 모델·임계값 평가, 공개 출시, 스키마 변경은 범위 밖이다.

## 미결 사항

없음

## 검증 기록

2026-12-01 · 구현 범위 `ffbd7d6..4f4bfbf`

- 백엔드 Ruff·포맷·mypy 통과. 단위 828 passed, 통합 177 passed, 전체 1005 passed. 라인 3438/3438, 브랜치 706/706. e2e 8 passed.
- 프론트엔드 ESLint·타입 검사·프로덕션 빌드 통과. Vitest 229 passed, 라인 536/536·브랜치 561/561·함수 178/178·구문 618/618. Playwright 29 passed.

| AC | 실행한 검증 | 결과 |
|---|---|---|
| AC-1 | `test_https_oauth_uses_external_callback_and_secure_cookies`, `test_https_oauth_requires_session_secret`, 격리 Chromium 로그인 연결 | 통과. 상태와 세션 쿠키 및 정확한 HTTPS 콜백을 네트워크 호출 대체로 확인 |
| AC-2 | Linux `docker compose build`, 체크섬 불일치 빌드, 이미지에서 CPU Torch·FFmpeg·ffprobe·Next.js 부팅 확인 | 통과. 개발 세션 발급기와 테스트 런타임 제외 |
| AC-3 | `docker compose config --quiet`, Caddy 검증, 격리 HTTPS `/login`·`/api/health`·`/api/auth/me`, 실제 multipart 경계 | 통과. 500 MiB 수신, 파일 500 MiB+1 바이트와 본문 501 MiB 초과 각각 413 |
| AC-4 | `test_submit_video_job_saves_under_the_pipeline_data_root`, `test_submit_video_job_rejects_oversized_upload_mid_stream` | 통과 |
| AC-5 | `test_recovery_retries_published_upload`, `test_recovery_discards_incoming_upload`, 기존 청크 재처리 테스트 | 통과 |
| AC-6 | 20초·660초 합성 WAV를 HTTPS로 제출, 660초 처리 중 백엔드 SIGKILL, 재시작 후 완료 | 통과. 각각 1개·2개 청크, `panns@1`, 오디오 정리 및 전체 서비스 재시작 후 조회 확인 |
| AC-7 | 쓰기 중지 후 일관 백업, 새 마운트 경로에 복원, SQLite 무결성과 기존 TLS 신뢰·작업 조회 확인 | 통과. [운영 문서](../../deploy/README.md) |

계약과 구현을 대조했다. 스키마 및 기존 API 응답을 유지하며 배포 경로와 쿠키 속성, 업로드 수신·재개를 검증했다. 격리 테스트는 Docker Desktop의 x86-64 Linux 엔진에서 실행했다. 실 Google 자격 증명, EC2/EBS 및 실제 VOD 수집은 시연 환경 확인으로 남았다.
