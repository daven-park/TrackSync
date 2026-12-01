# 072 태스크

백엔드 테스트는 임시 작업 루트 및 테스트 DB를 사용한다. 배포 명령은 별도 Compose 프로젝트와 로컬 격리 마운트로 실행한다. 전체 검증은 프로젝트 테스트 파이프라인을 고정 순서로 실행한다.

### T1 용량 검사를 통과한 원본만 원자적으로 공개한다

- AC: AC-4
- 테스트: integration — `tests/test_jobs_video.py::test_submit_video_job_saves_under_the_pipeline_data_root`, `tests/test_jobs_video.py::test_submit_video_job_rejects_oversized_upload_mid_stream`
- 기존 경로 테스트 3개를 `upload.ready` 계약으로 갱신한다. 사용자에게 보이는 제목은 계속 확인한다.
- 수정 파일: `src/setlister/api/routers/jobs.py`, `src/setlister/ingest/pipeline.py`
- 커밋: `fix(ingest): publish complete uploads atomically`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 청크 기록 전에 중단된 완료 업로드를 재개한다

- AC: AC-5
- 테스트: unit — `tests/test_resume.py::test_recovery_retries_published_upload`, `tests/test_resume.py::test_recovery_discards_incoming_upload`
- 수정 파일: `src/setlister/ingest/resume.py`
- 커밋: `fix(ingest): recover published uploads after restart`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 HTTPS 배포에서 OAuth 세션을 보호한다

- AC: AC-1
- 테스트: integration — `tests/test_auth.py::test_https_oauth_uses_external_callback_and_secure_cookies`, `tests/test_auth.py::test_https_oauth_requires_session_secret`
- 수정 파일: `src/setlister/api/main.py`, `src/setlister/api/routers/auth.py`
- 커밋: `fix(auth): secure OAuth cookies for HTTPS deployments`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 잠금 파일에서 운영 Linux 이미지를 빌드한다

- AC: AC-2
- 테스트: e2e — 두 Dockerfile 빌드 및 이미지 내부 바이너리·의존성·개발 세션 발급기 부재 확인. 변조된 클래스 파일을 넣은 빌드 거절 확인.
- 수정 파일: `deploy/backend.Dockerfile`, `deploy/frontend.Dockerfile`, `.dockerignore`, `frontend/next.config.ts` (두 이미지와 공통 빌드 컨텍스트 정책, Next.js standalone 출력 설정)
- 커밋: `build(deploy): package Linux production images`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T5 잠금 파일의 프로덕션 의존성으로 Next.js를 시작한다

- AC: AC-2, AC-3
- 테스트: e2e — Linux 프론트엔드 이미지에서 기본 명령을 띄운 뒤 HTTP `/login`에 요청한다. T4의 산출물이 모듈 누락으로 부팅에 실패하여 추가했다.
- 수정 파일: `deploy/frontend.Dockerfile`, `frontend/next.config.ts`
- 커밋: `fix(deploy): boot Next.js with locked runtime dependencies`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T6 단일 HTTPS 출처에서 서비스를 구동한다

- AC: AC-3
- 테스트: e2e — `docker compose config --quiet`, `caddy validate`, 격리 Compose에서 루트 인증서를 신뢰한 HTTPS `/login`, `/api/health`, `/api/auth/me`, 본문 한계 검사.
- 수정 파일: `deploy/compose.yaml`, `deploy/Caddyfile`
- 커밋: `feat(deploy): serve the private demo over HTTPS`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T7 운영 절차를 격리 스택에서 실행한다

- AC: AC-6, AC-7
- 유형: 확인 테스트 — T1~T6 배포에 대한 종단 확인
- 테스트: e2e — 운영 문서 순서대로 실 PANNs WAV 업로드, 강제 서비스 종료 후 재개, 재시작 후 상태 보존, 격리 경로 백업 복원 및 작업 상태 확인.
- 수정 파일: `deploy/README.md`
- 커밋: `docs(deploy): document private demo operations`
- [x] RED (N/A, T1~T6 확인 테스트)
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T3 |
| AC-2 | T4, T5 |
| AC-3 | T5, T6 |
| AC-4 | T1 |
| AC-5 | T2 |
| AC-6 | T7 |
| AC-7 | T7 |
