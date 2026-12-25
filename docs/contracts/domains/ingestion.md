# 도메인 계약 — ING 수집

**책임**: 제출된 영상을 오디오 청크로 나눠 처리하고, 작업(job)의 상태를 끝까지 책임진다. 처리 결과의
"내용"(구간·곡)은 SEG·REC 도메인이 채우고, ING는 그 처리기를 언제·어떻게 돌릴지만 안다.
**상태**: 구현됨 (`src/setlister/ingest/`, `api/routers/jobs.py`, `api/routers/timeline.py`), 001~005, 015(구간 저장·병합·후보), 028(썸네일·채널명).

## 용어

| 용어 | 뜻 |
|---|---|
| 작업(Job) = Source | 제출 하나. `jobId` = `videoId` = `sources.id` |
| 청크(Chunk) | 오디오를 10분씩 자른 조각 (다음 청크와 15초 겹침) |
| 처리기(Chunk Processor) | 청크 하나를 받아 결과를 돌려주는 함수. SEG가 제공 (지금은 스텁) |
| 끝 상태 | `done`, `partial`, `failed` — 이후 상태가 바뀌지 않는다 |

## 엔티티

### Source (집합 루트)
필드는 [erd.md](../../erd.md#sources--구현됨-005-028).

상태 전이:
```mermaid
stateDiagram-v2
    [*] --> recording: 라이브 녹화 시작
    recording --> queued: 녹화 파일 있음
    recording --> failed: 녹화 파일이 없거나 비어 있음
    [*] --> queued: 제출 (POST /jobs/*)
    queued --> downloading: YouTube 영상 URL 제출
    queued --> extracting_audio: 업로드 또는 녹화 파일
    downloading --> extracting_audio: 다운로드 완료
    extracting_audio --> segmenting: 청크 기록 완료
    segmenting --> done: 모든 청크 done (002)
    segmenting --> partial: 일부 청크 failed (002)
    segmenting --> failed: 모든 청크 failed (002)
    queued --> failed: 재시작 시 공개된 업로드 원본 없음 (003, 072)
    downloading --> failed: 영구 실패 / 재시도 소진 / 재시작 시 중단 (003)
    extracting_audio --> failed: ffprobe·ffmpeg 실패 / 재시작 시 공개된 업로드 원본 없음 (003, 072)
    done --> [*]
    partial --> [*]
    failed --> [*]
```

불변식
- 상태는 위 화살표로만 바뀐다. 끝 상태에서는 바뀌지 않는다.
- `segmenting`에 들어갈 때 청크 행이 전부 `pending`으로 존재한다.
- 끝 상태가 되면 작업 디렉터리 `data/sources/<id>/`가 남지 않는다 (004). 루트(`DATA_ROOT`)는 환경 변수 `SETLISTER_DATA_ROOT`로 바꿀 수 있고 기본값이 `data/sources`다 — e2e가 개발용 디렉터리를 건드리지 않게 하려는 것 (009).
- 처리 도중 서버가 죽으면 디렉터리는 남겨 둔다 — 재시작 재처리(003)에 필요하다.
- 공개된 업로드 원본이 있으면 `queued` 또는 `extracting_audio`부터 추출을 재실행한다. 용량 확인 전의 수신 파일은 공개하지 않는다 (072).
- 업로드의 선택적 `source_url`은 재생 참조다. 처리 경로와 복구는 `platform=upload`를 따르고 재생 링크에 접근하지 않는다 (073).

### Chunk
필드는 [erd.md](../../erd.md#chunks--구현됨). 상태: `pending → processing → done | failed`.
- `(source_id, chunk_index)`는 유일하다.
- `start_time`/`end_time`은 원본 영상 기준 초. 청크 *i*는 `[i·600, min(i·600 + 615, 길이))`.
- 청크 하나의 실패는 그 청크만 `failed`로 만들고 다른 청크 처리를 막지 않는다.

## 정책 (상수)

| 정책 | 값 | 위치 |
|---|---|---|
| 최대 제출 용량 | 500MB (`FREE_TIER_MAX_BYTES`) | `ingest/size_check.py` |
| 용량 추정 (크기 정보 없을 때) | 길이 × 16KB/s (~128kbps) | 같은 파일 |
| 청크 길이 / 겹침 | 600초 / 15초 | `ingest/ffmpeg.py` |
| 오디오 정규화 | 모노, 22050Hz wav | 같은 파일 |
| 다운로드 재시도 | 최대 3회, 일시적 실패(`TransientError`)만 | `ingest/pipeline.py` |
| 일시적 실패 판단 | yt-dlp stderr에 `timed out`, `timeout`, `connection`, `network`, `temporary failure`, `reset by peer` | `ingest/youtube.py` (휴리스틱) |
| 업로드 수신 단위 | 1MB씩 스트리밍, 누적이 한도를 넘는 순간 중단 | `api/routers/jobs.py` |
| 업로드 제목과 저장 이름 | 제목은 마지막 경로 요소 (005). 원본은 `upload.incoming`에서 수신을 끝낸 뒤 `upload.ready`로 원자적으로 공개 (072) | 같은 파일 |
| YouTube 정보 조회 | `yt-dlp --dump-json` 한 번으로 용량·제목·길이 (005), 썸네일·채널명 (028). 실패하면 422, 작업을 만들지 않는다 | `ingest/size_check.py` |
| YouTube 접수 | 지원하는 단일 영상 주소를 정규화한 뒤 최대 30초 동안 정보를 조회한다. 잘못된 주소 및 조회 실패는 422로 거절한다 (088) | `api/routers/jobs.py`, `ingest/size_check.py` |

### YouTube 조회 실패와 업로드 전환

[작업 접수](../../../src/setlister/api/routers/jobs.py) 중 `YoutubeProbeError`가 발생하면 [제목 조회](../../../src/setlister/ingest/youtube_metadata.py)를 시도한다. `SETLISTER_YOUTUBE_API_KEY`가 있고 영상 ID와 제목을 확인하면 422의 `detail`에 `{"code":"audio_unavailable","title":"영상 제목"}`을 담는다. 키가 없거나 조회가 실패하면 기존 오류 문자열을 유지한다. 두 경우 모두 작업을 만들지 않는다. 영상 제목은 노래 제목과 별개다. [제출 화면](../../../frontend/src/components/submit-panel.tsx)은 오디오를 가져올 수 없을 때 파일 업로드를 제안하며, 제목이 확인된 경우 원래 링크를 재생 주소로 사용할 수 있다.

### 녹화와 분석 대기열

- [모니터 API](../../../src/setlister/api/routers/monitors.py)는 인증한 사용자의 동의를 받아 `POST /monitors`로 YouTube 라이브 녹화를 시작한다. 사용자별 동시 녹화는 한 건이며 중복 요청에는 409를 반환한다.
- `GET /monitors`로 목록을 확인하고 `POST /monitors/{jobId}/stop`으로 중지를 요청한다. 녹화 종료 후 수집한 오디오를 분석한다. 재시작 시 녹화 자체는 이어지지 않는다.
- [분석 대기열](../../../src/setlister/ingest/analysis_queue.py)은 API 프로세스 하나에서 업로드, YouTube, 녹화 종료, 복구 분석을 동시에 최대 두 건 실행한다. 남은 작업은 실행 자리가 날 때까지 기다린다.

## 포트

```python
# 제출 (API 계층이 호출, 백그라운드 진입점은 자기 세션을 연다 — CONTRIBUTING.md 4.1)
def run_youtube_job(source_id: int, url: str) -> None
def run_upload_job(source_id: int, uploaded_path: str | Path) -> None
def process_youtube_job(session: Session, source_id: int, url: str) -> None   # 테스트 가능한 핵심
def process_upload_job(session: Session, source_id: int, uploaded_path: str | Path) -> None

# 청크 처리 — SEG가 처리기를 공급한다 (015)
ChunkProcessor = Callable[[str], list[SegmentSpan]]
    # 인자: 청크 wav 경로. 프로세스 경계를 넘으므로 모듈 최상위 함수여야 하고,
    # 반환값(청크 기준 스팬 목록)도 피클 가능해야 한다. 스텁은 [] (015). DB는 워커가 아니라 메인 프로세스만 쓴다.
def process_chunks(session, chunks, processor=stub_processor, executor_factory=ProcessPoolExecutor) -> None
    # 성공한 청크의 스팬을 영상 기준으로 밀어 그 청크의 이전 구간을 바꿔 저장한다 (015, 같은 트랜잭션)

# 끝 상태 결정 (002)
def finalize_source(session: Session, source: SourceRecord) -> None
    # 구간 병합 + 후보 트랙(015) → 청크 상태로 done/partial/failed 결정 → 한 번에 커밋 → [ML 020] → 정리(004)
def remove_source_dir(source_id: int) -> None
    # DATA_ROOT/<id> 삭제, 없으면 무시 (004). 끝 상태가 정해지는 모든 곳에서 마지막에 부른다

# 복구 (003)
def recover_incomplete_sources(session: Session) -> list[int]
    # 동기: done 아닌 청크 → pending, 청크 전 작업은 공개 원본이 있을 때만 재처리, 재처리할 작업 id 반환
def reprocess_sources(session: Session, source_ids: list[int], *, processor: ChunkProcessor = stub_processor) -> None
def recover_on_startup() -> threading.Thread
    # lifespan이 부른다. 리셋은 동기, 재처리는 데몬 스레드(자기 세션) — 시작은 재처리를 기다리지 않는다
```

## 쿼리 (외부 계약은 기능 계약에)

| 쿼리 | 기능 계약 |
|---|---|
| 작업 상태 `GET /jobs/{jobId}` | [001](../../../specs/001-ingestion-core/contract.md) |
| 타임라인 `GET /timeline/{videoId}` | [001](../../../specs/001-ingestion-core/contract.md), [005](../../../specs/005-video-metadata/contract.md), [012](../../../specs/012-track-api/contract.md), [028](../../../specs/028-video-thumbnail-channel/contract.md) |
| 내 작업 목록 `GET /jobs` | [010](../../../specs/010-job-history/contract.md), [028](../../../specs/028-video-thumbnail-channel/contract.md) |

### 진행 표현 규칙 (화면이 의존)
- `progressText` = 상태 문구 + 청크가 있으면 `(완료 청크 수/전체)`. 녹화 중에는 백엔드가 `실시간 녹화 중`, 화면 배지가 `녹화 중`을 표시한다. 나머지 상태 문구는 다음과 같다.
  `queued` 대기 중, `downloading` 다운로드 중, `extracting_audio` 오디오 추출 중, `segmenting` 분석 중
  (011 이전에는 "처리 중"), `done` 완료, `partial` 부분 완료, `failed` 실패. 프론트엔드 쪽 정의는 `frontend/src/lib/job-status.ts` 하나이고,
  상태 문구를 변경할 때는 백엔드 `_STATUS_TEXT`와 화면 배지를 함께 확인한다.
- `steps` = `대기열 등록 / 다운로드 / 오디오 추출 / 세그먼트 생성` 4단계, **끝난 단계만 `done: true`** (024 — 그 전에는 "현재 단계까지"라
  진행 중인 단계도 ✓였다). `recording`과 `queued`는 전부 false, `downloading` 대기열 등록만, `extracting_audio` 앞 둘, `segmenting` 앞 셋,
  `done`·`partial` 전부 true, `failed` 전부 false.
  > 2026-10-11 025에서 갱신: **업로드 작업(`platform == upload`)은 "다운로드"가 없는 3단계**(대기열 등록 / 오디오 추출 / 세그먼트 생성)다 — 업로드는 다운로드를 거치지 않는다.
  > 같은 규칙(끝난 단계만 true)이라 업로드는 `queued` FFF, `extracting_audio` TFF, `segmenting` TTF, `done`·`partial` TTT, `failed` FFF.
  > YouTube 작업과 `platform`이 null인 작업(005 이전)은 위 4단계 그대로다. 진행 바의 분모는 받은 `steps` 개수다.
- `progress` = `{done, total} | null` — 청크 진행의 구조화된 값(`GET /jobs/{id}`는 024부터, `GET /jobs`는 010부터). 청크가 없으면 null.
  화면은 `progressText` 문자열을 파싱하지 않고 이 값을 쓴다.
- 진행 바(결과 화면): `segmenting`이고 `progress`가 있으면 완료 청크 / 전체 청크, 그 밖의 진행 중 상태는 끝난 단계 수 / 4. `aria-valuenow`·`aria-valuemax`는 화면의 값과 같다.
- 진행률(%) = 완료 청크 / 전체 청크. 청크가 없으면 진행률 없음(null).

## 다른 도메인과의 관계

- IDN: 모든 제출·조회는 로그인 필요, 소유권 404 규칙.
- SEG: `ChunkProcessor`를 공급. ING는 결과를 저장소에 넘기는 시점만 책임진다.
- TRK: 작업이 끝 상태가 될 때 SEG 결과로 트랙 후보를 만든다(015, 끝 상태 결정과 같은 트랜잭션). 트랙 편집은 끝 상태 이후에만 의미 있음.

## 범위 밖

작업 삭제, 우선 처리, 대기열 순번, 처리 시간 예측, Twitch/치지직, 방송자 기기에서 서버로 직접 보내는 실시간 분할 업로드.
