# 072 계약 — 비공개 Linux 시연

## 배치와 공개 경로

- 브라우저 기준 URL은 `https://<demo-host>`이다. Caddy 내부 CA를 쓰며 시연 기기에 루트 인증서를 배포한다. 개발 API 기본 URL은 기존과 같다. 프로덕션 Next.js는 빌드 시 `/api`를 API 기본 경로로 넣는다.
- 프록시만 HTTPS를 게시한다. `/api/…`은 백엔드에 접두어를 제거하여 전달하고 백엔드 ASGI `root_path`는 `/api`로 설정한다. 나머지는 Next.js로 전달한다.
- `/api/health`는 `200 {"status":"ok"}`이며 `/api/auth/me`는 미인증 시 `401 {"detail":"not authenticated"}`다. 소유권과 기존 작업 응답 계약은 그대로 적용한다.
- Google 등록 콜백은 `https://<demo-host>/api/auth/google/callback`이다. `SETLISTER_SECURE_COOKIES=1`인 경우 OAuth 상태와 로그인 쿠키는 `Secure`, `HttpOnly`, `SameSite=Lax`이고 로그인 쿠키 경로는 `/`이다. HTTPS에서는 `SETLISTER_SESSION_SECRET`도 32바이트 이상이 필수다. OAuth 세션 비밀과 JWT 비밀은 런타임에서만 전달한다.
- 요청 본문 한도는 501 MiB, 파일 한도는 기존 500 MiB다. 파일 한도 초과 응답은 기존 413 계약을 따른다.

## 이미지와 마운트

- 백엔드는 `uv.lock`의 Linux CPU 의존성과 FFmpeg/ffprobe를 사용한다. 별도 빌드 컨텍스트의 `Cnn14_DecisionLevelMax.pth`, `class_labels_indices.csv`는 제공된 SHA-256과 일치해야 한다. 개발 세션 발급기·테스트·로컬 데이터와 자격 증명은 운영 이미지에서 제외한다.
- Next.js는 Node 22와 `pnpm-lock.yaml`로 빌드하고 프로덕션 모드로 한 인스턴스를 실행한다.
- `/srv/tracksync`는 사전에 준비한 호스트 마운트다. SQLite는 `/srv/tracksync/setlister.db`, 작업 경로는 `/srv/tracksync/sources`, 요청 스풀은 `/srv/tracksync/tmp`이다. 호스트에 소유권과 쓰기 권한을 먼저 준비한다.

## 업로드 복구

- 제목에는 기존의 정제된 파일명을 유지한다. 수신 중 바이트는 `DATA_ROOT/<id>/upload.incoming`에 기록하며 크기 검사를 통과해 닫힌 파일만 같은 파일시스템의 `upload.ready`로 원자적으로 바꾼다. 이 이름은 서버가 정하며 사용자 제목과 무관하다.
- `recover_incomplete_sources(session) -> list[int]`는 `segmenting` 작업의 미완료 청크를 초기화하며, 공개 원본이 있는 미완료 업로드도 재처리 대상에 넣는다.
- `reprocess_sources(session, source_ids, *, processor)`는 청크 기록 전 재시작된 업로드를 `process_upload_job`에 전달한다. 청크가 기록된 행은 기존 경로로 처리한다. 공개 원본이 없는 청크 전 행은 기존처럼 실패 처리하고 디렉터리를 지운다. 과거 버전에서 작성한 원본은 수신 완료 여부를 판정할 수 없으므로 이 경로에서 재사용하지 않는다.
- 202 응답, 413 파일 한도 초과, 401 미인증, 소유권 규칙 및 사용자 직접 확정 흐름은 기존 API 계약을 따른다.
