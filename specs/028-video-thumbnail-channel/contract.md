# 028 계약

## API

### `GET /jobs` (변경 — [010 계약](../010-job-history/contract.md))
각 행에 `thumbnailUrl`을 추가한다.
```json
{
  "total": 25,
  "jobs": [
    {
      "jobId": 31,
      "title": "240518 노래방송 다시보기",
      "platform": "youtube",
      "thumbnailUrl": "https://i.ytimg.com/vi/abc/hqdefault.jpg",
      "status": "segmenting",
      "progress": {"done": 2, "total": 5},
      "trackCount": 0,
      "durationSeconds": 15158.0,
      "createdAt": "2026-10-10T12:00:00Z",
      "updatedAt": "2026-10-10T12:03:10Z"
    }
  ]
}
```
| 필드 | 타입 | 설명 |
|---|---|---|
| jobs[].thumbnailUrl | string \| null | yt-dlp `thumbnail` 그대로. 028 이전 작업·업로드 작업은 null |

구현: `api/schemas.py`의 `JobSummaryOut`에 `thumbnail_url: str | None = Field(alias="thumbnailUrl")` 추가
(`platform` 바로 뒤). `api/routers/jobs.py`의 `list_jobs`가 `source.thumbnail_url`을 넘긴다.

### `GET /timeline/{videoId}` (변경 — [005 계약](../005-video-metadata/contract.md))
`thumbnailUrl`을 실제로 채우고(005에서 늘 null이던 자리) `channelName`을 추가한다.
```json
{
  "segments": [ "…" ],
  "sourceTitle": "240518 노래방송 다시보기",
  "platform": "youtube",
  "sourceUrl": "https://www.youtube.com/watch?v=abc",
  "thumbnailUrl": "https://i.ytimg.com/vi/abc/hqdefault.jpg",
  "channelName": "모던 아이돌 채널",
  "durationSeconds": 15158.0,
  "tracks": []
}
```
| 필드 | 타입 | 설명 |
|---|---|---|
| thumbnailUrl | string \| null | yt-dlp `thumbnail`. 005~027 사이엔 늘 null이었다. 028 이전 작업·업로드 작업은 null |
| channelName | string \| null | yt-dlp `uploader`, 없으면 `channel`. 028 이전 작업·업로드 작업은 null |

구현: `api/schemas.py`의 `TimelineOut`에 `channel_name: str | None = Field(default=None, alias="channelName")`
추가(`thumbnail_url` 바로 뒤). `api/routers/timeline.py`의 `get_timeline`이 `source.thumbnail_url`·
`source.channel_name`을 넘긴다.

### `POST /jobs/youtube` (변경 — [005 계약](../005-video-metadata/contract.md))
요청·응답·에러는 005와 같다. 저장되는 `Source`에 `thumbnail_url`·`channel_name`이 추가로 채워진다
(`probe_youtube`가 함께 돌려주는 값, 추가 yt-dlp 호출 없음).

## 내부 인터페이스

```python
# ingest/size_check.py — YoutubeProbe 확장
class YoutubeProbe(BaseModel):  # frozen
    title: str | None
    duration_seconds: float | None
    estimated_bytes: int
    within_limit: bool
    # 028, 기본값 None — 기존에 YoutubeProbe를 직접 생성하던 자리(테스트)가 한 커밋에서 다 깨지지 않게
    thumbnail_url: str | None = None  # yt-dlp `thumbnail`
    channel_name: str | None = None  # yt-dlp `uploader`, 없으면 `channel`
```
`probe_youtube`는 같은 한 번의 `--dump-json` 결과에서 두 값을 더 읽는다. `info.get("uploader") or
info.get("channel")` — `uploader`가 없거나 빈 문자열이면 `channel`을 쓴다.

```python
# db/models.py — SourceRecord 확장 (specs/005의 title/platform/source_url/duration_seconds 옆)
class SourceRecord(Base):
    ...
    thumbnail_url: Mapped[str | None] = mapped_column(default=None)
    channel_name: Mapped[str | None] = mapped_column(default=None)
```

## 화면

### `Thumbnail` — `frontend/src/components/thumbnail.tsx` (새 컴포넌트, 목록 행과 결과 헤더가 공유)
```ts
type Props = { url: string | null; alt: string; width: number; height: number; className?: string };
export function Thumbnail(props: Props): JSX.Element;
export function isHttpsUrl(value: string | null): value is string;  // 신뢰 경계: https:// 만 그린다 (R9)
```
- `url`이 `isHttpsUrl`을 통과하면(= `https://`로 시작) `<img src={url} alt={alt} width={width} height={height}
  loading="lazy" className="rounded-md object-cover" />`. `@next/next/no-img-element`는
  `eslint-disable-next-line`(사유: 외부 썸네일 도메인마다 `next/image`의 `remotePatterns`를 등록하지 않으려는
  의도적 선택, D7)으로 그 줄만 끈다.
- 통과하지 못하면(null, `http://`, `javascript:`, 빈 문자열 등) 중립 placeholder: 같은 width/height의
  `<div aria-hidden="true" className="rounded-md bg-surface-container-highest" />` (깨진 이미지 아이콘 없음).
- `JobList`(목록 행, 64×36px, R6)와 `ResultHeader`(헤더, 120×68px)가 이 컴포넌트를 각자의 크기로 쓴다. 헤더는
  이 컴포넌트를 **호출하지 않는 것**으로 "숨김"을 구현한다(R7 — placeholder 없음은 컴포넌트가 아니라 호출부의
  조건부 렌더링 책임).

### `JobList` 변경 — `frontend/src/components/job-list.tsx` ([010 계약](../010-job-history/contract.md))
- `JobSummary` 타입에 `thumbnailUrl: string | null` 추가, `isJobSummary` 가드도 그만큼 넓힌다.
- 행 마크업 맨 앞에 `<Thumbnail url={job.thumbnailUrl} alt="" width={64} height={36} />`. `alt=""` —
  제목이 바로 옆 텍스트로 이미 있으므로 장식 이미지로 취급(WCAG: 중복 정보는 빈 alt).

### `ResultHeader` 변경 — `frontend/src/components/result-header.tsx` ([011 계약](../011-job-progress/contract.md))
```ts
type Props = {
  // …011의 기존 props…
  thumbnailUrl: string | null;   // 028
  channelName: string | null;    // 028
};
```
- `thumbnailUrl`이 `isHttpsUrl`을 통과하면 제목 위(또는 옆, 좁은 화면에서 제목 위로 쌓임)에
  `<Thumbnail url={thumbnailUrl} alt="영상 썸네일" width={120} height={68} />`. 아니면 아무것도 그리지 않는다
  (컴포넌트 자체를 호출하지 않음 — placeholder 없음).
- `channelName`이 null이 아니면 제목 아래 메타 줄에 채널명을 보인다(플랫폼 배지·길이·상태 문구와 같은 줄,
  `text-on-surface-variant`). null이면 그 `<span>`을 그리지 않는다.

### `JobView` 변경 — `frontend/src/components/job-view.tsx` ([011 계약](../011-job-progress/contract.md))
- `Timeline` 타입에 `thumbnailUrl: string | null`, `channelName: string | null` 추가, `isTimeline` 가드도
  그만큼 넓힌다 (둘 다 `string | null` 체크 — https 여부는 가드가 아니라 `Thumbnail`/`ResultHeader`가 본다).
- `<ResultHeader>` 호출에 `thumbnailUrl={content.timeline.thumbnailUrl}`,
  `channelName={content.timeline.channelName}` 추가.
