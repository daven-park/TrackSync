# ERD — 데이터 모델

데이터 모델의 **단일 기준 문서**. 테이블·컬럼을 바꾸는 스펙은 이 문서를 같은 커밋에서 고친다.
구현은 `src/setlister/db/models.py` (SQLAlchemy 2.0, SQLite).
상태·플랫폼 열거 값은 같은 파일의 `SourceStatus`·`ChunkStatus`·`Platform`·`TrackMethod`·`TrackKind`·`SegmentLabel`·`CorrectionAction` (`StrEnum`, 열은 문자열로 저장). 마이그레이션 도구가 없으므로 앱 시작 시
`Base.metadata.create_all`이 없는 테이블만 만든다 — **기존 테이블에 컬럼을 추가하는 스펙은 로컬 DB를
지우고 다시 만들어야 한다** (`data/setlister.db` 삭제 후 `uv run python -m setlister.api.seed`).

## 다이어그램

```mermaid
erDiagram
    users ||--o{ sources : "제출한다"
    sources ||--o{ chunks : "나뉜다"
    sources ||--o{ tracks : "트랙리스트"
    sources ||--o{ segments : "구간"
    tracks ||--o{ track_song_suggestions : "추천 후보"
    tracks |o--o{ track_corrections : "고친 기록"
    users ||--o{ track_corrections : "고쳤다"
    sources ||--o{ track_corrections : "작업 기준"
    songs |o--o{ tracks : "인식 결과 (M4)"
    sources ||--o| share_links : "공유 (081)"
    sources ||--o| source_loudness : "음량 (082)"
    users ||--o{ notifications : "알림 (083)"
    users ||--o| password_credentials : "이메일 로그인 (085)"
    users ||--o{ auth_tokens : "메일 링크 (085)"
    users ||--o| user_settings : "설정 (086)"
    sources ||--o| stream_monitors : "라이브 녹화 (087)"
    sources ||--o{ notifications : "대상 작업"

    stream_monitors {
        int source_id PK,FK
        int user_id FK
        datetime consented_at
        bool stop_requested
        text stop_reason "nullable: ended|stopped|limit|interrupted"
        int detected_segments
        real last_detected_seconds "nullable"
        datetime ended_at "nullable"
    }
    user_settings {
        int user_id PK,FK
        text youtube_channel_url "nullable"
    }
    password_credentials {
        int user_id PK,FK
        text email UK "소문자"
        text password_hash "scrypt"
        datetime verified_at "nullable"
        datetime created_at
    }
    auth_tokens {
        int id PK
        int user_id FK
        text purpose "verify|reset"
        text token_hash UK "sha256"
        datetime expires_at
        datetime used_at "nullable"
    }
    inquiries {
        int id PK
        text name
        text email
        text kind "studio|enterprise|other"
        text message
        datetime created_at
    }
    notifications {
        int id PK
        int user_id FK
        int source_id FK
        text kind "job_done|job_partial|job_failed|stream_song"
        datetime created_at
        datetime read_at "nullable"
    }
    source_loudness {
        int source_id PK,FK
        json values "1초당 0~100 정수"
    }
    share_links {
        int id PK
        int source_id FK,UK
        text token UK "secrets.token_urlsafe(24)"
        datetime created_at
    }
    users {
        int id PK
        text google_sub UK "Google sub 또는 이메일 가입 식별자"
        text email
        datetime created_at
    }
    sources {
        int id PK "= jobId = videoId"
        int user_id FK
        text status "recording|queued|downloading|extracting_audio|segmenting|done|partial|failed"
        text title "005, nullable"
        text platform "005, youtube|upload"
        text source_url "005, nullable"
        real duration_seconds "005, nullable"
        text thumbnail_url "028, nullable"
        text channel_name "028, nullable"
        datetime created_at
        datetime updated_at
    }
    chunks {
        int source_id PK,FK
        int chunk_index PK
        text status "pending|processing|done|failed"
        int attempt_count
        text audio_path
        real start_time "nullable"
        real end_time "nullable"
    }
    songs {
        text song_id PK
        text title
        text artist
    }
    tracks {
        int id PK
        int source_id FK
        real start_time
        real end_time "nullable"
        text title "nullable = 곡명 미정 후보"
        text artist "nullable"
        text note "nullable, trim 후 최대 200자"
        real confidence "nullable, 0..1"
        text kind "song|chapter, default song"
        text method "manual|segment|embedding"
        text song_id FK "nullable, M4"
        datetime created_at
        datetime updated_at
    }
    segments {
        int id PK
        int source_id FK
        int chunk_index "nullable, 병합 전 원본만"
        real start_time
        real end_time
        text label "singing|humming|talk|bgm"
        real confidence "nullable"
        text model "name@version"
    }
    track_song_suggestions {
        TEXT id PK
        INTEGER track_id FK
        TEXT song_id
        TEXT title
        TEXT artist
        INTEGER rank
        REAL score "NULL (123)"
    }

    track_corrections {
        int id PK
        int track_id FK "nullable (삭제된 트랙)"
        int source_id FK
        int user_id FK
        text action "update|delete"
        text before_json
        text after_json "nullable"
        datetime created_at
    }
```

## 테이블 정의

상태 열: **구현됨** = 지금 코드에 있음, 숫자 = 그 스펙에서 추가, **ML** = 모델 결정 후, **Post** = Post-MVP.

### users — 구현됨

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| google_sub | TEXT | NOT NULL, UNIQUE, INDEX | Google OIDC `sub` 또는 이메일 가입 시 `email:<정규화한 이메일>`. Google 계정 연결 후에는 해당 `sub`로 갱신 |
| email | TEXT | NOT NULL | 이메일 가입 시 기존 사용자를 찾는 데 사용한다. 로그인 자격 증명의 유일성은 `password_credentials.email`에서 보장한다 |
| created_at | DATETIME(tz) | NOT NULL, default now | |

### sources — 구현됨 (+005, +028)

작업(job) 하나 = 제출된 영상 하나. API에서 `jobId`와 `videoId`가 둘 다 `sources.id`다.

| 컬럼 | 타입 | 제약 | 상태 | 설명 |
|---|---|---|---|---|
| id | INTEGER | PK | 구현됨 | |
| user_id | INTEGER | NOT NULL, FK users.id | 구현됨 | 소유자 |
| status | TEXT | NOT NULL | 구현됨 | 아래 상태 값 |
| created_at | DATETIME(tz) | NOT NULL, default now | 구현됨 | 제출 시각 |
| updated_at | DATETIME(tz) | NOT NULL, default now, onupdate now | 구현됨 | 마지막 상태 변경 |
| title | TEXT | NULL | 구현됨 | YouTube 제목 또는 업로드 파일명 |
| platform | TEXT | NULL | 구현됨 | `youtube` \| `upload` |
| source_url | TEXT | NULL | 구현됨 | YouTube 원본 URL. 업로드는 연결된 재생 URL 또는 NULL (073) |
| duration_seconds | REAL | NULL | 구현됨 | 영상 길이(초). yt-dlp `duration` 또는 ffprobe |
| thumbnail_url | TEXT | NULL | 028 | yt-dlp `thumbnail`. 028 이전 작업·업로드는 NULL |
| channel_name | TEXT | NULL | 028 | yt-dlp `uploader`, 없으면 `channel`. 028 이전 작업·업로드는 NULL |

### chunks — 구현됨

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| source_id | INTEGER | PK, FK sources.id | |
| chunk_index | INTEGER | PK | 0부터 시간순 |
| status | TEXT | NOT NULL | 아래 상태 값 |
| attempt_count | INTEGER | NOT NULL, default 0 | 처리 시도 횟수 (현재 증가시키는 코드 없음 — 재시도 한도 도입 시 사용) |
| audio_path | TEXT | NOT NULL | 청크 wav 경로. 004 이후 처리 끝나면 파일은 지워지고 값만 남는다 |
| start_time | REAL | NULL | 원본 기준 시작(초). 실제 청크는 항상 채워짐 |
| end_time | REAL | NULL | 원본 기준 끝(초), 다음 청크와 15초 겹침 |

### songs — 구현됨 (레퍼런스 카탈로그)

데이터 출처: `data/catalog.csv`(019, 400곡, 커밋) — `python -m setlister.api.seed`가 `songs`에 merge한다. 시드 곡은 `s001`…, 그 외 `it<iTunes 트랙 id>`.
`itunes_track_id`·길이·출처(`origin`)는 CSV에만 있고 이 테이블에는 없다(스키마 변경 없음). 임베딩은 DB가 아니라 `data/reference_index.*`에 있다.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| song_id | TEXT | PK | 카탈로그 곡 ID |
| title | TEXT | NOT NULL | |
| artist | TEXT | NOT NULL | |

### tracks — 012

결과 화면의 트랙 한 줄 (DESIGN.md의 `SetlistEntry`).

| 컬럼 | 타입 | 제약 | 상태 | 설명 |
|---|---|---|---|---|
| id | INTEGER | PK | 012 | |
| source_id | INTEGER | NOT NULL, FK sources.id, INDEX(source_id, start_time) | 012 | |
| start_time | REAL | NOT NULL, ≥ 0 | 012 | 곡 시작(초) |
| end_time | REAL | NULL, > start_time | 012 | 곡 끝(초). 없으면 길이를 표시하지 않음 |
| title | TEXT | NULL, 1~200자 | 012 | NULL = 곡명 미정 후보(015) |
| artist | TEXT | NULL, 1~200자 | 012 | |
| confidence | REAL | NULL, 0~1 | 012 | 수동 트랙은 NULL |
| method | TEXT | NOT NULL | 012 | `manual` \| `segment` \| `embedding` |
| song_id | TEXT | NULL, FK songs.song_id | ML | 인식으로 매칭된 카탈로그 곡 |
| kind | TEXT | NOT NULL, default song | 027 | song / chapter. 챕터는 title 필수·artist/confidence NULL·method manual |
| note | TEXT | NULL, trim 후 1~200자 | 026 | 트랙 메모 (W-76). 빈 문자열·공백만 있으면 NULL로 저장 |
| created_at | DATETIME(tz) | NOT NULL, default now | 012 | |
| updated_at | DATETIME(tz) | NOT NULL, default now, onupdate now | 012 | |

### segments — 015

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| source_id | INTEGER | NOT NULL, FK sources.id, INDEX(source_id, start_time) | |
| chunk_index | INTEGER | NULL | 이 구간을 낸 청크 번호. 청크 재처리 때 그 청크의 이전 구간만 바꾸려는 것 (청크끼리 15초 겹치므로 시각으로는 가를 수 없다). 끝 상태 처리에서 병합된 구간은 NULL |
| start_time | REAL | NOT NULL, ≥ 0 | 원본 기준(청크 오프셋 적용 후) |
| end_time | REAL | NOT NULL, > start_time | |
| label | TEXT | NOT NULL | 아래 구간 라벨 (`SegmentLabel`, `db/models.py`의 `StrEnum`) |
| confidence | REAL | NULL, 0~1 | 분류기가 주는 경우만 |
| model | TEXT | NOT NULL | 이 구간을 낸 분류기의 `이름@버전` (예: `stub@0`, `panns@1`). 같은 입력의 결과를 재현·비교하려는 기록 (CONTRIBUTING.md 3.1). 다른 모델 결과가 병합되면 `+`로 이은 문자열 |

새 테이블이라 `create_all`이 만든다 (기존 DB의 기존 테이블은 바뀌지 않는다).

### track_song_suggestions — 071

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | TEXT | PK | 추천 생성마다 새로운 불투명 UUID |
| track_id | INTEGER | NOT NULL, FK tracks.id, index | 추천을 가진 노래 후보 트랙 |
| song_id | TEXT | NOT NULL | 동결 카탈로그의 곡 ID |
| title | TEXT | NOT NULL | 추천 당시 곡명 |
| artist | TEXT | NOT NULL | 추천 당시 아티스트 |
| rank | INTEGER | NOT NULL | 곡별 cosine 순위 1~3 |
| score | REAL | NULL | 그 곡의 cosine 점수(123). 123 이전 행·연구 경로는 NULL |

트랙 삭제·후보 재생성·시각 변경에서 추천도 직접 지운다. 확정은 기존 track_corrections의 update 기록으로 남는다.
`score`는 기존 DB를 지우지 않도록 앱 시작 때 `db/upgrade.py`의 `add_missing_columns`가 없을 때만 `ALTER TABLE ... ADD COLUMN`으로 더한다(123, 지정한 nullable 칸만).

### track_corrections — 016

기계가 만든 트랙(`method != manual`)을 사용자가 고치거나 지운 기록. 모델 개선용 라벨 데이터.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| track_id | INTEGER | NULL, FK tracks.id | 트랙이 지워지면 NULL로 둔다 (기록은 남김). 삭제하는 코드가 직접 비운다 — 아래 삭제 정책 |
| source_id | INTEGER | NOT NULL, FK sources.id | 트랙이 지워져도 어느 영상인지 남김 |
| user_id | INTEGER | NOT NULL, FK users.id | |
| action | TEXT | NOT NULL | `update` \| `delete` (`CorrectionAction`, `db/models.py`의 `StrEnum`) |
| before_json | JSON | NOT NULL | 변경 전 트랙 값 전체: `{start_time, end_time, title, artist, note, kind, confidence, method}` |
| after_json | JSON | NULL | 변경 후 트랙 값 전체. `delete`면 NULL |
| created_at | DATETIME(tz) | NOT NULL, default now | |

### share_links — 081

작업의 읽기 전용 공유 링크. 작업마다 0개 또는 1개, 취소하면 행을 지운다(만료 없음 — 사용자 결정 2026-12-05).

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| source_id | INTEGER | NOT NULL, UNIQUE, FK sources.id | 작업 하나에 링크 하나 |
| token | TEXT | NOT NULL, UNIQUE, INDEX | `secrets.token_urlsafe(24)` (32자, 추측 불가). `GET /shared/{token}`의 키 |
| created_at | DATETIME(tz) | NOT NULL, default now | |

새 테이블이라 기존 로컬 DB에도 시작 시 `create_all`이 만든다.

### source_loudness — 082

처리 중 오디오를 지우기 전에 계산한 1초 단위 음량(0~100 정수, -60dBFS 이하 0). 결과 화면 파형용. 작업마다 0개 또는 1개.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| source_id | INTEGER | PK, FK sources.id | |
| values | JSON | NOT NULL | 정수 배열, 길이 = ceil(영상 길이 초). 다시 처리되면 덮어씀 |

082 이전 작업과 청크 파일이 없던 작업은 행이 없다(파형 대신 구간 칸 막대).

### notifications — 083

앱 안 알림. 작업이 끝 상태가 될 때 `ingest/notifications.py` `notify_job_finished`가 주인에게 하나 만든다.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| user_id | INTEGER | NOT NULL, FK users.id, INDEX | 받는 사람(작업 주인) |
| source_id | INTEGER | NOT NULL, FK sources.id | 알림 대상 작업 |
| kind | TEXT | NOT NULL | `job_done` \| `job_partial` \| `job_failed` \| `stream_song`(087 — 녹화 중 노래 구간 감지) (`NotificationKind`) |
| created_at | DATETIME(tz) | NOT NULL, default now | |
| read_at | DATETIME(tz) | NULL | 읽은 시각, null = 안 읽음 |

### inquiries — 084

요금제 페이지 문의. 로그인 없이 받는다(사용자와 연결하지 않음). 운영자 메일 알림은 085.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| name | TEXT | NOT NULL | 1~50자 |
| email | TEXT | NOT NULL | 답장 주소(형식만 검사) |
| kind | TEXT | NOT NULL | `studio` \| `enterprise` \| `other` (`InquiryKind`) |
| message | TEXT | NOT NULL | 1~2000자 |
| created_at | DATETIME(tz) | NOT NULL, default now | |

### password_credentials — 085

이메일·비밀번호 로그인. 사용자당 0개 또는 1개.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| user_id | INTEGER | PK, FK users.id | |
| email | TEXT | NOT NULL, UNIQUE, INDEX | 소문자로 저장 |
| password_hash | TEXT | NOT NULL | `scrypt$N$r$p$<salt b64>$<hash b64>` (원문 저장 안 함) |
| verified_at | DATETIME(tz) | NULL | 인증 메일 링크를 연 시각(또는 같은 이메일 Google 로그인으로 합쳐진 시각) |
| created_at | DATETIME(tz) | NOT NULL, default now | |

**`users.google_sub` 자리표시(085)**: `users`는 바꾸지 않는다(기존 DB에 제약 변경이 반영되지 않는다). 이메일로만 가입한 사용자의 `google_sub`는 `"email:" + 소문자 이메일`이고,
같은 이메일로 Google 로그인하면 진짜 `sub`로 바뀐다.

### auth_tokens — 085

한 번 쓰는 메일 링크 토큰. 원문은 메일에만 있고 DB에는 SHA-256만 둔다.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| id | INTEGER | PK | |
| user_id | INTEGER | NOT NULL, FK users.id, INDEX | |
| purpose | TEXT | NOT NULL | `verify`(24시간) \| `reset`(1시간) (`AuthTokenPurpose`) |
| token_hash | TEXT | NOT NULL, UNIQUE, INDEX | sha256 hex |
| expires_at | DATETIME(tz) | NOT NULL | |
| used_at | DATETIME(tz) | NULL | 쓴 시각, null = 아직 |

### stream_monitors — 087

실시간 스트림 모니터. 작업(`sources`, 녹화 중엔 상태 `recording`)과 1:1이고, 녹화가 멈추면 같은 작업이 일반 분석으로 넘어간다.

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| source_id | INTEGER | PK, FK sources.id | 이 모니터의 작업 |
| user_id | INTEGER | FK users.id, INDEX | |
| consented_at | DATETIME | NOT NULL | "본인·허락받은 방송" 동의 시각 |
| stop_requested | BOOLEAN | NOT NULL, 기본 false | 사용자가 중지를 눌렀다 |
| stop_reason | TEXT | NULL | `ended`(방송 종료)·`stopped`(직접 중지)·`limit`(8시간)·`interrupted`(서버 재시작) |
| detected_segments | INTEGER | NOT NULL, 기본 0 | 녹화 중 감지한 노래 구간 수 |
| last_detected_seconds | REAL | NULL | 마지막으로 감지한 노래 구간의 시작(녹화 시작 기준 초) |
| ended_at | DATETIME | NULL | 녹화가 멈춘 시각 |

### user_settings — 086

사용자별 설정. `users`를 바꾸지 않으려고 따로 둔다(085와 같은 이유).

| 컬럼 | 타입 | 제약 | 설명 |
|---|---|---|---|
| user_id | INTEGER | PK, FK users.id | |
| youtube_channel_url | TEXT | NULL | 정규형 `https://www.youtube.com/<@핸들·channel/…·c/…·user/…>` |

### reference_embeddings — ML

지금은 DB가 아니라 파일 기반 인덱스(`index/vector_store.py`: `.npy` + id 목록 JSON)다. DB 테이블로 둘지는
곡 인식 스펙(ML 보류 019·020)에서 정한다.

### payments — Post

DESIGN.md 7장 결제 설계 참고. MVP에서 만들지 않는다.

## 열거 값

| 대상 | 값 | 비고 |
|---|---|---|
| `sources.status` | (`recording` →) `queued` → `downloading` → `extracting_audio` → `segmenting` → `done` \| `partial` \| `failed` | 업로드 작업은 `downloading`을 건너뜀. `recording`은 실시간 모니터(087)의 녹화 중 — 멈추면 `queued`(업로드처럼 `downloading` 없음) 또는 녹화된 게 없으면 `failed`. 끝 상태 3개 이후 변경 없음 |
| `chunks.status` | `pending` → `processing` → `done` \| `failed` | 재시작 복구 시 `processing` → `pending` |
| `sources.platform` | `youtube`, `upload` | |
| `tracks.kind` | `song`(기본, 기존 행의 의미), `chapter`(수동 비노래 표식) | 027. 기존 DB는 create_all로 컬럼 추가 안 됨 |
| `tracks.method` | `manual`(사용자 입력), `segment`(구간 분류 후보), `embedding`(곡 인식) | |
| `segments.label` | `singing`(완곡 가창), `humming`(짧은 허밍·후렴), `talk`(대화·소통), `bgm`(원곡·배경음악 재생) | 와이어프레임 범례 기준 |
| `track_corrections.action` | `update`, `delete` | |

상태 전이 규칙은 [contracts/domains/ingestion.md](contracts/domains/ingestion.md).

## 삭제 정책

- 작업(sources) 삭제 기능은 MVP에 없다. 생기면 그때 tracks·segments·chunks·corrections·share_links(081)·source_loudness(082)·notifications(083)·password_credentials·auth_tokens(085)·user_settings(086)의 삭제 규칙을 정한다.
- 공유 취소는 `share_links` 행을 지운다(081). 다시 공유하면 새 토큰이다.
- 트랙 삭제 시 track_corrections는 남기고 `track_id`만 NULL로 둔다 (016). SQLite 외래 키 강제(`PRAGMA foreign_keys`)는
  켜져 있지 않고 `tracks`에 AUTOINCREMENT가 없어 지운 id가 재사용되므로, 트랙을 지우는 코드(`tracklist.service`의
  `delete_track`·`replace_candidate_tracks`)가 같은 트랜잭션에서 직접 NULL로 만든다. 기존 `tracks` 스키마는 바꾸지 않는다.
