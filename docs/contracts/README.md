# 계약 (Contracts)

구현보다 먼저 정하는 약속. 두 단계로 나눈다.

- **도메인 계약** ([domains/](domains/)) — 도메인이 책임지는 개념, 불변식, 상태 전이, 다른 도메인에 제공하는
  내부 인터페이스(포트). 여러 기능이 공유한다.
- **기능 계약** (`specs/<NNN>/contract.md`) — 기능 하나의 외부 약속: REST 요청/응답, 에러, 화면의 상태와
  동작. 해당 도메인 계약을 위반할 수 없다.

계약이 바뀌면 계약 문서를 먼저 고치고(같은 커밋), 그다음 테스트, 그다음 구현 순서로 간다. 구현이 계약과
다르면 둘 중 하나를 고친다 — 어긋난 채로 두지 않는다.

## 도메인 계약

| 도메인 | 문서 | 상태 |
|---|---|---|
| IDN 인증·사용자 | [identity.md](domains/identity.md) | 구현됨 |
| ING 수집 | [ingestion.md](domains/ingestion.md) | YouTube, 파일 업로드, 라이브 녹화, 재시작 복구 구현 |
| TRK 트랙리스트 | [tracklist.md](domains/tracklist.md) | 012·016에서 구현 |
| EXP 내보내기 | [export.md](domains/export.md) | 014에서 구현 |
| SEG 구간 분류 | [segmentation.md](domains/segmentation.md) | 파이프라인 015, PANNs CNN14 018 구현 |
| REC 곡 인식 | [recognition.md](domains/recognition.md) | 로컬 후보 추천 구현, 운영 자동 확정 보류 |

## 기능 계약

| 스펙 | 계약 | 도메인 |
|---|---|---|
| 001 수집 코어 (완료) | [contract.md](../../specs/001-ingestion-core/contract.md) | ING |
| 002 작업 완료 처리 | [contract.md](../../specs/002-job-completion/contract.md) | ING |
| 003 재시작 재처리 | [contract.md](../../specs/003-restart-reprocessing/contract.md) | ING |
| 004 오디오 정리 | [contract.md](../../specs/004-audio-cleanup/contract.md) | ING |
| 005 영상 메타데이터 | [contract.md](../../specs/005-video-metadata/contract.md) | ING |
| 006 앱 셸 | [contract.md](../../specs/006-app-shell/contract.md) | UI, IDN |
| 007 e2e 인증 | [contract.md](../../specs/007-e2e-auth/contract.md) | IDN (테스트) |
| 008 로그인 화면 | [contract.md](../../specs/008-login-page/contract.md) | IDN, UI |
| 009 업로드 화면 | [contract.md](../../specs/009-upload/contract.md) | ING, UI |
| 010 작업 목록 | [contract.md](../../specs/010-job-history/contract.md) | ING, UI |
| 011 진행 상태 화면 | [contract.md](../../specs/011-job-progress/contract.md) | ING, UI |
| 012 트랙 API | [contract.md](../../specs/012-track-api/contract.md) | TRK |
| 071 로컬 곡 추천 및 직접 확정 | [contract.md](../../specs/071-local-song-review/contract.md) | REC, TRK, UI |
| 072 단일 Linux 호스트 비공개 시연 | [contract.md](../../specs/072-private-linux-demo/contract.md) | IDN, ING, SEG, TRK |
| 073 YouTube 다시보기와 분석 파일 연결 | [contract.md](../../specs/073-linked-youtube-upload/contract.md) | ING, UI |
| 074 링크 제출과 파일 업로드 선택 | [contract.md](../../specs/074-exclusive-submission-ui/contract.md) | ING, UI |
| 088 YouTube 링크 접수 검증 | [contract.md](../../specs/088-youtube-intake-hardening/contract.md) | ING |
| 013 트랙 편집 화면 | [contract.md](../../specs/013-track-editor/contract.md) | TRK, UI |
| 014 댓글 내보내기 | [contract.md](../../specs/014-comment-export/contract.md) | EXP, UI |
| 015 구간 파이프라인 | [contract.md](../../specs/015-segment-pipeline/contract.md) | SEG, TRK |
| 016 정정 기록 | [contract.md](../../specs/016-correction-log/contract.md) | TRK |
| 087 실시간 스트림 모니터 | [contract.md](../../specs/087-stream-monitor/contract.md) | ING, SEG, IDN, UI |
| 086 설정 + 최근 내 라이브 | [contract.md](../../specs/086-recent-lives/contract.md) | ING, IDN, UI |
| 085 이메일 가입·로그인 | [contract.md](../../specs/085-email-auth/contract.md) | IDN, UI |
| 084 요금제 & 멤버십 | [contract.md](../../specs/084-pricing-page/contract.md) | IDN, UI |
| 083 공통 셸 보강 | [contract.md](../../specs/083-app-shell-extras/contract.md) | ING, IDN, UI |
| 082 감지 구간 고도화 | [contract.md](../../specs/082-segment-waveform/contract.md) | ING, SEG, UI |
| 081 공유 링크 | [contract.md](../../specs/081-share-link/contract.md) | TRK, IDN, UI |
| 077 홈 보강 | [contract.md](../../specs/077-home-extras/contract.md) | ING, UI |
| 031 로컬 Google 로그인 | [contract.md](../../specs/031-local-google-login/contract.md) | IDN, UI |
| 030 스튜디오 팔레트 | [contract.md](../../specs/030-studio-palette/contract.md) | UI |
| 029 영상 플레이어 재생 동기화 | [contract.md](../../specs/029-video-player-sync/contract.md) | UI |
| 028 썸네일·채널명 | [contract.md](../../specs/028-video-thumbnail-channel/contract.md) | ING, UI |
| 027 챕터 줄 | [contract.md](../../specs/027-chapter-track/contract.md) | TRK, EXP |
| 026 트랙 메모 | [contract.md](../../specs/026-track-note/contract.md) | TRK, EXP |

## REST 엔드포인트 색인

| Method | Path | 상태 | 스펙 |
|---|---|---|---|
| GET | `/health` | 구현됨 | 000 |
| GET | `/auth/google/login` | 구현됨, 031에서 설정 누락·실패를 `/login?error=`로 안내 | 000, 031 |
| GET | `/auth/google/callback` | 구현됨, 031에서 OAuth 실패를 `/login?error=`로 안내 | 000, 031 |
| GET | `/auth/me` | 구현됨, 085에서 `emailVerified` 추가 | 000, 085 |
| POST | `/auth/logout` | 구현됨 | 000 |
| GET | `/songs`, `/songs/{songId}` | 구현됨 | 000 |
| POST | `/jobs/youtube` | 오디오 조회 실패 시 영상 제목을 확인하면 422 응답에 포함 | 001, 005 |
| POST | `/jobs/video` | 구현됨, 005에서 메타데이터 저장 | 001, 005 |
| GET | `/jobs` | 구현됨, 012에서 `trackCount` 추가, 027에서 song만 집계, 028에서 `thumbnailUrl` 추가, 077에서 `limit`·`offset` 추가 | 010, 012, 027, 028, 077 |
| GET | `/jobs/stats` | 구현됨 | 077 |
| GET | `/jobs/{jobId}` | 구현됨, 024에서 `steps` 의미 변경 + `progress` 필드 추가 | 001, 024 |
| GET | `/timeline/{videoId}` | 구현됨, 005·012에서 필드 추가, 015에서 `segments` 의미 변경, 026에서 `note`, 027에서 `kind` 추가, 028에서 `thumbnailUrl` 채움 + `channelName` 추가, 082에서 `loudness` 추가 | 001, 005, 012, 015, 026, 027, 028, 082 |
| POST | `/jobs/{jobId}/tracks` | 구현됨, 026에서 `note`, 027에서 `kind` 추가 | 012, 026, 027 |
| PATCH | `/jobs/{jobId}/tracks/{trackId}` | 구현됨, 026에서 `note`, 027에서 `kind` 추가 | 012, 026, 027 |
| DELETE | `/jobs/{jobId}/tracks/{trackId}` | 구현됨 | 012 |
| GET·POST·DELETE | `/jobs/{jobId}/share` | 구현됨 | 081 |
| GET | `/shared/{token}` | 구현됨 (인증 없음) | 081 |
| GET | `/jobs/usage` | 구현됨 | 083 |
| GET | `/notifications` | 구현됨 | 083 |
| POST | `/notifications/read-all` | 구현됨 | 083 |
| POST | `/inquiries` | 구현됨 (인증 없음) | 084 |
| POST | `/auth/signup` | 구현됨 | 085 |
| GET | `/auth/verify` | 구현됨 | 085 |
| POST | `/auth/verify/resend` | 구현됨 | 085 |
| POST | `/auth/login` | 구현됨 | 085 |
| POST | `/auth/password/forgot` | 구현됨 | 085 |
| POST | `/auth/password/reset` | 구현됨 | 085 |
| GET·PUT | `/settings` | 구현됨 | 086 |
| GET | `/settings/recent-lives` | 구현됨 | 086 |
| POST | `/monitors` | 구현됨 | 087 |
| GET | `/monitors` | 구현됨 | 087 |
| POST | `/monitors/{jobId}/stop` | 구현됨 | 087 |

## 공통 규칙

### REST
- JSON, UTF-8. 외부 계약 필드는 **camelCase** (`jobId`, `startTime`). 예외: 레퍼런스 카탈로그
  `/songs`는 기존 snake_case(`song_id`)를 유지한다 — 화면에서 쓰지 않는 내부용이라 바꾸지 않음.
- 시각은 **초 단위 실수**(`startTime: 874.0`). 화면이 `HH:MM:SS`로 바꾼다.
- 날짜시간은 ISO-8601이고 **항상 UTC 표기**(`2026-10-10T12:34:56Z`)다. 응답 스키마는 `api/schemas.py`의 `UtcDateTime`을 쓴다 — SQLite가 시간대 없는
  값을 돌려줘도 응답에서 `Z`가 붙어야 브라우저가 로컬 시각으로 바꿀 수 있다. 화면은 뷰어의 로컬 시각 `YYYY.MM.DD HH:mm`으로 보여준다 (`lib/format.ts`).
- ID는 정수. `jobId`·`videoId`는 둘 다 `sources.id`.
- 구현: 응답은 `api/schemas.py`의 pydantic 모델을 `response_model=`로 선언 (CONTRIBUTING.md 4.1).

### 상태 코드
| 코드 | 쓰는 경우 |
|---|---|
| 200 | 조회, 수정 성공 |
| 201 | 동기적으로 리소스 생성 (트랙 추가) |
| 202 | 비동기 작업 생성 (`POST /jobs/*`) |
| 204 | 삭제 성공 (본문 없음) |
| 401 | 세션 쿠키 없음/만료/위조, 존재하지 않는 사용자 |
| 403 | 이메일 인증이 필요한 제출 또는 녹화 시작 |
| 404 | 리소스가 없거나 **남의 것** (존재 여부를 숨긴다) |
| 409 | 이메일 중복 가입 또는 진행 중인 녹화와 충돌 |
| 413 | 용량 정책 초과 |
| 422 | 요청 형식·값 검증 실패, 처리할 수 없는 입력(잘못된 YouTube 링크 등) |
| 429 | 이메일 인증 요청 제한, `Retry-After` 헤더로 대기 시간 안내 |
| 502 | 외부 서비스가 이상한 응답을 줌 (Google 프로필 등) |

### 에러 본문
FastAPI 기본 형식을 쓴다.
```json
{"detail": "video exceeds the free tier size limit"}
```
YouTube 오디오 조회에 실패하고 영상 제목을 확인한 경우 422의 `detail`은 `{"code":"audio_unavailable","title":"영상 제목"}`이다. [수집 계약](domains/ingestion.md)을 참고한다.

검증 실패(422, pydantic)는 `detail`이 배열이다. 화면은 `detail`이 문자열일 때만 그대로 보여주고, 배열이면
일반 문구("입력값을 확인해 주세요")를 쓴다.

### 인증
- 세션 쿠키 `setlister_session`: JWT(HS256, `{sub: userId, exp}`), httpOnly, SameSite=Lax. 기본 이메일 로그인은 세션 쿠키와 7일 토큰을 사용한다. Google 로그인과 로그인 유지는 30일이다. [세션 규칙](domains/identity.md#세션-규칙)을 따른다.
- 프론트는 인증이 필요한 요청을 클라이언트 컴포넌트에서 `fetch(url, { credentials: "include" })`로 보낸다.
- API 주소: 프론트 `NEXT_PUBLIC_SETLISTER_API_URL` (기본 `http://localhost:8000`). CORS 허용 출처는
  `http://localhost:3000`.

### 화면
- 색·폰트는 [DESIGN.md 11장](../../DESIGN.md#11-ui-설계)의 토큰만 쓴다.
- 모든 데이터 영역은 **로딩 / 비어 있음 / 에러 / 정상** 4가지 상태를 계약에 적는다.
- 사용자에게 보이는 문구는 한국어.

## 로컬 실험 검수 도구

앱 API와 별도로 loopback8765에서 제공하는 metadata 검수 도구다.
[037](../../specs/037-assisted-exception-review/contract.md)·[038](../../specs/038-review-inline-player/contract.md)·
[039 온라인 곡 검색/추가](../../specs/039-review-song-search/contract.md)의 API·파일 저장 계약을 따른다.
[040 국가 대체·YouTube 음원](../../specs/040-review-youtube-source/contract.md)은 추가 source의 API/metadata 계약이다.
[041 Music 음원 전용](../../specs/041-music-only-review/contract.md)은040 경로의허용범위를Music오디오로좁힌다.
[042 검수 진단/개발 비교](../../specs/042-review-catalog-diagnostics/contract.md)는실험입력/출력계약이며앱API/DB를바꾸지않는다.
앱 DB/ERD를 변경하지 않는다.
[048 블라인드 메타데이터 검색](../../specs/048-review-metadata-search/contract.md)은 loopback 검수의 읽기 전용
`GET /api/catalog-search`와 명시적 곡 ID 선택 계약이다. 검색 제안은 모델 정답/기존 봉인 정정이 아니다.
