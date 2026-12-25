# 087 계약 — 실시간 스트림 모니터

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙(lucide, `aria-hidden`, 아이콘+글자는 `inline-flex`).
**배치 규칙**: 긴 제목은 `min-w-0 truncate`, grid 기본 열은 `grid-cols-1`(086 교훈), 375px 가로 넘침 없음, 본문 `main`에 `break-keep`.

## 데이터 (`src/setlister/db/models.py`)

```python
class SourceStatus(StrEnum):
    RECORDING = "recording"  # 087: a live monitor is still recording -- never in _PIPELINE_STAGES
    # (기존 값 그대로, RECORDING을 QUEUED 앞에 둔다)


class NotificationKind(StrEnum):
    STREAM_SONG = "stream_song"  # 087 (기존 세 값 그대로)


class MonitorStopReason(StrEnum):
    ENDED = "ended"
    STOPPED = "stopped"
    LIMIT = "limit"
    INTERRUPTED = "interrupted"


class StreamMonitorRecord(Base):
    """A live-stream recording that becomes an ordinary job when it stops (specs/087)."""

    __tablename__ = "stream_monitors"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    consented_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    stop_requested: Mapped[bool] = mapped_column(default=False)
    stop_reason: Mapped[MonitorStopReason | None] = mapped_column(_str_enum(MonitorStopReason), default=None)
    detected_segments: Mapped[int] = mapped_column(default=0)
    last_detected_seconds: Mapped[float | None] = mapped_column(default=None)
    ended_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
```
- `recording` 작업: `platform=YOUTUBE`, `source_url`=정규 재생 주소(`canonical_playback_url`), `title`·`channel_name`·`thumbnail_url`은 `probe_live` 값, `duration_seconds` None(전환 뒤 청크 단계가 채운다).
- `ingest/resume.py` `INCOMPLETE_SOURCE_STATUSES`에 `RECORDING`을 넣지 않는다.

## 라이브 (`src/setlister/ingest/live.py`, 새)

```python
MAX_RECORDING_SECONDS = 8 * 60 * 60
CHECK_SECONDS = 600
POLL_SECONDS = 5


class LiveProbeError(Exception):
    """The URL is not a YouTube live that is on air right now. The message is the 422 detail."""


@dataclass(frozen=True)
class LiveProbe:
    title: str | None
    channel_name: str | None
    thumbnail_url: str | None


def probe_live(url: str) -> LiveProbe: ...
def recorder_command(url: str, out_path: Path) -> list[str]: ...
def extract_window(source: Path, start: float, length: float, out_path: Path) -> Path: ...
```
- `probe_live`: `SETLISTER_FAKE_LIVE == "1"`이면 `LiveProbe("E2E 라이브", "E2E 채널", None)`(e2e 전용 — `frontend/e2e/e2e-env.ts`에서만 설정).
  아니면 `subprocess.run(["yt-dlp", "--dump-json", "--no-playlist", url], capture_output=True, text=True, check=False, timeout=60)`.
  returncode≠0·JSON 아님·`TimeoutExpired` → `LiveProbeError("could not read the stream")`. `live_status`가 `"is_upcoming"` → `LiveProbeError("the stream has not started yet")`, `"is_live"`가 아니면 → `LiveProbeError("not a live stream")`.
  값: `title`(문자열), `channel_name` = `uploader` 없으면 `channel`, `thumbnail_url` = `thumbnail`이 `https://`로 시작할 때만.
- `recorder_command`: 실제 `["yt-dlp", "-f", "bestaudio", "--hls-use-mpegts", "--no-part", "--quiet", "-o", str(out_path), url]`;
  `SETLISTER_FAKE_LIVE == "1"`이면 `["ffmpeg", "-nostdin", "-loglevel", "error", "-re", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-c:a", "aac", "-f", "mpegts", str(out_path)]`(끝나지 않는 무음 방송).
- `extract_window`: `subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", f"{start:.3f}", "-t", f"{length:.3f}", "-i", str(source), "-ac", "1", "-ar", str(TARGET_SAMPLE_RATE), str(out_path)], check=True, capture_output=True)` → `out_path`. (`TARGET_SAMPLE_RATE`는 `ingest/ffmpeg.py`의 것.)

## 모니터 작업자 (`src/setlister/ingest/monitor.py`, 새)

```python
def live_path(source_id: int) -> Path:
    """<data root>/<id>/live/live.ts"""


def check_window(
    session: Session,
    source: SourceRecord,
    monitor: StreamMonitorRecord,
    recording: Path,
    start: float,
    end: float,
    processor: ChunkProcessor,
) -> None: ...


def finish_monitor(
    session: Session,
    source: SourceRecord,
    monitor: StreamMonitorRecord,
    reason: MonitorStopReason,
    processor: ChunkProcessor,
) -> None: ...


def run_monitor(
    source_id: int,
    url: str,
    *,
    processor: ChunkProcessor,
    popen: Callable[[list[str]], subprocess.Popen[bytes]] = _start_recorder,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None: ...


def recover_monitors(session: Session) -> list[int]: ...
def recover_monitors_on_startup() -> threading.Thread: ...
```
- `check_window`: `extract_window(recording, start, end - start, <live 폴더>/window.wav)` → `processor(str(window))` → `label == SegmentLabel.SINGING`인 구간만 센다. 1개 이상이면 `monitor.detected_segments += n`, `monitor.last_detected_seconds = start + max(s.start for singing)`, `NotificationRecord(user_id, source_id, kind=STREAM_SONG)` 1개. commit. 창 파일은 지운다. 추출·분류 예외는 잡아서 로그만(녹화는 계속).
- `run_monitor` (BackgroundTasks 진입점, 자기 세션): `live_path(id).parent.mkdir(parents=True, exist_ok=True)`, `process = popen(recorder_command(url, live_path(id)))`, `started = last_check = clock()`, `checked = 0.0`. 기본 실행 함수는 Windows에서만 `CREATE_NEW_PROCESS_GROUP`으로 녹화 그룹을 서버와 분리한다. 반복:
  1. `process.poll()`이 None이 아니면 → `ENDED`.
  2. 모니터를 다시 읽어(`session.refresh`) `stop_requested`면 → `STOPPED`.
  3. `clock() - started >= MAX_RECORDING_SECONDS`면 → `LIMIT`.
  4. `clock() - last_check >= CHECK_SECONDS`면 `recorded = probe_duration(live_path(id))`(`ingest/ffmpeg.py`; 예외면 이번 검사를 건너뜀), `recorded > checked`일 때 `check_window(…, checked, recorded)` 후 `checked = recorded`; `last_check = clock()`. (창의 끝은 벽시계가 아니라 **녹화 파일의 실제 길이** — 2026-12-05 실제 라이브 확인: yt-dlp는 라이브 끝부분의 이전 조각도 받아 20초 녹화가 26초 분량이었다.)
  5. `sleep(POLL_SECONDS)`.
  `STOPPED`와 `LIMIT`일 때 Windows는 녹화 그룹에 `CTRL_BREAK_EVENT`, 그 외는 녹화 프로세스에 `SIGINT`를 보낸다. 그 뒤 `process.wait(timeout=30)`, 시간 초과면 `process.kill()` 후 `process.wait()`(실제 확인: yt-dlp는 SIGINT 뒤 몇 초 안에 끝나지 않을 수 있다. MPEG-TS는 이어 쓰기라 강제 종료해도 파일이 유효하다). 그다음 `finish_monitor(reason)`.
  **실패해도 `recording`에 남지 않는다**(2026-12-05 검토 보완): `popen`이 예외를 던지면(yt-dlp 없음 등) 녹화된 게 없으므로 바로 `finish_monitor(INTERRUPTED)`(→ `failed`); 반복 중 예상 못 한 예외는 로그를 남기고, 프로세스가 살아 있으면 `kill()`·`wait()` 후 `finish_monitor(INTERRUPTED)`(녹화된 만큼 분석). 그렇지 않으면 작업이 `recording`에 남아 서버를 재시작할 때까지 그 사용자는 409로 막힌다.
  `ponytail:` 주석 — 녹화 하나가 BackgroundTasks 스레드 하나를 최대 8시간 쓴다(사용자당 1개라 받아들임, 늘리면 전용 작업자로).
- `finish_monitor`: `monitor.stop_reason = reason`, `monitor.ended_at = now(UTC)`. 녹화 파일이 없거나 0바이트면 `source.status = FAILED`, `notify_job_finished`, commit, `remove_source_dir`.
  아니면 `source.status = QUEUED`, commit, `process_upload_job(session, source.id, recording, processor=processor)`(예외는 그 함수가 실패 처리하고 다시 던진다 — 여기서는 잡아서 로그만).
- `recover_monitors`: `status == RECORDING`인 작업마다 모니터를 찾아 id 목록을 돌려준다(모니터 행이 없으면 작업을 `FAILED`). `recover_monitors_on_startup`: 목록을 데몬 스레드에서 자기 세션으로 `finish_monitor(INTERRUPTED, configured_processor())`. `api/main.py` lifespan에서 `recover_on_startup()` 다음에 부른다.

## API (`src/setlister/api/routers/monitors.py`, 새 — prefix `/monitors`, `main.py`에 `include_router`)

| 메서드·경로 | 인증 | 요청 | 성공 | 오류 |
|---|---|---|---|---|
| `POST /monitors` | 인증 메일 확인(`require_verified_user`) | `{"url": "https://www.youtube.com/watch?v=liveStream1", "consent": true}` | 201 `MonitorOut` | 422 `consent`가 true 아님(`"consent is required"`)·주소 아님(`"invalid YouTube URL"`)·`LiveProbeError` 문구, 409 `"a monitor is already recording"`, 403, 401 |
| `GET /monitors` | 필요 | | 200 `{"items": [MonitorOut…]}` 최신(작업 id 내림차순) 20개 | 401 |
| `POST /monitors/{jobId}/stop` | 필요 | | 202 `MonitorOut`(`stop_requested` 켬) | 404 `"monitor not found"`(없음·남의 것), 409 `"monitor is not recording"`, 401 |

`MonitorOut` (camelCase, `populate_by_name`):
```json
{"jobId": 41, "url": "https://www.youtube.com/watch?v=liveStream1", "title": "노래방송", "channelName": "Ine", "thumbnailUrl": null,
 "status": "recording", "startedAt": "2026-12-05T12:00:00Z", "endedAt": null, "stopReason": null,
 "detectedSegments": 2, "lastDetectedSeconds": 1834.0, "maxSeconds": 28800}
```
- `status` = 작업 상태(`SourceStatus`), `startedAt` = 작업 `created_at`, `stopReason` = `MonitorStopReason | null`.
- 시작 순서: `configured_processor()`(잘못된 분류기 설정은 저장 전에 실패) → 동의 → `canonical_playback_url`(None·ValueError → 422) → 녹화 중 확인(409) → `probe_live`(422) → 작업·모니터 저장 → `background_tasks.add_task(run_monitor, id, url, processor=processor)`.

## 작업·알림 (기존 파일)
- `api/routers/jobs.py`: `_steps()`는 `RECORDING`이면 `finished = 0`(`.index` 전에), `_STATUS_TEXT[RECORDING] = "실시간 녹화 중"`.
- `NotificationOut.kind`는 `NotificationKind` 그대로라 `stream_song`이 나간다(스키마 변경 없음 — 테스트로 확인).

## 프런트

### `lib/job-status.ts`
`JOB_STATUSES` 맨 앞에 `"recording"`, `JOB_STATUS.recording = { label: "녹화 중", className: "text-error" }`. `isFinished`는 그대로.

### `lib/notifications.ts`
`NotificationKind`에 `"stream_song"`, 가드에 추가, `NOTIFICATION_TEXT.stream_song = "실시간 모니터가 노래 구간을 감지했어요"`.

### 결과 화면 (`components/job-progress.tsx`)
`status === "recording"`이면 단계 목록 대신:
```
div role="status" flex flex-col gap-2 rounded-xl border border-outline-variant bg-surface-container-low p-4 text-sm
├─ span inline-flex items-center gap-2 font-medium text-on-surface  <span aria-hidden className="size-2 rounded-full bg-error animate-pulse"/> "실시간으로 녹화하고 있어요"
├─ p text-on-surface-variant "방송이 끝나거나 모니터를 중지하면 이 화면에서 분석이 이어져요."
└─ Link href="/monitor" className={LINK} "모니터 보기"
```

### `lib/monitors.ts` (새)
```ts
export type MonitorStopReason = "ended" | "stopped" | "limit" | "interrupted";
export type Monitor = { jobId: number; url: string; title: string | null; channelName: string | null; thumbnailUrl: string | null;
  status: JobStatus; startedAt: string; endedAt: string | null; stopReason: MonitorStopReason | null;
  detectedSegments: number; lastDetectedSeconds: number | null; maxSeconds: number };
export function fetchMonitors(): Promise<{ kind: "ok"; items: Monitor[] } | { kind: "signedOut" } | { kind: "failed" }>   // 200/401/그 밖
export type StartResult = { kind: "ok"; monitor: Monitor } | { kind: "invalid"; detail: string } | { kind: "busy" } | { kind: "unverified" } | { kind: "failed" };
export function startMonitor(url: string): Promise<StartResult>        // 201/422(detail 문자열)/409/403/그 밖; 본문 { url, consent: true }
export function stopMonitor(jobId: number): Promise<boolean>           // 202 → true
export const STOP_REASON_LABEL: Record<MonitorStopReason, string> = { ended: "방송 종료", stopped: "직접 중지", limit: "8시간 도달", interrupted: "서버 재시작" };
```
`credentials: "include"`, 가드(`isJobStatus` 재사용)로 좁힌다.

### 시작 폼 (`components/monitor-start-form.tsx`, 새, client) — `{ onStarted: () => void }`
```
section aria-label="모니터 시작" {CARD} flex flex-col gap-4 p-4 md:p-6
├─ h2 flex items-center gap-2 text-lg font-semibold  <Radio className="size-5 shrink-0 text-secondary"/> "모니터 시작"
├─ p text-sm text-on-surface-variant "방송 중인 YouTube 라이브 주소를 넣으면 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요."
└─ form aria-label="라이브 모니터 시작" flex flex-col gap-3
     label "라이브 주소" + input(INPUT) type="url" placeholder="https://www.youtube.com/watch?v=…"
     div role="note" flex items-start gap-3 rounded-xl border border-outline-variant bg-surface-container-low p-4 text-sm
       <ShieldAlert className="size-5 shrink-0 text-warning"/>
       div flex flex-col gap-1: span font-medium text-on-surface "본인 방송이나 방송인에게 허락받은 방송만 모니터링하세요"
                                 span text-on-surface-variant "녹화한 오디오는 분석에만 쓰고, 분석이 끝나면 지워요. 한 번에 1개, 최대 8시간까지 녹화해요."
     label inline-flex items-start gap-2 text-sm  <input type="checkbox"/> "본인 방송이거나 허락받은 방송이에요"
     button submit BUTTON_PRIMARY "모니터 시작" (주소가 비었거나 체크 전·보내는 중 비활성)  <Radio className={ICON}/>
     (invalid: detail "not a live stream") p role="alert" text-sm text-error "지금 방송 중인 YouTube 라이브 주소를 넣어 주세요"
     (invalid: "the stream has not started yet") "아직 시작하지 않은 방송이에요. 방송이 시작되면 다시 시도해 주세요"
     (invalid: 그 밖) "YouTube 라이브 주소를 확인해 주세요"
     (busy) "이미 녹화 중인 모니터가 있어요" / (unverified) "이메일 인증을 마치면 모니터를 시작할 수 있어요" / (failed) "모니터를 시작하지 못했어요. 잠시 후 다시 시도해 주세요"
```

### 녹화 카드 (`components/live-monitor-card.tsx`, 새, client) — `{ monitor: Monitor; onStopped: () => void }`
```
section aria-label="녹화 중인 모니터" {CARD} flex flex-col gap-4 p-4 md:p-6
├─ div flex items-center justify-between gap-3
│    span inline-flex items-center gap-2 rounded-full bg-error/10 px-3 py-1 text-sm font-semibold text-error  <span aria-hidden className="size-2 rounded-full bg-error animate-pulse"/> "녹화 중"
│    span font-mono text-sm tabular-nums text-on-surface  "{경과} / {formatTimestamp(maxSeconds, true)}"   (경과 = now − startedAt, 1초마다, formatTimestamp(…, true))
├─ div min-w-0: p truncate text-lg font-semibold {title ?? "제목 없음"} · p truncate text-sm text-on-surface-variant {channelName}
├─ div role="progressbar" aria-label="녹화 시간" aria-valuemin=0 aria-valuemax={maxSeconds} aria-valuenow={경과 초}  h-2 rounded-full bg-surface-container > div h-full rounded-full bg-secondary style width %
├─ dl grid grid-cols-2 gap-3 text-sm
│    div rounded-lg bg-surface-container-low p-3: dt text-on-surface-variant "감지한 노래 구간" · dd text-2xl font-bold tabular-nums {detectedSegments}개
│    div …: dt "마지막 감지" · dd font-mono text-lg tabular-nums {lastDetectedSeconds === null ? "아직 없음" : formatTimestamp(v, true)}
├─ p text-xs text-on-surface-variant "노래 구간은 10분마다 확인해요. 감지하면 알림으로 알려 드려요."
└─ button type="button" BUTTON_OUTLINE "중지하고 분석" <Square className={ICON}/>  → stopMonitor(jobId) → true면 onStopped(), false면 p role="alert" text-error "중지하지 못했어요. 잠시 후 다시 시도해 주세요"; 보내는 중 비활성
```

### 모니터 화면 (`app/monitor/page.tsx` + `components/monitor-board.tsx`, 새)
page: `main mx-auto flex w-full max-w-4xl flex-col gap-6 p-4 break-keep md:p-8` > h1 "실시간 스트림 모니터" + p text-on-surface-variant "유튜브 라이브를 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요." + `<MonitorBoard/>`.
MonitorBoard(client): 마운트 때 `fetchMonitors`, 녹화 중(`status === "recording"`)이 있으면 5초마다 다시 부른다(언마운트 시 정리).
```
loading   → p text-sm text-on-surface-variant "모니터를 불러오는 중"
signedOut → p "로그인하면 라이브를 모니터할 수 있어요" + Link /login {LINK} "로그인"
failed    → p role="alert" text-error "모니터를 불러오지 못했어요"
ok        → 녹화 중 있으면 <LiveMonitorCard monitor onStopped={reload}/>, 없으면 <MonitorStartForm onStarted={reload}/>
            section aria-label="지난 모니터" flex flex-col gap-3
              h2 text-lg font-semibold "지난 모니터"
              (녹화 중이 아닌 것 0개) p text-sm text-on-surface-variant "아직 모니터한 방송이 없어요"
              ul {CARD} divide-y divide-outline-variant: li flex items-center gap-3 p-4
                 div min-w-0 flex-1: p truncate font-medium {title ?? "제목 없음"} · p text-xs text-on-surface-variant "{startedAt 날짜 YYYY.MM.DD HH:mm} · {stopReason ? STOP_REASON_LABEL : JOB_STATUS[status].label}"
                 (status failed) span shrink-0 text-sm text-error "녹화된 내용 없음"
                 (그 밖) Link href=`/jobs/${jobId}` className={`${BUTTON_OUTLINE_SM} shrink-0`} "결과 보기"
```
사이드바 `/monitor` 링크의 `prefetch={false}`는 그대로 둔다.

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
PRD FR-33, ERD(`stream_monitors`·`recording`·`stream_song`), 계약 색인 3경로, DESIGN.md 11장 "실시간 스트림 모니터" 행, README에 모니터 안내(yt-dlp 라이브 녹화, 8시간·1개).

## 사용자 문구
위 트리의 문구를 그대로 복사한다.
