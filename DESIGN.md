# Setlister 설계 문서

> 서비스(화면) 이름은 **TrackSync**, 코드·패키지·레포 이름은 `setlister`로 유지한다.

## 1. 프로젝트 개요

**목적**: 영상(YouTube 링크 또는 직접 업로드한 파일)을 분석해 **어느 시점에 어떤 곡이 나오는지**
타임라인으로 보여주고, 그 결과를 **유튜브 댓글에 바로 붙여넣을 수 있는 타임스탬프 목록**
(`00:14:32 윤하 - 사건의 지평선`)으로 내보내는 서비스. 1차 대상은 음악 스트리머·버튜버의 노래방송
라이브 다시보기다. 사용자가 셋리스트를 "보는" 것보다 "복사해서 쓰는" 것이 핵심 가치다.

**스코프**:
- 1차: YouTube VOD + 직접 업로드 파일
- 이후: Twitch VOD (Post-MVP)

**핵심 챌린지**: 대상이 **라이브 육성 커버곡**이라는 점. 일반적인 오디오 핑거프린팅(Shazam류)은 원곡과 파형이 동일한 음원 재생만 인식하며, 키/템포가 바뀌고 반주 편성이 다른 라이브 보컬 커버는 인식하지 못한다. 이 프로젝트의 기술적 본질은 "핑거프린팅"이 아니라 **커버곡 인식(cover song identification)** 문제이며, 인식률을 어떻게 실용적인 수준까지 끌어올리느냐가 프로젝트의 성패를 가른다.

**서비스 형태 — MVP 우선**: MVP는 **혼자 쓰는 도구로 "인식이 실제로 되는가"를 검증**하는 데 집중한다.
곡 수정·직접 추가를 MVP에 넣기 때문에, 자동 인식이 아직 없어도 "수동으로 트랙리스트 작성 → 댓글용
타임스탬프 복사" 도구로 먼저 쓸 수 있다. 이후 구간 분류·곡 인식이 같은 목록을 자동으로 채운다.
멀티유저 캐싱·결제·Twitch는 MVP 이후로 미룬다(6장). 저작권/ToS 리스크는 계속 함께 고려한다(9장).

**기술 스택**: Python(FastAPI) 백엔드/파이프라인 + Next.js 프론트엔드.

---

## 2. 전체 파이프라인

```
YouTube URL 제출 / 파일 업로드
   │
   ▼
[1] 오디오 다운로드/저장 → ffmpeg 청크 분할 (7장)
   │
   ▼
[2] 구간 분류 — 노래 구간 vs 토크 구간 분리 (VAD + 음악/발화 분류)
   │
   ▼
[3] 곡 인식 (핵심, 3장) → 곡 후보 + 신뢰도
   │
   ▼
[4] 트랙 목록 — 시작 시각순. 사용자가 수정/삭제/직접 추가 가능
   │
   ▼
[5] 내보내기 — 유튜브 댓글 포맷 복사, TXT/CSV
```

MVP 진행 순서상 [1] → [4] → [5]가 먼저 완성되고(수동 트랙리스트), [2] → [3]이 뒤에 붙어 [4]를
자동으로 채운다. 메타데이터 보강(Spotify/MusicBrainz)은 Post-MVP.

---

## 3. 곡 인식 파이프라인 (핵심 R&D 영역)

일반 핑거프린팅이 아니라 "멜로디 윤곽이 같은가"를 보는 커버곡 인식 방식을 채택한다.

```
노래 구간 세그먼트
   │
   ▼
① 보컬 분리 (Source Separation)
   Demucs 등으로 반주/마이크 노이즈/방청객 소리에서 보컬 트랙만 분리
   → 라이브 특유의 노이즈가 pitch tracking 정확도를 크게 떨어뜨리므로 필수 전처리
   │
   ▼
② 멜로디 특징 추출
   - Pitch contour: CREPE / pYIN으로 F0(기본주파수) 곡선 추출
   - 또는 Chroma / CQT 기반 표현 (이조·템포 변화에 강함)
   → 절대 음고가 아니라 "상대적 음정 변화 패턴"을 특징으로 사용해야
     키가 바뀐 커버도 인식 가능
   │
   ▼
③ 커버곡 임베딩 매칭
   ByteCover / CQTNet류 딥러닝 임베딩 모델로 세그먼트를 벡터화
   → FAISS(또는 pgvector)로 레퍼런스 원곡 DB에서 최근접 이웃 검색
   │
   ▼
④ 후보 랭킹 + 신뢰도 스코어
   단일 정답이 아니라 Top-K 후보 + confidence score 산출
```

### 인식률 문제를 다루는 제품 전략

알고리즘만으로 완벽히 풀기보다, 아래 요소들을 제품 구조로 흡수한다.

- **Top-K + 신뢰도 노출**: 후보 3~5개와 확신도를 함께 제공, 사용자가 정답 선택
- **사용자 수정 → 정정 데이터 축적**: MVP의 곡 수정/직접 추가가 곧 라벨 데이터가 된다. 수정 내역을
  기록해두면(UserCorrection) 이후 모델 개선에 쓸 수 있다
- **약한 신호 결합(fusion)**: 채팅 로그(시청자 질문/스트리머 답변), 스트리머 발화 ASR("다음 곡은...") 등을 보조 신호로 활용해 후보를 좁힘 — 메인 인식 방법은 아니지만 정확도 개선에 기여
- **레퍼런스 DB 커버리지 우선**: 모델 성능보다 "원곡이 DB에 있는가"가 인식률을 더 크게 좌우함. 처음엔 특정 장르/차트로 좁혀 시작 후 점진 확장

### 구간 분류기 선택

노래/토크 구간 분류 모델은 아직 정하지 않았다. 휴리스틱(librosa 특징) vs inaSpeechSegmenter vs
PANNs/YAMNet을 실제 라이브 클립으로 비교하는 스파이크(`tasks/03-segmentation.md` SEG-0)의 결과를
이 절에 기록한다.

---

## 4. 데이터 모델

| 테이블 | 주요 필드 | 상태 | 설명 |
|---|---|---|---|
| `User` | id, google_sub, email, created_at | 구현됨 | Google OAuth로 인증된 사용자 |
| `Source` | id, user_id, status, created_at, updated_at | 구현됨 | 제출된 영상/업로드와 처리 상태 |
| `Source` (확장) | title, platform(youtube/upload), duration | MVP 예정 | 결과 화면 헤더·작업 목록 표시용 |
| `Chunk` | source_id, chunk_index, status, attempt_count, audio_path, start_time, end_time | 구현됨 | 청크 단위 처리 상태 — 재개(resume)의 근간 (7장) |
| `Song` | song_id, title, artist | 구현됨 | 레퍼런스 카탈로그 곡 (Phase 0) |
| `SetlistEntry` (트랙) | id, source_id, start_time, end_time, title, artist, confidence, method(manual/segment/embedding) | MVP 예정 | 결과 화면의 트랙 한 줄. 첫 소스는 사용자 직접 추가(`manual`), 이후 구간 분류(`segment`)·인식(`embedding`)이 채움 |
| `Segment` | id, source_id, start_time, end_time, label(singing/talk/bgm) | MVP 예정 | 구간 분류 결과 |
| `ReferenceEmbedding` | id, song_id, embedding_vector, source_audio_ref | MVP 예정 | 원곡 커버곡 임베딩 (매칭 대상 DB) |
| `UserCorrection` | id, setlist_entry_id, user_id, before, after, created_at | MVP 예정 | 사용자 수정 내역 (정정 데이터) |
| `Payment` | id, user_id, source_id, stripe_session_id, status, amount | Post-MVP | 용량 초과 영상의 건별 결제 기록 |

`method`, `confidence` 필드로 여러 소스(수동/분류/인식)를 한 목록에서 구분한다.

---

## 5. 시스템 아키텍처

| 컴포넌트 | 현재 (MVP) | 확장 시 |
|---|---|---|
| 작업 처리 | FastAPI `BackgroundTasks` + `ProcessPoolExecutor`, DB를 큐로 사용(7장 재개) | Celery + Redis/RabbitMQ |
| ML 처리 | 같은 서버 CPU | 별도 GPU 워커 풀, 오토스케일 |
| 벡터 검색 | numpy 브루트포스 (`index/vector_store.py`) | FAISS 또는 pgvector |
| 메타 DB | SQLite | PostgreSQL |
| API 서버 | FastAPI | FastAPI |
| 오디오 임시 저장 | 로컬 디스크 `data/sources/`, 처리 후 삭제 | S3 등 오브젝트 스토리지 |
| 프론트엔드 | Next.js (11장) | — |

### 캐싱 전략 (Post-MVP)

같은 공개 VOD의 셋리스트는 모든 사용자에게 동일한 결과이므로, 영상 처리 전 "이미 처리된 영상인가" 캐시를 확인한다. 첫 요청자가 처리를 트리거하고, 이후 요청자는 DB 조회만 수행한다. GPU 연산 비용이 큰 이 프로젝트에서 핵심적인 비용 절감 포인트다. (실시간 라이브 방송 중 셋리스트는 이 가정이 성립하지 않으므로 현재 스코프인 VOD 다시보기에서만 적용.) 단일 사용자 MVP에서는 필요 없다 — 지금은 `jobId`와 `videoId`가 둘 다 `Source.id`다.

---

## 6. 로드맵

### MVP

| 마일스톤 | 목표 | 태스크 |
|---|---|---|
| M1 수집 | URL/파일 → 청크 분할 → 처리 완료 상태까지, 재개·재시도·정리 | [tasks/01-ingestion.md](tasks/01-ingestion.md) |
| M2 UI | 로그인·업로드·작업 목록·결과 화면에서 **수동 트랙리스트 작성 + 댓글용 타임스탬프 복사** | [tasks/02-ui.md](tasks/02-ui.md) |
| M3 구간 분류 | 노래 구간을 자동으로 찾아 트랙 후보로 채움 (곡명은 사용자가 입력) | [tasks/03-segmentation.md](tasks/03-segmentation.md) |
| M4 곡 인식 | 노래 구간의 곡명·신뢰도 자동 채움, 수정 내역을 정정 데이터로 축적 | [tasks/04-recognition.md](tasks/04-recognition.md) |

선행 완료: Phase 0 레퍼런스 매칭 골격, 카탈로그 API, Google OAuth, 테스트 인프라 —
[tasks/00-foundation.md](tasks/00-foundation.md).

### Post-MVP (순서 미정)

- 결과 화면 확장: 영상 플레이어 동기화(YouTube IFrame), 파형 + 감지 구간 시각화, 검색·필터, 공유 링크
- 메타데이터 보강 (Spotify/MusicBrainz)
- 멀티유저 서비스: 영상 캐싱(5장), Postgres/Celery
- 결제: 용량 초과 건별 Stripe 결제 + 요금제 화면(11장)
- Twitch 확장 (8장)

---

## 7. 수집(Ingestion) 파이프라인 상세 설계

### 입력 경로

두 가지 입력이 한 파이프라인으로 합류한다.

- **YouTube URL 제출** → yt-dlp로 **오디오 스트림만** 다운로드(`-f bestaudio`). 비디오 트랙 자체는 받지 않아, 10시간짜리 영상도 수백MB~1GB 내외로 처리 가능
- **직접 파일 업로드** (예: 카라오케 녹화본) → FastAPI `UploadFile`로 디스크에 스트리밍 저장 (전체를 메모리에 올리지 않음)

### 처리 흐름

```
사용자 요청 (URL 제출 / 파일 업로드)
        │
        ▼
[0] 인증 확인 (Google OAuth)
        │
        ▼
[0.5] 용량 사전 확인
   - YouTube: yt-dlp --dump-json으로 다운로드 없이 예상 용량 조회
   - 업로드: 스트리밍 저장 중 누적 바이트로 확인
   500MB 이하 → 통과 / 초과 → 거절(413)
   ※ 초과분 Stripe 건별 결제 유도는 Post-MVP. MVP는 고정 용량 제한만.
        │
        ▼
[1] 오디오만 다운로드/저장
        │
        ▼
[2] ffmpeg: 오디오 추출 + 청크 분할 (청크별 `-ss/-t` 호출)
   모노/22050Hz 정규화, 10분 단위, 청크 간 겹침(기본 15초)
   ※ segment muxer는 겹치는 세그먼트를 만들 수 없어 청크마다 별도 호출로
     구현함(`-ss`가 `-i` 앞이라 디코딩 없이 seek — 비용은 크지 않음).
     src/setlister/ingest/ffmpeg.py 참고.
   Chunk row를 모두 `pending`으로 미리 생성
        │
        ▼
[3] ProcessPoolExecutor로 청크 병렬 처리 (노래/토크 분류 → 특징 추출)
   done 상태 청크는 건너뜀(재개) / 청크 실패는 격리(그 청크만 skip)
   일시적 실패(다운로드/업로드)는 제한된 횟수 자동 재시도
        │
        ▼
[4] 청크 경계 겹침 구간 병합 → 전체 타임라인 재구성
        │
        ▼
[5] 곡 인식 (3장 파이프라인) → SetlistEntry 저장
        │
        ▼
[6] 임시 파일 정리 (원본/청크 오디오 삭제)
```

### 재개(resume) 설계

`Source`의 상태를 청크 단위로 세분화해 영속화한다(`Chunk` 테이블, 4장 참고). 청크 처리는 순수 함수(같은 오디오 입력 → 같은 결과)라 재작업이 안전(멱등적)하므로, 서버/프로세스가 죽어도 `done`이 아닌 청크만 다시 처리하면 된다. FastAPI `startup` 이벤트에서 완료 안 된 `Source`를 찾아 남은 청크를 자동으로 재제출한다 — Celery 없이 "DB를 큐로 쓰는" 패턴으로 재개를 구현한다.

`Source`는 성공/실패 이분법이 아니라 `done` / `partial`(일부 청크 실패, 나머지는 셋리스트 생성됨) / `failed`(전체 실패)를 표현할 수 있어야 한다.

### 인증 (Google OAuth)

비밀번호 저장·재설정·이메일 인증 같은 보안 민감 코드를 직접 구현하지 않기 위해 OAuth를 택한다. 로그인 후 세션/JWT로 이후 요청의 사용자를 식별하고(`Depends(get_current_user)`), `Source` 제출 기록에 `user_id`가 붙는다. 이메일/비밀번호 로그인은 만들지 않는다(11장 로그인 화면도 Google만).

### 결제 (Stripe, 건별 1회성) — Post-MVP

500MB 초과 영상 제출 시 Stripe Checkout(호스팅 결제 페이지)으로 리다이렉트한다 — 카드 정보는 우리 서버를 거치지 않는다. 결제 완료는 Stripe 웹훅(`checkout.session.completed`)으로 비동기 확인하고, 그 시점에 처리를 시작한다.

### 실패/재시도 정책 요약

| 실패 유형 | 처리 |
|---|---|
| 다운로드/업로드 네트워크 오류 | 제한된 횟수 자동 재시도 |
| 손상된 파일 / 미지원 코덱 | 재시도 없이 즉시 실패 (재시도해도 동일하게 실패하는 유형) |
| ffmpeg 청크 수 불일치 | 부분 실패로 간주 |
| 개별 청크 처리 실패 | 그 청크만 건너뛰고 나머지로 부분 결과 생성 |
| 서버/프로세스 중단 | 청크 단위 재개 (startup 시 자동 복구) |

---

## 8. Twitch 확장 시 고려사항 (Post-MVP)

- 다수의 음악 스트리머가 Nightbot/StreamElements 등으로 `!songrequest`, `!setlist` 커맨드를 운영 — 채팅 로그를 2차 소스로 활용하면 오디오 분석보다 신뢰도 높은 데이터 확보 가능
- VOD 다운로드는 방송인의 다시보기 저장 기간/공개 설정에 따라 YouTube보다 접근성 제약이 큼

---

## 9. 법적/ToS 고려사항

- YouTube ToS는 영상 다운로드를 제한하므로, 서비스화 시 `yt-dlp` 기반 다운로드의 법적 리스크를 별도로 검토해야 함
- 서비스가 제공하는 것은 오디오 자체가 아니라 **메타데이터(곡명, 아티스트, 타임스탬프)**이므로 Shazam과 유사한 포지션이나, 스케일이 커질수록 법률 검토가 필요
- 레퍼런스 DB 구축용 원곡 오디오의 라이선스/출처(스트리밍 API 프리뷰 클립, 자체 취득 등)를 명확히 해야 함

---

## 10. 미해결 리스크 / 후속 결정 필요 사항

- 노래/토크 구간 분류기 선택 (SEG-0 스파이크, 3장)
- 레퍼런스 카탈로그의 최초 커버 장르 범위와 구축 비용 (REC-0)
- 커버곡 임베딩 모델을 처음부터 학습할지, 공개된 사전학습 모델(ByteCover 등)을 파인튜닝할지
- GPU 인프라 비용과 사용자 수 증가에 따른 스케일링 전략 (Post-MVP)
- 저작권 대응 정책 (원곡 오디오 미보관, 메타데이터만 제공 원칙 확정)
- Google OAuth 앱 등록 및 클라이언트 자격 증명 발급 (개발 착수 전 필요)
- Stripe 계정 및 API 키 발급 (Post-MVP 결제 착수 시)
- 청크 단위 재개 지원이 들어가면서 "Celery는 아직 이르다"는 판단을 재검토할 시점이 앞당겨졌음 — 사용자/트래픽이 늘어날 때 가장 먼저 재평가할 항목

---

## 11. UI 설계

와이어프레임과 디자인 토큰 원본은 [docs/design/](docs/design/)에 있다.

### 디자인 시스템

- **토큰**: [tokens-dark.md](docs/design/tokens-dark.md)(StreamTrack AI) /
  [tokens-light.md](docs/design/tokens-light.md)(Modern Audio Tech Light) — 두 벌의 토큰 이름 구조가
  같다(`surface`, `surface-container`, `on-surface`, `primary`, `secondary`, `tertiary`, `outline` …).
- **테마**: 다크/라이트 둘 다, **OS 설정(`prefers-color-scheme`)을 따른다**. 같은 토큰 이름을
  `frontend/src/app/globals.css`에 CSS 변수로 한 벌 정의하고 값만 테마별로 바꾼 뒤 Tailwind 테마에
  연결한다. 컴포넌트는 토큰 클래스만 쓰고 hex 색을 직접 쓰지 않는다.
- **타이포그래피**: Plus Jakarta Sans(본문·제목), JetBrains Mono(타임스탬프·수치) — `next/font/google`.
  숫자는 항상 `tabular-nums`.
- **아이콘**: Material Symbols Outlined.
- **로고**: [logo.svg](docs/design/logo.svg). 화면 표기는 "TrackSync".
- 와이어프레임의 `code.html`(Tailwind CDN)은 시각 참고용이다. 그대로 붙이지 않고 위 토큰으로 다시 만든다.

### 공통 셸

좌측 사이드바(로고, 메뉴: 업로드 & 분석 / 분석 결과) + 상단바(사용자 이름·아바타).
와이어프레임의 요금제 메뉴, 실시간 스트림 모니터, AI 할당량 게이지, PRO 업그레이드 버튼, 알림, 엔진
상태 배지는 MVP에서 뺀다.

### 화면별 범위

| 화면 | 라우트 | 와이어프레임 | MVP에 포함 | 제외 (Post-MVP 또는 삭제) |
|---|---|---|---|---|
| 로그인 | `/login` | [다크](docs/design/wireframes/login-dark.png) · [라이트](docs/design/wireframes/login-light.png) | 좌측 소개 패널, "Google로 계속하기" 버튼(기존 OAuth) | 이메일·비밀번호 폼, 회원가입 탭, 통계 카드, 후기 |
| 업로드 & 분석 | `/` | [다크](docs/design/wireframes/upload-dark.png) · [라이트](docs/design/wireframes/upload-light.png) | YouTube 링크 / 파일 업로드 탭, 분석 시작 버튼, 최근 작업 목록(제목·플랫폼·상태·진행률·길이) | AI 모델 설정 카드, 최근 라이브 가져오기, 오늘 추출 수·정확도 통계, 가창 구간 감지기 토글 |
| 분석 결과 | `/jobs/[jobId]` | [다크](docs/design/wireframes/result-dark.png) · [라이트](docs/design/wireframes/result-light.png) | 헤더(제목·곡 수·총 가창시간), 처리 중이면 진행 상태(4초 폴링), 트랙 목록(시작 시각·길이·곡명·아티스트·신뢰도), 곡 수정/삭제/직접 추가, 유튜브 댓글 포맷 미리보기 + 원클릭 복사, TXT/CSV 다운로드 | 영상 플레이어 동기화, 파형 + 감지 구간, 하단 통계 카드(BGM 비율·MR 분리율·저작권 상태), 검색·필터, 공유 링크 |
| 요금제 | — | [다크](docs/design/wireframes/pricing-dark.png) · [라이트](docs/design/wireframes/pricing-light.png) | 없음 | 전체 Post-MVP (결제와 함께) |

### 문구 원칙

- 와이어프레임의 수치(정확도 99.4%, 오늘 14,280곡, 사용자 2,500+, 처리 1분, 후기)는 실제 데이터가
  아니다. 화면에는 **실제 값만** 쓰고, 실제 값이 없으면 그 요소를 뺀다.
- "보컬 핑거프린팅" 표현은 실제 방식(커버곡 인식, 1장)과 다르므로 쓰지 않는다.

### 유튜브 댓글 포맷

```
00:14:32 윤하 - 사건의 지평선
00:28:10 NewJeans - Hype Boy (Acoustic ver.)
```

- 트랙 한 줄: `시작시각 아티스트 - 제목`, 시작 시각 오름차순.
- 영상 길이가 1시간 이상이면 `HH:MM:SS`, 미만이면 `MM:SS`. 유튜브가 이 형식을 재생 링크로 자동 변환한다.
- 곡명이 비어 있는 트랙(구간 분류만 된 상태)은 내보내기에서 뺀다.
