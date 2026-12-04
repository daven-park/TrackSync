# 082 계약 — 감지 구간 고도화

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙, 라벨 색은 079 `SEGMENT_LEGEND`.
**배치 규칙**: 카드 머리 줄(제목·범례·확대/축소 버튼)은 `flex flex-wrap`, 375px에서 범례·버튼이 다음 줄로. 파형 svg는 `w-full`, 슬라이더 `w-full`. 말풍선은 막대 안에서 좌우로 넘치지 않게 `left`를 5%~95%로 자른다.

## 음량 계산 (`src/setlister/ingest/loudness.py`, 새)

`ingest`는 ML 라이브러리(`numpy` 등)를 import할 수 없다(`tests/test_architecture.py` `test_api_ingest_and_db_do_not_import_ml_libraries` — 서버는 ML 의존성 없이 뜬다, 017).
그래서 음량은 **ingest가 이미 쓰는 ffmpeg**의 `astats` 필터로 잰다(파이썬은 출력만 읽는다).

```python
SILENCE_DBFS = -60.0
RMS_FILTER = (
    f"asetnsamples=n={TARGET_SAMPLE_RATE}:p=0,"
    "astats=metadata=1:reset=1,"
    "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-"
)


def loudness_per_second(path: Path, offset_seconds: float, count: int) -> list[int]:
    """`count` values, one per second starting `offset_seconds` into the wav: 0..100 from RMS dBFS (specs/082)."""


def stitch_loudness(chunks: list[tuple[Path, float, float]]) -> list[int]:
    """(wav, start, end) per chunk in timeline order. Each chunk covers [start, next start) — the overlap goes to the next
    chunk — and the last covers [start, end). Returns ceil(last end) values."""
```
- `loudness_per_second`: `subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", RMS_FILTER, "-f", "null", "-"], capture_output=True, text=True, check=False)`.
  `returncode != 0`이면 `RuntimeError`. stdout에서 `lavfi.astats.Overall.RMS_level=` 줄의 값을 순서대로 읽는다(1초 = 22050표본 프레임 하나, `TARGET_SAMPLE_RATE`는 `ingest/ffmpeg.py`).
  값이 `-inf`·`nan`이면 `SILENCE_DBFS`. 0~100 = `round(min(1, max(0, (dbfs - SILENCE_DBFS) / -SILENCE_DBFS)) * 100)`.
  결과는 `floor(offset_seconds)`번째부터 `count`개(모자라면 0으로 채움).
- `stitch_loudness`: 청크 `i`에서 `count_i = ceil(next_start) - floor(start)`(마지막은 `ceil(end) - floor(start)`)개를 `offset 0`부터 읽어 이어 붙인다. 결과 길이 = `ceil(마지막 end)`.
- 확인한 실제 출력(진폭 1/16 사인 3초): `frame:0 … pts_time:0` 다음 줄 `lavfi.astats.Overall.RMS_level=-27.094175`가 초마다 반복.

## 데이터 (`src/setlister/db/models.py`)

```python
class SourceLoudnessRecord(Base):
    """1-second loudness (0..100) of a job's audio, saved before the audio is deleted (specs/082)."""

    __tablename__ = "source_loudness"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    values: Mapped[list[int]] = mapped_column(JSON)
```

## 저장 (`src/setlister/ingest/pipeline.py` `finalize_source`)

`statuses`를 정한 뒤, `session.commit()` **전에**:
```python
windows = [
    (Path(c.audio_path), c.start_time, c.end_time) for c in chunks
]  # start/end가 None인 청크가 있으면 건너뜀(저장 안 함)
if windows and all(path.is_file() for path, _, _ in windows):
    try:
        values = stitch_loudness(windows)
    except Exception:
        logger.warning("Loudness failed for source %d", source.id, exc_info=True)
    else:
        session.merge(SourceLoudnessRecord(source_id=source.id, values=values))
```
청크가 없거나 파일이 하나라도 없으면 아무것도 하지 않는다(작업 상태에 영향 없음).

## API — `GET /timeline/{jobId}` (변경)

응답에 필드 하나: `loudness: list[int] | None`(alias 그대로 `loudness`). `source_loudness` 행이 있으면 `values`, 없으면 `null`.
스키마 `TimelineOut`에 `loudness: list[int] | None = None`. 그 밖 그대로.

## 프런트 `lib/segments.ts` 추가

```ts
export const SEGMENT_FILL: Record<Segment["label"], string> = {
  singing: "fill-secondary", humming: "fill-secondary/45", talk: "fill-outline", bgm: "fill-surface-container-highest",
};
export const UNCLASSIFIED_FILL = "fill-outline-variant";
export function isLoudness(value: unknown): value is number[]          // 배열이고 모든 원소가 0~100 정수
export function downsampleMax(values: number[], bars: number): number[] // 길이 ≤ bars면 그대로, 아니면 bars개 구간마다 최댓값
export function labelAt(segments: Segment[], time: number): Segment["label"] | null  // start ≤ time < end 인 첫 구간
```

## 작업 화면 (`job-view.tsx`) · 결과 영역 (`result-area.tsx`)

- `Timeline` 타입에 `loudness: number[] | null`. 가드는 `body.loudness === undefined || body.loudness === null || isLoudness(body.loudness)`이고 없으면 `null`로 채운다(기존 테스트 픽스처에 필드가 없어도 통과).
- `ResultArea`에 선택 prop `loudness?: number[] | null`(기본 `null`), `SegmentTimeline`에 `loudness`와 `tracks`를 넘긴다(유튜브·업로드 둘 다). `job-view.tsx`는 `loudness={content.timeline.loudness}`.

## `SegmentTimeline` (`segment-timeline.tsx`) 변경

props 추가(선택, 기존 렌더가 그대로 컴파일되게): `loudness?: number[] | null`(기본 `null`), `tracks?: Track[]`(기본 `[]`). 상태: `zoom: 1 | 2 | 4 | 8`(기본 1), `viewStart: number`(기본 0), `hover: { x: number; time: number } | null`.
- `end = timelineEnd(...)`, `span = end / zoom`, `viewStart`는 `[0, end - span]`로 자른다(배율이 바뀌면 다시 자름). `pct(t) = ((t - viewStart) / span) * 100 + "%"`.

```
section aria-label="감지 구간" (079 그대로) …
├─ 머리 줄 div flex flex-wrap items-center justify-between gap-x-4 gap-y-2
│   ├─ h2 (079 그대로)
│   ├─ ul 범례 (079 그대로)
│   └─ div flex items-center gap-1
│        button BUTTON_OUTLINE_SM aria-label="축소" disabled={zoom === 1}  <ZoomOut aria-hidden className={ICON}/>
│        span text-xs tabular-nums text-on-surface-variant  "{zoom}×"
│        button BUTTON_OUTLINE_SM aria-label="확대" disabled={zoom === 8}  <ZoomIn aria-hidden className={ICON}/>
├─ div flex flex-col gap-1
│   ├─ div data-testid="segment-bar"  relative w-full  (높이: loudness 있으면 h-20, 없으면 h-14; onSeek 있으면 cursor-pointer)
│   │     onClick(onSeek 있을 때): time = viewStart + ((clientX - r.left) / r.width) × span  (0..end로 자름)
│   │     onMouseMove: hover = { x: (clientX - r.left) / r.width (0..1로 자름), time }   onMouseLeave: hover = null
│   │     (이 div 자체에는 aria-hidden을 두지 않는다 — 안에 마커 버튼이 있다)
│   │   ├─ div absolute inset-0 overflow-hidden rounded-lg bg-surface-container   ← 잘리는 내용 (aria-hidden 없음 — 아래 "접근성")
│   │   │   ├─ loudness 있음 → svg role="img" aria-label="음량 파형" viewBox="0 0 {N} 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full"
│   │   │   │     보이는 구간 값 `loudness.slice(floor(viewStart), ceil(viewStart + span))`을 downsampleMax(…, 240) → N개
│   │   │   │     rect 마다: x={i + 0.15} width={0.7} height={h} y={(100 - h) / 2}, h = max(2, v)
│   │   │   │       className = labelAt(segments, 그 막대 가운데 시각)이 있으면 SEGMENT_FILL[label], 없으면 UNCLASSIFIED_FILL
│   │   │   ├─ loudness 없음 → 보이는 구간과 겹치는 구간마다 span aria-hidden="true" absolute inset-y-0 {SEGMENT_LEGEND[label].color} border-r border-surface-container
│   │   │   │       style={{ left: pct(max(start, viewStart)), width: `${(겹침 길이 / span) * 100}%`, opacity: confidence === null ? 1 : 0.45 + 0.55 * confidence }}
│   │   │   └─ 커서 (079 그대로 + aria-hidden="true"): t = clamp(currentTime, 0, end)(079의 0%·100% 자르기 그대로), 그다음 viewStart ≤ t ≤ viewStart + span(양 끝 포함)일 때만 그린다 — 1×에선 항상 보인다
│   │   ├─ 트랙 마커 (잘리지 않는 쪽): 곡명 있고 시작이 보이는 구간 안인 트랙마다
│   │   │     button type="button" aria-label="{title} {formatTimestamp(start, useHours)}"
│   │   │       className={`absolute top-1 z-10 size-2.5 -translate-x-1/2 rounded-full bg-on-surface ring-2 ring-surface-container-lowest ${FOCUS}`}  style={{ left: pct(start) }}
│   │   │       onClick={(e) => { e.stopPropagation(); onSeek?.(start); }}  disabled={!onSeek}
│   │   └─ 말풍선 (hover !== null, 잘리지 않는 쪽): div aria-hidden="true" pointer-events-none absolute -top-1 z-20 -translate-x-1/2 -translate-y-full rounded-md bg-surface-container-highest px-2 py-1 text-xs font-medium whitespace-nowrap text-on-surface
│   │         style={{ left: `${Math.min(95, Math.max(5, hover.x * 100))}%` }}   글자 "{formatTimestamp(hover.time, useHours)} · {라벨 이름 또는 "분류 안 됨"}"
│   └─ 눈금 줄 (079 그대로, 값은 viewStart + span × k/4)
├─ (zoom > 1) input type="range" aria-label="보기 위치" min=0 max={end - span} step={span / 20} value={viewStart}  className="w-full accent-secondary"
├─ 안내 p (079 그대로)
└─ 비율 칸 (079 그대로)
```
- 접근성: 파형 svg는 이름("음량 파형")으로 찾을 수 있어야 하므로 감싸개에는 `aria-hidden`을 두지 않고, 장식인 칸 span·커서·말풍선에 각각 `aria-hidden="true"`를 둔다.
- 막대 높이·말풍선·마커·커서는 모두 보이는 구간 기준.
- `useHours`는 079처럼 `end >= 3600`(배율과 무관).

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
- PRD FR-26 "처리 중 실제 음량(1초 단위)을 저장해 결과 화면에 파형으로 보여 준다".
- ERD `source_loudness`, 계약 색인 `/timeline`(082 `loudness`), DESIGN.md 11장 "분석 결과" 행, 구간 도메인 계약(파형 표시).

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 파형 | 음량 파형(svg 이름) |
| 확대/축소 | 확대 / 축소(버튼 이름) / {n}× / 보기 위치(슬라이더 이름) |
| 마커 | {곡명} {시각}(버튼 이름) |
| 말풍선 | {시각} · {라벨 이름} / 분류 안 됨 |

## 내부 인터페이스
- `loudness_per_second`·`stitch_loudness`·`SILENCE_DBFS`(`ingest/loudness.py`), `SourceLoudnessRecord`(`db/models.py`), `TimelineOut.loudness`.
- `SEGMENT_FILL`·`UNCLASSIFIED_FILL`·`isLoudness`·`downsampleMax`·`labelAt`(`lib/segments.ts`), `SegmentTimeline`의 `loudness`·`tracks`, `ResultArea`의 `loudness`.

(2026-12-05 설계 대조 점검 보완: 확대/축소 아이콘에 크기가 없어 24px로 컸고, 마커가 `h-3 w-3 rounded-b-sm` 검은 네모라 파형 위에서 무거웠다 → 아이콘 `ICON`, 마커는 바탕색 테두리 두른 작은 원.)
