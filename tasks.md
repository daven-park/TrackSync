# 구현 태스크 — 수집(Ingestion) 파이프라인

목표: "파일/URL을 올리면 오디오 추출까지 완료해서 청크별 정보와 타임라인을
제공한다" (실제 곡 인식/커버곡 매칭은 별도 모델이 정해진 뒤 후속 tasks.md로
분리 — Task 7의 처리기는 그 자리를 비워두는 스텁이다).

**API 계약**: [daven-park/SongTamLa-front](https://github.com/daven-park/SongTamLa-front)의
프론트엔드가 기대하는 REST 계약을 그대로 채택한다 (프론트가 이미 이 모양을
전제로 짜여 있으므로, 우리가 백엔드를 이 모양에 맞추는 게 재작업이 적다).

| Method | URI | 용도 |
|---|---|---|
| `POST` | `/jobs/video` | 파일 업로드로 작업 생성 (`multipart/form-data`, 필드명 `file`) |
| `POST` | `/jobs/youtube` | YouTube URL로 작업 생성 (`{"url": "..."}`) |
| `GET` | `/jobs/{jobId}` | 작업 상태 폴링 (`status`, `progressText`, `steps`, `updatedAt`) |
| `GET` | `/timeline/{videoId}` | 처리 완료된 영상의 세그먼트 목록 (`segments[]`, 시간순) |

지금 우리 시스템에서는 `jobId`와 `videoId`가 둘 다 `Source.id`다 (같은 영상을
여러 사용자가 제출해 캐시를 공유하게 되면 그때 분리 — DESIGN.md 5장 캐싱 전략
참고, 지금은 미룬다).

설계 근거는 [DESIGN.md](DESIGN.md) 7장, 개발 방식은 [CONTRIBUTING.md](CONTRIBUTING.md)
5장과 [test-pipeline 스킬](.claude/skills/test-pipeline/SKILL.md)을 그대로 따른다.
이 문서는 "무엇을 어떤 순서로 나눠서 만드는가"만 다룬다.

## 이 문서 사용법

- 태스크는 **위에서부터 순서대로** 처리한다 (의존성이 있는 순서로 이미 정렬됨).
- 태스크 하나를 맡기면 그 안의 RED → GREEN → VERIFY를 전부 마친 뒤에만 다음
  태스크로 넘어간다. 중간에 다음 태스크로 건너뛰지 않는다.
- 각 스텝을 마치면 체크박스에 표시한다. 진행 중 세션이 끊겨도 이 파일만 보면
  어디까지 됐는지 알 수 있다.
- VERIFY 단계의 보고 형식은 CONTRIBUTING.md 5.5를 따른다 — "통과했다"는 요약이
  아니라 실제 `N passed`와 커버리지 표를 그대로 남긴다.

---

## Task 1 — Source/Chunk DB 모델

**목표**: 영상 하나의 처리 상태와 청크별 상태를 영속화할 테이블을 만든다.
지금까지는 `Song`/`User`만 있었고, "제출된 영상"이라는 개념 자체가 DB에 없다.

**의존성**: 없음 (바로 시작 가능)

**만들 것**: `src/setlister/api/models.py`에 `SourceRecord`, `ChunkRecord` 추가
(DESIGN.md 4장의 `Source`/`Chunk` 컬럼 정의 참고)

- [x] **RED**: `tests/test_ingestion_models.py` — `SourceRecord`를 만들어 저장하고
      다시 읽었을 때 상태 필드(`queued`/`downloading`/`extracting_audio`/
      `segmenting`/`done`/`partial`/`failed`)가 그대로 보존되는지, `ChunkRecord`가
      `(source_id, chunk_index)` 복합키로 유일한지, 같은 `source_id`의 청크를
      `chunk_index` 순으로 조회할 수 있는지 검증하는 테스트를 먼저 작성한다
      (아직 모델이 없으니 이 테스트는 임포트 에러로 실패해야 정상 — RED 확인).
- [x] **GREEN**: 위 테스트를 통과시키는 최소한의 `SourceRecord`/`ChunkRecord`를
      추가한다.
- [x] **VERIFY**: `uv run pytest tests/test_ingestion_models.py -v` 통과 확인 후
      `uv run pytest -q` (전체 스위트, 100% 커버리지 게이트) 통과.

---

## Task 2 — ffmpeg 오디오 추출 + 청크 분할 래퍼

**목표**: 비디오/오디오 파일 하나를 받아 모노/22050Hz로 정규화하고 10분 단위
(겹침 포함)로 분할하는 함수. DESIGN.md 7장의 segment muxer 1-pass 방식.

**의존성**: 없음 (Task 1과 병렬 진행 가능)

**만들 것**: `src/setlister/ingest/ffmpeg.py` (새 서브패키지)

- [x] **RED**: `tests/test_ffmpeg.py` (unit) — 실제 ffmpeg를 부르지 않고
      `subprocess.run`을 mock해서, 우리가 올바른 인자로 호출하는지만 검증하는
      테스트를 먼저 작성한다: `-vn`(비디오 제거), `-ac 1`(모노), `-ar 22050`,
      `-f segment`, `-segment_time <초>` 등이 명령에 포함되는지. ffmpeg가
      비정상 종료 코드를 반환하면 명확한 예외를 던지는 케이스도 포함.
- [x] **RED (e2e)**: `tests/test_e2e_ffmpeg.py` (e2e 마커) — 짧은 합성 오디오
      파일(사인파, 몇 분 길이)을 실제 ffmpeg로 청크 분할해서 예상 개수의 청크
      파일이 실제로 생기는지 확인하는 테스트. (로컬에 ffmpeg 바이너리 필요 —
      CONTRIBUTING.md에 환경 요구사항으로 기록할 것.)
- [x] **GREEN**: 두 테스트를 통과시키는 `extract_and_chunk(video_path, out_dir,
      chunk_seconds, overlap_seconds) -> list[Path]` 구현. (실제로는 segment
      muxer 대신 청크별 `ffmpeg -ss/-t` 호출로 구현 — 겹침을 지원하려면 필요.
      아래 "구현 중 바뀐 것" 참고.)
- [x] **VERIFY**: `uv run pytest tests/test_ffmpeg.py -v` (unit) 통과 →
      `uv run pytest -m e2e tests/test_e2e_ffmpeg.py -v` 통과 →
      `uv run pytest -q` 통과.

**구현 중 바뀐 것**: DESIGN.md 7장은 "segment muxer로 1-pass에 겹침까지"라고
적었지만, ffmpeg의 segment muxer는 겹치는 세그먼트를 만드는 옵션이 없다.
그래서 청크마다 별도의 `ffmpeg -ss <시작> -t <길이>` 호출로 구현했다 —
`-ss`가 `-i` 앞에 있어 디코딩 없이 빠르게 seek하므로, N번 호출해도 비용이
크지 않다. DESIGN.md 7장에도 이 정정을 반영해야 한다.

---

## Task 3 — 사전 용량/길이 체크 (무료 티어 게이트)

**목표**: 실제 다운로드/저장 전에 예상 용량을 확인해 500MB 초과분을 걸러낸다
(결제 자체는 맨 뒤로 미뤘으므로, 지금은 "초과 시 처리 거부"까지만).

**의존성**: 없음

**만들 것**: `src/setlister/ingest/size_check.py`

- [x] **RED**: `tests/test_size_check.py` (unit) — yt-dlp의 `--dump-json` 호출을
      mock해서 반환된 예상 용량이 500MB를 넘으면 거부 신호를, 이하면 통과
      신호를 주는지 검증. 업로드 쪽은 `Content-Length` 헤더 기반 체크 함수도
      같은 파일에서 검증 (헤더 누락 시 어떻게 처리할지도 케이스로 포함).
- [x] **GREEN**: `check_youtube_size(url) -> bool`, `check_upload_size(content_length:
      int) -> bool` 구현.
- [x] **VERIFY**: `uv run pytest tests/test_size_check.py -v` → `uv run pytest -q`.

**구현 메모**: `filesize`/`filesize_approx`가 둘 다 없으면 `duration × 128kbps
추정치`로 대체 계산. 업로드 쪽 `Content-Length` 헤더가 아예 없는 경우는
여기서 판단하지 않고 통과시킴 — 실제 방어는 Task 5에서 스트리밍 바이트 수를
직접 세는 방식으로 처리하기로 함.

---

## Task 4 — `POST /jobs/youtube`

**목표**: YouTube URL을 받아 용량 체크(Task 3) 후 `Source` row 생성(Task 1),
백그라운드로 다운로드+추출(Task 2) 시작. 응답은 `{jobId, status, ...}` —
`jobId`는 `Source.id`.

**의존성**: Task 1, 2, 3

**만들 것**: `src/setlister/api/routers/jobs.py`

- [x] **RED**: `tests/test_jobs_youtube.py` (integration, TestClient) —
      인증된 사용자가 URL을 제출하면 `Source`가 `queued` 상태로 생성되고
      `{jobId, status}`와 함께 202를 받는지, 용량 초과 URL(mock)은 즉시 거부
      상태로 응답하는지, 비인증 요청은 401인지 검증. yt-dlp/ffmpeg 실호출은
      전부 mock.
- [x] **GREEN**: 라우터 + `BackgroundTasks`로 다운로드/추출 파이프라인 연결.
- [x] **VERIFY**: `uv run pytest tests/test_jobs_youtube.py -v` →
      `uv run pytest -q`.

**구현 메모**: Task 4 안에서 세 계층으로 나눠 각각 RED→GREEN 했다.
1. `ingest/youtube.py`의 `download_youtube_audio` (yt-dlp 다운로드, subprocess mock)
2. `ingest/pipeline.py`의 `process_youtube_job`/`run_youtube_job` (다운로드
   → `extract_and_chunk` → `ChunkRecord` 생성 → `Source.status` 진행,
   실패 시 `failed`로 표시 후 재발생)
3. `api/routers/jobs.py`의 `POST /jobs/youtube` (용량 체크 → `Source` 생성 →
   `BackgroundTasks`로 2번 연결)

`Source.status`는 이 태스크에서 `queued → downloading → extracting_audio →
segmenting`까지만 간다 — 청크 처리/재개(Task 6·7)가 아직 없어서 그 이후로는
못 간다. 응답 스키마는 `JobCreatedOut`(`jobId`/`status`, pydantic alias로
camelCase 유지).

---

## Task 5 — `POST /jobs/video`

**목표**: 카라오케 영상처럼 사용자가 직접 올리는 파일을 스트리밍 저장 후
Task 4와 동일한 파이프라인 진입. `multipart/form-data`, 필드명 `file`.

**의존성**: Task 1, 2, 3

**만들 것**: 같은 `jobs.py`에 엔드포인트 추가

- [x] **RED**: `tests/test_jobs_video.py` (integration) — `TestClient`로
      작은 더미 오디오 파일을 필드명 `file`로 업로드하면 `Source`가 생성되고
      `{jobId, status}`를 받는지, 500MB 넘는 `Content-Length`는 본문을 다 받기
      전에 거부되는지(스트리밍 중간 거부 확인), 손상된 파일(ffprobe 검증
      실패)은 `failed` 상태로 명확히 남는지.
- [x] **GREEN**: 업로드 엔드포인트 구현 (스트리밍 저장 + ffprobe 유효성 검사).
- [x] **VERIFY**: `uv run pytest tests/test_jobs_video.py -v` →
      `uv run pytest -q`.

**구현 메모**:
- Task 4와 겹치는 로직(청크 분할+기록+상태 전환)을 `ingest/pipeline.py`의
  `_extract_chunks_and_finish`로 뽑아 공유 — 리팩터링 전 Task 4 테스트가
  그린인 채로 유지되는지 먼저 확인한 뒤 업로드 쪽을 얹었다(TDD 5.1의
  "그린 유지한 채 리팩터링" 규칙).
- 손상된 업로드 파일 처리는 별도 검증 코드 없이 **공짜로** 됐다 — `extract_
  and_chunk`가 내부적으로 이미 ffprobe(`probe_duration`)를 제일 먼저 호출해서
  실패 시 예외를 던지고, 그게 그대로 `process_upload_job`의 `except`로
  전파돼 `failed` 처리된다.
- 500MB는 실제로 테스트에 못 올리므로, `FREE_TIER_MAX_BYTES`를 라우터
  네임스페이스에서 patch해서 10바이트로 줄여 스트리밍 중간 거부를 검증했다.
  거부 시 부분 파일과 `Source` row 둘 다 정리한다.
- FastAPI 파일 업로드에 `python-multipart` 의존성이 새로 필요해 추가함.
- 새 `File(...)` 기본 인자도 `Depends`와 같은 이유로 ruff bugbear 오탐이라
  `pyproject.toml`의 `extend-immutable-calls`에 추가함.

---

## Task 6 — Chunk 상태 추적 + 재개(resume) 로직

**목표**: ffmpeg가 만든 청크 파일들을 `Chunk` row로 등록하고, 서버가
재시작돼도 완료 안 된 청크만 다시 처리하도록 한다 (DESIGN.md 7장 "재개 설계").

**의존성**: Task 1, 2

**만들 것**: `src/setlister/ingest/resume.py`

- [x] **RED**: `tests/test_resume.py` (실제로는 unit 마커 — 실제 SQLite를
      쓰지만 in-memory라 `test_ingestion_models.py`와 같은 분류 기준 적용,
      아래 메모 참고) — 청크 여러 개 중 `done`이 아닌 것만 조회되는지, 완료
      안 된 `Source`의 멈춘 청크만 `pending`으로 리셋되는지, 이미 끝난
      `Source`의 청크는 안 건드리는지 검증. `tests/test_startup_recovery.py`
      (integration)로 FastAPI lifespan이 시작 시 복구 훅을 실제로 호출하는지
      별도 확인.
- [x] **GREEN**: `pending_chunks(session, source_id) -> list[ChunkRecord]`,
      `recover_incomplete_sources`, `recover_on_startup` (`ingest/resume.py`)
      + `api/main.py`에 `lifespan` 컨텍스트 매니저로 연결 (`@app.on_event`는
      deprecated라 안 씀).
- [x] **VERIFY**: `uv run pytest tests/test_resume.py tests/test_startup_recovery.py -v`
      → `uv run pytest -q`.

**구현 메모**:
- tasks.md 원안은 이 테스트를 "integration"으로 적었지만, 실제로는 FastAPI
  없이 순수 SQLAlchemy 세션(in-memory SQLite)만 쓰는 부분이라
  `test_ingestion_models.py`의 기존 분류 기준(실 DB라도 in-memory면 unit)을
  따라 `test_resume.py`는 unit, lifespan을 실제로 트리거하는
  `test_startup_recovery.py`만 integration으로 나눴다.
- "청크 등록"(ffmpeg 결과를 Chunk row로 만드는 것) 자체는 이미 Task 4/5의
  `_extract_chunks_and_finish`에서 끝나 있어서, 이 태스크는 순수하게
  "조회 + 복구"만 추가했다.
- 복구는 실제로 뭔가를 "재처리"하지 않는다 — 멈춘 청크를 `pending`으로
  되돌려서, 나중에 Task 7의 실제 처리기가 스캔할 때 자연스럽게 다시
  집히게만 한다. Task 7이 아직 없어서 지금은 리셋 이상의 일은 안 한다.

---

## Task 7 — 청크 병렬 처리 오케스트레이션

**목표**: 청크들을 `ProcessPoolExecutor`로 병렬 처리하고, 하나가 실패해도
나머지는 계속 진행한다. **처리기 자체는 스텁**(청크 시작/끝 시각만 기록하는
자리표시자) — 노래/토크 분류 모델이 정해지면 이 자리에 교체한다.

**의존성**: Task 1, 6

**만들 것**: `src/setlister/ingest/orchestrator.py`

- [x] **RED**: `tests/test_orchestrator.py` (unit, mock 처리기 사용) — 청크
      5개 중 1개가 예외를 던지도록 mock 했을 때, 나머지 4개는 `done`으로
      기록되고 실패한 1개만 `failed`로 남는지(전체가 죽지 않는지) 검증.
      실제 CPU 코어를 다 쓰는지까지는 검증하지 않되, "여러 청크가 동시에
      제출되는가"는 mock 호출 순서/개수로 확인.
- [x] **GREEN**: `process_chunks(session, chunks, processor, executor_factory)
      -> None` 구현 (`processor`는 스텁 함수가 기본값).
- [x] **VERIFY**: `uv run pytest tests/test_orchestrator.py -v` →
      `uv run pytest -q`.

**구현 메모**: `executor_factory`를 주입 가능하게 만들었다 — 프로덕션
기본값은 `ProcessPoolExecutor`지만, 테스트는 `ThreadPoolExecutor`를 넣어서
돌린다. `unittest.mock.Mock`은 진짜 프로세스 경계를 못 넘어가므로(피클링이
안 됨), 스레드 풀을 쓰면 같은 오케스트레이션 로직을 진짜 Mock으로 그대로
검증할 수 있다 — 별도 "테스트용 가짜 실행기"를 새로 안 만들어도 됐다.

---

## Task 8 — 재시도 정책 (일시적 실패 vs 영구적 실패)

**목표**: 다운로드/업로드의 네트워크 오류는 제한된 횟수 자동 재시도, 손상된
파일/미지원 코덱은 재시도 없이 즉시 실패.

**의존성**: Task 2, 4, 5

**만들 것**: `src/setlister/ingest/retry.py` (또는 Task 2/4의 함수에 데코레이터
형태로 통합)

- [x] **RED**: `tests/test_retry.py` (unit) — mock한 다운로드 함수가 2번
      실패 후 3번째에 성공하면 최종적으로 성공 처리되는지, 설정한 최대
      횟수를 넘기면 명확한 실패로 끝나는지, "재시도 대상이 아닌" 예외
      타입(예: 손상된 파일)은 즉시 실패하고 재시도하지 않는지 검증.
- [x] **GREEN**: `retry_with_backoff(func, *, max_attempts, retryable_exceptions,
      backoff_seconds) -> T` + `TransientError` 마커 예외 (`ingest/retry.py`).
- [x] **VERIFY**: `uv run pytest tests/test_retry.py -v` → `uv run pytest -q`.

**구현 메모**:
- 유틸리티만 만들고 끝내지 않고 실제로 `download_youtube_audio`(Task 4)에
  연결했다 — yt-dlp의 stderr에 "timeout"/"connection"/"network" 같은
  키워드가 있으면 `TransientError`, 없으면(예: "video unavailable") 그냥
  `RuntimeError`로 분류한다. 이건 정확한 분류기가 아니라 휴리스틱이라고
  주석에 명시해뒀다 — 실제 실패 사례가 쌓이면 다듬어야 한다.
- `process_youtube_job`(pipeline.py)이 다운로드 단계를
  `retry_with_backoff(..., retryable_exceptions=(TransientError,))`로
  감싸서, 이제 실제로 일시적 실패는 최대 3번까지 재시도하고 영구적 실패는
  즉시 `failed`로 넘어간다.
- `retry_with_backoff`의 방어용 마지막 `raise AssertionError`(루프가
  `max_attempts >= 1`이면 항상 그 전에 return/raise로 끝나므로 도달
  불가능)는 `features/base.py`의 추상 메서드 스텁과 같은 이유로
  `# pragma: no cover` 처리했다.

---

## Task 9 — `GET /jobs/{jobId}` (상태 폴링) + `GET /timeline/{videoId}` (세그먼트)

**목표**: 프론트엔드가 4초 간격으로 폴링할 상태 엔드포인트와, 완료 후 볼
타임라인 엔드포인트를 분리해서 만든다 (SongTamLa-front의 계약).

- `GET /jobs/{jobId}` → `{status, progressText, steps, updatedAt}`.
  `progressText`는 `Source.status`를 사람이 읽을 문장으로 바꾼 것
  (예: `extracting_audio` + 청크 3/12 완료 → `"오디오 추출 중 (3/12)"`).
- `GET /timeline/{videoId}` → `{segments: [...], sourceTitle?, thumbnailUrl?,
  durationSeconds?}`. 이 시점의 `segments[]`는 청크 메타데이터(시작/끝 시각,
  상태)까지이고, 곡 인식 결과는 아직 없다 — 있는 그대로 응답한다.

**의존성**: Task 1, 6, 7

**만들 것**: `jobs.py`에 두 엔드포인트 추가, `JobStatusOut`/`TimelineOut`/
`SegmentOut` 스키마

- [x] **RED**: `tests/test_job_status.py` (integration) — 청크 일부만 완료된
      `Source`를 미리 만들어두고 `GET /jobs/{jobId}`를 조회했을 때 상태와
      `progressText`가 청크 완료 개수를 반영하는지, 존재하지 않는 id는 404인지
      검증.
- [x] **RED**: `tests/test_timeline.py` (integration) — 같은 `Source`로
      `GET /timeline/{videoId}`를 조회했을 때 `segments[]`가 시간순으로 나오는지,
      아직 완료 전 청크는 응답에서 어떻게 표현되는지(전부 포함하되 상태로
      구분 vs 완료분만 포함 — 결정해서 테스트에 명시) 검증.
- [x] **GREEN**: 라우터 + 스키마 구현.
- [x] **VERIFY**: `uv run pytest tests/test_job_status.py tests/test_timeline.py -v`
      → `uv run pytest -q`.

**구현 메모**:
- **선행 리팩터링**: `ChunkRecord`가 원래 시작/끝 시각을 저장하지 않아서
  타임라인을 만들 방법이 없었다. `ingest/ffmpeg.py`의 `extract_and_chunk`가
  `Path` 리스트 대신 `Chunk(path, start_seconds, end_seconds)` NamedTuple
  리스트를 반환하도록 바꾸고, `ChunkRecord`에 nullable
  `start_time`/`end_time` 컬럼을 추가했다 (기존 테스트 픽스처가 시각 없이
  만드는 경우가 있어서 nullable). `pipeline.py`의 `_extract_chunks_and_finish`,
  그리고 이를 mock하던 `test_youtube_pipeline.py`/`test_upload_pipeline.py`도
  같이 갱신. `SourceRecord.updated_at`(onupdate=`func.now()`)도 이때 추가 —
  `JobStatusOut.updatedAt`에 필요.
- **e2e가 실제 버그를 잡았다**: 위 리팩터링 후 전체 검증 순서(§5.1 step 5)를
  따라 `uv run pytest -m e2e`까지 돌렸더니 `test_health_endpoint_responds_over_real_http`가
  타임아웃으로 실패했다. 원인은 이번 작업이 아니라 Task 6의
  `recover_on_startup()` lifespan 연결 — 스키마를 만드는 코드가
  `api/seed.py`(수동 실행 스크립트)에만 있어서, 테이블이 없는 새 DB로
  실제 서버 프로세스를 띄우면 `recover_on_startup()`이 `sources` 테이블을
  조회하다가 그대로 죽는다. 로컬의 오래된 `data/setlister.db`(Task 1 이전,
  User/Source/Chunk 테이블이 생기기 전 파일)로 직접 재현 확인.
  `tests/test_startup_recovery.py`에 실패를 재현하는 RED 테스트를 추가하고
  (기존 테스트는 `recover_on_startup`을 통째로 mock해서 이 경로를 검증한 적이
  없었다), `main.py`의 lifespan에서 `recover_on_startup()` 전에
  `Base.metadata.create_all(engine)`을 호출하도록 GREEN 처리했다 — SQLite +
  마이그레이션 도구 없음이라는 현재 lean-infra 방침(CONTRIBUTING.md §4)과
  일치하고, `create_all`은 멱등이라 매 부팅마다 불러도 안전하다.
- **`progressText`는 tasks.md 예시와 살짝 다르다**: 예시는
  `extracting_audio` 상태에 청크 개수를 붙였지만, 실제 파이프라인에서는
  청크가 `segmenting`으로 넘어간 뒤에만 생긴다(`extracting_audio` 동안은
  아직 없음). 그래서 "상태 텍스트 + 청크가 있으면 (완료/전체) 붙이기"로
  일반화했다 — 지금은 `segmenting`에서만 개수가 붙지만, Task 7의 청크
  처리가 나중에 더 세분화된 상태를 갖게 되면 그대로 확장된다.
- **`steps` 체크리스트**: `queued/downloading/extracting_audio/segmenting`
  4단계 고정 리스트. `done`/`partial`은 전부 완료로, `failed`는 전부
  미완료로 표시한다 — `Source.status`가 실패 시점에 어느 단계였는지 덮어써
  버려서 남아있지 않기 때문 (Phase 1 단순화로 명시).
- **타임라인 세그먼트 포함 범위 결정**: 완료 전 청크도 전부 포함하고
  `status` 필드로 구분하기로 했다 — 폴링 중에도 타임라인이 점진적으로
  채워지는 걸 보여줄 수 있어야 한다는 목표에 맞다.
- **소유권 검사**: 두 엔드포인트 모두 `Source.user_id`가 요청자와 다르면
  (존재하지 않을 때와 동일하게) 404로 응답한다 — 403으로 구분해서 "이
  id는 존재한다"는 정보를 흘리지 않기 위함.

---

## Task 10 — 임시 파일 정리

**목표**: 어느 단계에서 실패하든 원본/청크 오디오 파일이 남지 않게 한다.

**의존성**: Task 2, 4, 5

**만들 것**: `src/setlister/ingest/cleanup.py`

- [ ] **RED**: `tests/test_cleanup.py` (unit) — 정상 완료 시 임시 디렉터리가
      삭제되는지, 처리 중간에 예외가 발생해도(mock으로 강제 발생) `finally`
      경로로 정리되는지 검증.
- [ ] **GREEN**: 컨텍스트 매니저 또는 try/finally 헬퍼 구현, Task 4/5 파이프라인에
      연결.
- [ ] **VERIFY**: `uv run pytest tests/test_cleanup.py -v` → `uv run pytest -q`.

---

## Task 11 — 프론트엔드: 업로드/URL 제출 화면

**목표**: SongTamLa-front처럼 파일 업로드 또는 YouTube URL 입력 중 하나를
골라 제출하는 화면. 제출 성공 시 `jobId`를 받아 상태 화면(Task 12)으로 이동.

**의존성**: Task 4, 5

**만들 것**: `frontend/src/app/submit/page.tsx` (클라이언트 컴포넌트 —
CONTRIBUTING.md의 "인증됨=클라이언트 컴포넌트" 경계에 해당), 필요하면
로직을 `submit-form.tsx` 같은 별도 파일로 분리해 테스트 대상을 명확히 한다.

- [ ] **RED (unit)**: `frontend/src/app/submit/page.test.tsx` (Vitest + RTL) —
      `fetch`를 mock해서: URL 입력 후 제출 시 `POST /jobs/youtube`가 올바른
      바디로 호출되는지, 파일 선택 후 제출 시 `POST /jobs/video`가
      `multipart/form-data`로 호출되는지, 성공 응답의 `jobId`로 상태 화면
      이동이 트리거되는지(라우터 mock), 실패 응답 시 에러 메시지가
      보이는지 검증. (아직 컴포넌트가 없으니 임포트 에러로 RED.)
- [ ] **RED (e2e)**: `frontend/e2e/submit.spec.ts` (Playwright) — 실제 백엔드가
      떠 있는 상태에서 URL을 입력하고 제출하면 실제로 작업이 생성되고 상태
      화면으로 이동하는지 검증 (`/jobs/{jobId}`로 URL이 바뀌는지 정도만 —
      Task 12가 아직 없으면 그 화면 내용까지는 확인 못 함, Task 12 완료 후
      보강).
- [ ] **GREEN**: 폼 구현 (파일 선택 또는 URL 입력, 제출 버튼, 로딩/에러 상태).
- [ ] **VERIFY**: `pnpm test src/app/submit/page.test.tsx` (unit) →
      `pnpm typecheck` → `pnpm test`(전체, 100% 커버리지 게이트) →
      `pnpm test:e2e`(e2e).

---

## Task 12 — 프론트엔드: 작업 상태 폴링 + 타임라인 뷰어

**목표**: `jobId`로 `GET /jobs/{jobId}`를 4초 간격 폴링하다가 `DONE`/`FAILED`가
되면 멈추고, `DONE`이면 `GET /timeline/{videoId}`로 세그먼트 목록을 보여준다.

**의존성**: Task 9, 11

**만들 것**: `frontend/src/app/jobs/[jobId]/page.tsx`

- [ ] **RED (unit)**: `frontend/src/app/jobs/[jobId]/page.test.tsx` — 폴링
      타이머는 `vi.useFakeTimers()`로 제어: 첫 응답이 `PROCESSING`이면
      `progressText`가 보이고 4초 뒤 다시 호출되는지, `DONE` 응답을 받으면
      폴링이 멈추고 `GET /timeline/{videoId}`를 호출해 세그먼트 목록을
      렌더링하는지, `FAILED` 응답이면 폴링이 멈추고 에러가 보이는지 검증.
- [ ] **RED (e2e)**: `frontend/e2e/job-timeline.spec.ts` (Playwright) — 실제
      백엔드로 작업을 하나 제출한 뒤 상태 화면에서 폴링이 실제로 일어나고,
      (스텁 처리기라 곧 완료될 테니) 최종적으로 타임라인 목록이 화면에
      나오는지 검증. Task 11의 submit e2e와 이어붙여 "제출 → 폴링 → 결과"
      전체 흐름을 하나의 시나리오로 확인.
- [ ] **GREEN**: 폴링 로직 + 진행 상태 표시(`progressText`) + 완료 시 타임라인
      렌더링 구현.
- [ ] **VERIFY**: `pnpm test "src/app/jobs/[jobId]/page.test.tsx"` (unit) →
      `pnpm typecheck` → `pnpm test`(전체) → `pnpm test:e2e`(e2e).

**Task 11/12 갱신**: 프론트엔드도 Vitest + React Testing Library로
RED→GREEN→VERIFY를 지키기로 재결정함(이전엔 "브라우저 수동 확인만"으로
정했었으나 뒤집음 — CONTRIBUTING.md 5.6, test-pipeline 스킬에 반영됨).
`async` 서버 컴포넌트가 섞여 있다면 5.6의 예외 처리(로직 분리 +
`v8 ignore`)를 그대로 따른다.

---

## 여기까지 끝나면

`uv run pytest -q` 전체 스위트가 100% 라인+브랜치 커버리지로 통과하고,
`uv run pytest -m e2e -v`도 통과한 상태에서 — 실제로 URL/파일을 제출하면
청크 단위로 오디오가 추출되고, 브라우저에서 업로드부터 타임라인 확인까지
전체 흐름을 눈으로 볼 수 있다.

**여기 포함 안 된 것** (별도 tasks.md로 이어감):
- 노래/토크 실제 분류 모델 연결 (Task 7의 스텁 교체)
- 곡 인식(커버곡 매칭) 연결
- 프론트엔드 업로드/상태 화면
- Stripe 결제 (맨 마지막으로 미루기로 함)
