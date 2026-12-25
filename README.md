# setlister (서비스명 TrackSync)

노래방송 라이브 다시보기 영상에서 어느 시점에 어떤 곡을 불렀는지 찾아, 유튜브 댓글에 바로 붙여넣을
수 있는 타임스탬프 목록으로 내보내는 프로젝트. 설계는 [DESIGN.md](DESIGN.md), 할 일과 진행 상황은
[specs/](specs/README.md), 요구사항·데이터·계약은 [docs/](docs/prd.md)
([PRD](docs/prd.md), [ERD](docs/erd.md), [계약](docs/contracts/README.md)), 개발 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md).
기능 작업은 SDD 흐름(스펙 정의 → 태스크 → 구현 → 검증)으로 하며 `sdd` 스킬이 단계를 이어서 실행한다.
실험 재현, Dev MLflow 접속, 서비스 정확도 검증 절차는 [실험 기록 문서](docs/experiments.md)를 따른다.

## 현재 상태

- **배포** — [GCP 릴리스](deploy/README.md#gcp-릴리스와-메일-설정)는 Dev와 운영에 SMTP를 적용한다. Dev에서 Google 로그인과 메일 발송을 확인했다. 새 릴리스 배포 전에는 대상 환경의 GitHub 설정을 확인한다.
- **분석 기록** — Dev는 MLflow 컨테이너에 분석 결과를 보내고 SQLite와 결과 파일을 상태 디스크에 보관한다. [평가 스크립트 연결 방법](docs/experiments.md#dev-mlflow-접속)을 참고한다. 운영과 기본 로컬 실행에서는 실시간 기록이 꺼져 있다.

- **수집 파이프라인(M1, 완료)**: YouTube URL/파일 제출 → 용량 확인 → 오디오 다운로드(일시적 실패
  재시도) → ffmpeg 청크 분할(겹침 포함) → 청크 상태 추적·재시작 복구, 작업 상태/타임라인 API.
  청크 처리·완료 상태·오디오 정리까지 연결되어 있다(001~005).
- **화면(M2, 완료)**: 와이어프레임([docs/design/](docs/design/))을 기반으로 업로드 → 결과 → 수동
  트랙리스트 → 댓글 복사까지 구현되어 있다. 028은 작업 목록 썸네일과 결과 헤더 썸네일·채널명을 추가한다.
- **구간 분류(M3, 018)**: 청크마다 PANNs CNN14(CPU)가 1초 단위로 노래/토크를 가르고, 노래 구간이 곡명 없는 트랙 후보로
  잡힌다(015 파이프라인). 체크포인트가 필요하다(아래 "분류기 준비"). 분류기 선택·확정값은 [DESIGN.md 3장](DESIGN.md).
- **곡 인식 골격(Phase 0)**: 커버곡 임베딩 → 벡터 인덱스 → 최근접 검색 메커니즘과 실오디오 chroma
  베이스라인. 실제 노래 구간에 연결하는 건 M3~M4.

### 구성

**수집** (`src/setlister/ingest/`)

- `size_check.py` — yt-dlp `--dump-json`으로 다운로드 전 예상 용량·영상 메타데이터(썸네일·채널명 포함) 확인
- `youtube.py` — yt-dlp 오디오 다운로드, 일시적/영구적 실패 분류
- `ffmpeg.py` — ffprobe 길이 확인, 겹침 있는 청크 분할
- `pipeline.py` — 작업 오케스트레이션 (`process_youtube_job`, `process_upload_job`)
- `orchestrator.py` — 청크 병렬 처리. 처리기(`ChunkProcessor`)가 ML이 끼는 자리이고 지금은 스텁(빈 구간 목록). 결과 구간은 메인 프로세스가 저장
- `resume.py` — 시작 시 미완료 작업 복구
- `retry.py` — 일시적 실패 재시도

**구간 분류** (`src/setlister/segmentation/`) — 분류기 결과 `SegmentSpan`(불변·피클 가능)과 모델과 무관한 규칙(오프셋·병합·후보). 기본 분류기는 PANNs CNN14이며 018에서 구현했다.

**곡명 추천 격리** (`src/setlister/recognition/`) — 기본 OFF. 실제 모델 검증 전에는 곡명을 자동 확정하지 않는다

- `candidates.py` — 사용자가 고르는 Top-K 곡명 추천 후보(093)
- `runtime.py` — 권한 확인 시에만 CPU 추천을 초기화하는 격리 런타임(095)
- `isolation.py` — CPU 추론을 강제 종료 가능한 자식 프로세스로 격리(100)

**서비스 분석 기록** (`src/setlister/tracking/`) — 분석마다 Dev MLflow Run 하나를 남긴다. 앱은 MLflow를 import하지 않고 REST로 보낸다. 기본 꺼짐(089)

- `config.py`·`keys.py` — `SETLISTER_TRACKING_*` 설정 검사, 고정 salt로 만든 가명 분석 키(089·094)
- `outbox.py`·`sender.py`·`rest.py`·`lifecycle.py` — 로컬 지속 outbox, 재시도·재시작 복구, 앱 lifespan의 백그라운드 전송(099·101)
- `payload.py`·`artifacts.py`·`spool.py`·`uploader.py` — Run 기록 허용 목록, artifact 생성·스풀·업로드(102·104~106)
- `outbox_inspect.py`·`outbox_requeue.py` — 멈춘 행 읽기 전용 조회와 백업 뒤 수동 재시도 CLI(114·115)
- `pipeline/live_tracking.py`·`live_facts.py`·`analysis_snapshot.py` — 새 분석 실시간 기록과 저장된 분석 스냅샷(110·111·116)
- `pipeline/backfill.py`·`backfill_plan.py`·`backfill_register.py` — 과거 분석 dry-run과 전용 소급 outbox 등록 CLI(113·119)
- `scripts/live_tracking.py` — 기록을 켠 백엔드 런처. 로컬 opt-in, Dev는 `--dev`로 이미지 CMD 옵션 그대로(116·120). Dev 절차는 [배포 문서](deploy/README.md#dev-mlflow-실시간-기록-개발-서버-전용)

**DB** (`src/setlister/db/`) — SQLAlchemy 연결(`database.py`)과 ORM 모델·상태 enum(`models.py`).
`api`와 `ingest`가 함께 쓰며 서로를 import하지 않는다

**API** (`src/setlister/api/`) — FastAPI + SQLite

- `POST /jobs/youtube`, `POST /jobs/video`, `GET /jobs/{jobId}`, `GET /timeline/{videoId}`
- `GET /auth/google/login`, `GET /auth/me`, `POST /auth/logout` (Google OAuth)
- `GET /songs`, `GET /songs/{song_id}` — 레퍼런스 카탈로그
- `seed.py` — `data/catalog.csv`(레퍼런스 카탈로그 400곡)를 SQLite에 적재하는 CLI
- `e2e_session.py` — e2e 전용 CLI: 테스트 사용자 시드 + 세션 토큰 발급 (`SETLISTER_E2E=1` 필요, API가 import하지 않음)

**곡 인식 골격** (`src/setlister/`)

- `catalog/` — `Song`/`Performance` 데이터 모델, CSV 카탈로그 로더, iTunes 클라이언트(`itunes.py`)와 카탈로그 빌더(`build.py`)
- `features/` — `FeatureExtractor` 인터페이스
  - `synthetic.py` — 합성 커버곡 임베딩 생성기 (파이프라인 검증용, 실제 오디오 정보 없음)
  - `chroma.py` — 실제 오디오에서 크로마 특징을 뽑는 베이스라인 (조옮김엔 취약 — 한계는
    모듈 docstring 참고)
  - `datacos_loader.py` — Da-TACOS류 사전 추출 특징(.npy)을 로드하는 경로
- `index/vector_store.py` — numpy 기반 코사인 유사도 브루트포스 검색
  (카탈로그가 커지면 FAISS/pgvector로 교체 — DESIGN.md 5장 참고)
- `pipeline/`
  - `evaluate.py` — 합성 데이터로 Top-1/Top-5 검색 정확도 측정
  - `compare_audio.py` — 오디오 두 개의 크로마 유사도를 비교하는 CLI
  - `build_reference_db.py` — 사전 추출 특징으로 실제 인덱스를 빌드하는 CLI
  - `recognition_eval.py` — 곡 인식 비교 실험의 정답표·청크 창과 채점 로직 (033)
  - `experiment_tracking.py` — 입력 bytes의 SHA snapshot·평가 split/검수 참조 검사·실제 수락 지표 (034)
  - `assisted_review.py` — 위험 후보 분류·사전 고정 표본·간편 판정 검증, 자동 초안과 사람 입력 구분 (037)
  - `review_catalog.py` — 검수 추가 곡 metadata·기존 별칭 ID 재사용·카탈로그 버전 검증 (039)
  - `review_youtube.py` — YouTube 음원 출처 단서·metadata·추가 목록 버전 검증 (040)
  - `review_diagnostics.py` — 검수 곡과 카탈로그의 동일성 단서·검수 분모·수락 가드 진단 (042)
  - `window_acceptance.py` — 동일 창의 두 모델 근거와 연속 검색 지지 범위 (043, 개발 검증)
  - `blind_pilot.py` — 봉인된 사람 선언의 엄격 카탈로그 대조·보정용 자료만으로 고정하는 pilot 거절 규칙 (045)
  - `raw_distance.py` — 정규화 전 CLEWS 벡터의 제곱유클리드/차원수 검색 (045)
  - `catalog_sampling.py` — 엄격 공개 곡명·가수 단서로 검수 후보를 선정 (046, 정답 자동 생성 없음)

실험용 `scripts/track_034.py`는033 결과를 MLflow에 legacy development로 보존한다. 앱은 MLflow를 import하지 않는다.
`scripts/assist_037.py`·`assist_037_server.py`·`assist_037.html`은 실제 자동 분석과 예외 중심 검수를 제공한다.
`scripts/review_catalog_039.py`는 검수 중 온라인 곡 검색·metadata 추가·provider 응답 보존을 맡는다.
추가 곡은 검수 교정에 즉시 사용하며 자동 인식에는 반영 대기로 관리한다. 고정400곡 인식 결과는 유지한다.
040은 빈 국가 검색의 미국 대체와 `scripts/review_youtube_040.py`의 YouTube metadata 검색·출처 재확인을 추가한다.
041은 이 경로의결과/추가를YouTube Music 등록오디오로좁힌다. 일반영상/뮤직비디오·라이브클립은제외한다.
042의 `diagnose_042.py`·`compare_042.py`·`log_042.py`는 동결된 판정으로 별도400/405곡 개발 비교를 기록한다.
043의 `replay_043.py`·`log_043.py`는 창별 수락·연속 지지 범위와 reference 제외 proxy를 개발 진단으로 기록한다.
044의 `blind_044.py`·`blind_044_server.py`·`blind_044.html`은 새 방송12개 짧은 청취와 선언 판정 저장을 제공한다.
`status_044.py`는 테스트 정답을 표시하지 않고 준비 상태/봉인된 split 파일을 확인하며, `log_044.py`는 정답 없는 준비 기록을 보존한다.
[실측 보고](specs/042-review-catalog-diagnostics/REPORT.md)와 [사용자 할 일](specs/042-review-catalog-diagnostics/USER_ACTIONS.md)을 따른다.
[현재 검수 절차](docs/experiments.md#현재-사용-037-간편-검수-2026-11-21)에서 실행·저장·평가 한계를 확인한다.

**프론트엔드** (`frontend/`) — Next.js(App Router). 디자인 토큰·와이어프레임은 `docs/design/`

- `src/components/thumbnail.tsx` — 작업 목록·결과 헤더가 공유하는 HTTPS 썸네일과 중립 placeholder (028)
- `src/components/video-player.tsx` — YouTube IFrame 플레이어, 트랙 클릭 seek·재생 중 오버레이(029)
- `src/lib/youtube.ts` — 타임라인 URL의 YouTube 영상 id 파싱, 공식 IFrame API 스크립트 1회 로드(029)
- `src/lib/waveform.ts`·`src/components/waveform-overview.tsx`·`waveform-detail.tsx` — 1초 음량 파형의 개요·상세 보기 창, 탐색·확대·현재 위치 따라가기(091·097)
- `src/components/segment-timeline.tsx`·`segment-lanes.tsx` — 감지 구간 타임라인, 겹친 구간·분류 띠·미분류 표시(082·098)

**데이터**

- `data/catalog_seed.csv` — 예시 곡 카탈로그 30곡 (메타데이터만, 오디오/가사 없음). 카탈로그 빌드의 입력
- `data/catalog.csv`, `data/catalog.meta.json` — 레퍼런스 카탈로그 K-pop 400곡 (019, 메타데이터만, 오디오 없음)
- `data/catalog_stream_overrides.csv` — 스트림 곡의 iTunes 매칭을 사람이 고친 표 (032). 빌드가 검색보다 먼저 적용한다
- `data/spike-017/answers.csv` — 020 정답표: 영상 A·B·D 곡 챕터 → 카탈로그 `song_id` (032)
- `data/performances_seed.example.json` — `build_reference_db.py` 입력 스키마 예시 (플레이스홀더)

### 분류기 준비 (PANNs CNN14, 018)

체크포인트(327MB)와 클래스 목록을 한 번 받는다. `panns_inference`는 없으면 `wget`으로 받으려 하는데 macOS에는 wget이 없으므로 curl로 받는다.

```bash
mkdir -p ~/panns_data
curl -L -o ~/panns_data/class_labels_indices.csv \
  https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/master/metadata/class_labels_indices.csv
curl -L -o ~/panns_data/Cnn14_DecisionLevelMax.pth \
  "https://zenodo.org/record/3987831/files/Cnn14_DecisionLevelMax_mAP%3D0.385.pth?download=1"
```

| 환경 변수 | 값 | 기본 |
|---|---|---|
| `SETLISTER_SEGMENT_CLASSIFIER` | `panns` \| `stub`(구간을 찾지 않는 자리표시자. 테스트·CI·e2e) | `panns` |
| `SETLISTER_PANNS_CHECKPOINT` | 체크포인트 경로 | `~/panns_data/Cnn14_DecisionLevelMax.pth` |

체크포인트가 없으면 그 청크가 `failed`가 되고 오류 메시지에 위 내려받기 명령이 나온다. 청크 처리 워커는 2개다(워커마다 torch + 체크포인트 약 330MB).

### 레퍼런스 카탈로그 (019)

```bash
uv run python -m setlister.catalog.build                 # data/catalog.csv + meta (처음 약 8분: iTunes API 간격 3초, 응답은 data/catalog-build에 캐시)
uv run python -m setlister.catalog.answers               # 020 정답표 data/spike-017/answers.csv (032, 위 빌드 캐시와 챕터 info.json 필요)
uv run python -m setlister.api.seed                      # songs 테이블에 적재
uv run python -m setlister.pipeline.build_catalog_index  # data/reference_index.* (프리뷰를 받자마자 임베딩하고 지운다, 약 3분, ffmpeg 필요)
```

카탈로그 파일은 커밋돼 있어 인덱스만 다시 만들면 된다. 인덱스는 `FeatureExtractor.model`(`chroma@0`)을 meta에 적고, 모델이 바뀌면 처음부터 다시 만든다.

### 실행

```bash
# 백엔드 (ffmpeg 필요 — yt-dlp는 uv sync가 설치)
uv sync                 # dev + ml 그룹(torch CPU 포함). 분류기를 안 쓰는 환경은 `--no-group ml` + SETLISTER_SEGMENT_CLASSIFIER=stub
uv run python -m setlister.api.seed
cp .env.example .env    # 최초 1회: SETLISTER_JWT_SECRET에 32바이트 이상(`openssl rand -hex 32`) — 없으면 서버가 시작하지 않는다
uv run uvicorn setlister.api.main:app --reload --port 8000 --env-file .env

# 프론트엔드 (다른 터미널)
pnpm --dir frontend dev   # http://localhost:3000

# 테스트 (고정 순서는 .claude/skills/test-pipeline/SKILL.md)
uv run pytest
pnpm --dir frontend test
```

### 로컬 Google 로그인 (031)

로그인은 Google OAuth와 이메일·비밀번호(085)를 쓴다(개발용 우회 로그인 없음). 자격 증명은 Google Cloud Console에서 직접 만들어야 하고, 없으면 "Google 계정으로 계속하기"를 눌렀을 때
로그인 화면에 설정이 필요하다는 안내가 뜬다.

1. Google Cloud Console → 프로젝트 선택 → "API 및 서비스" → "OAuth 동의 화면"(외부, 테스트 사용자에 본인 Google 계정 추가).
2. "사용자 인증 정보" → "OAuth 클라이언트 ID 만들기" → 유형 "웹 애플리케이션".
3. 승인된 리디렉션 URI에 `http://localhost:8000/auth/google/callback`, 승인된 JavaScript 원본에 `http://localhost:3000`을 등록한다.
4. 발급된 클라이언트 ID·보안 비밀을 `.env`의 `GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`에 넣는다(`.env`는 커밋하지 않는다). `SETLISTER_JWT_SECRET`·`SETLISTER_SESSION_SECRET`도 채운다.
5. 백엔드는 `uv run uvicorn setlister.api.main:app --port 8000 --env-file .env`, 프런트는 `pnpm --dir frontend dev`로 띄운다. 환경 변수는 서버가 시작할 때 읽으므로 `.env`를 고치면 서버를 다시 띄운다.
6. 브라우저는 반드시 **`http://localhost:3000`**으로 연다(`127.0.0.1`은 안 된다 — 리디렉션 URI와 세션 쿠키가 `localhost`에 묶여 있다).
7. 확인: "Google 계정으로 계속하기" → 동의 → 홈(`/`)으로 돌아오고 상단바에 이메일이 보이면 성공이다.

로그인 화면의 안내: `이 서버에는 Google 로그인이 아직 설정되지 않았어요` = 3~5번이 빠졌다 · `로그인을 취소했어요` = 동의 화면에서 취소 · `로그인하지 못했어요` = 네트워크 오류나 리디렉션 URI 불일치 같은 실패(서버 로그의 `google login failed` 줄을 본다).

### 이메일 가입 메일 (085)

회원가입 시 인증 메일, 비밀번호 찾기 요청 시 재설정 메일을 보낸다. [메일 발송 코드](src/setlister/api/mailer.py)는 SMTP 호스트가 설정되어 있으면 SMTP를 우선 사용한다.

- Dev와 운영 배포에서는 [SMTP 구성](deploy/compose.smtp.yaml)이 발신자, 호스트, 계정, 비밀번호를 요구한다. 기본 포트는 587이며 STARTTLS를 사용한다. [배포 설정과 점검 결과](deploy/README.md#smtp와-배포-준비-상태)를 참고한다.
- 로컬에서는 `SETLISTER_SMTP_HOST`가 없을 때 `SETLISTER_MAIL_OUTBOX=data/mail-outbox`를 설정하면 인증과 재설정 메일을 파일로 확인할 수 있다. 두 설정이 모두 없으면 수신자와 제목만 로그에 남긴다.
- 요금제 페이지 문의를 메일로 받으려면 `SETLISTER_OPERATOR_EMAIL`에 받을 주소를 넣는다.


### 실시간 스트림 모니터 (087)

`/monitor`에서 방송 중인 YouTube 라이브 주소를 넣고 "본인 방송이거나 허락받은 방송"에 동의하면, 서버가 yt-dlp로 라이브 오디오를 녹화한다(시작한 시점부터, 사용자당 1개, 최대 8시간).
녹화 중엔 10분마다 새 구간을 분류기로 검사해 노래 구간이 잡히면 앱 알림을 보낸다. 방송이 끝나거나, "중지하고 분석"을 누르거나, 8시간이 되면 같은 작업이 일반 분석으로 넘어가 결과 화면이 생긴다.
녹화는 서버 프로세스 안에서 돈다 — 서버를 다시 시작하면 녹화를 이어 받지 않고 그때까지 녹화된 만큼 분석한다. 녹화한 오디오는 분석이 끝나면 지운다.
