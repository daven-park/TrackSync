# 005 계약

## API

### `POST /jobs/youtube` (변경)
- 요청·성공 응답은 001과 같다.
- 에러 추가

  | 상태 | 조건 | 본문 |
  |---|---|---|
  | 422 | yt-dlp가 정보를 못 가져옴 (잘못된 링크, 비공개·삭제 영상, 네트워크 실패 포함) | `{"detail": "could not read the YouTube video"}` |
  | 422 | 크기·길이 모두 알 수 없음 | `{"detail": "could not determine the video size"}` |

### `POST /jobs/video` (변경)
- 요청·응답은 001과 같다. 저장 경로·제목 규칙만 바뀐다:
  - 저장 경로 `data/sources/<id>/upload/<basename>` — `basename` = `PurePath(filename).name`, 비면 `upload`.
  - `sources.title` = `basename`, `sources.platform` = `upload`.

### `GET /timeline/{videoId}` (변경)
```json
{
  "segments": [ … 001과 같음 … ],
  "sourceTitle": "240518 노래방송 다시보기",
  "platform": "youtube",
  "sourceUrl": "https://www.youtube.com/watch?v=abc",
  "thumbnailUrl": null,
  "durationSeconds": 15158.0
}
```
| 필드 | 타입 | 설명 |
|---|---|---|
| sourceTitle | string \| null | 제목 (업로드는 파일명) |
| platform | `"youtube"` \| `"upload"` \| null | 005 이전 작업은 null |
| sourceUrl | string \| null | YouTube만 |
| thumbnailUrl | null | MVP에선 항상 null |
| durationSeconds | number \| null | 처리 전엔 YouTube만 값이 있을 수 있음 |

## 내부 인터페이스

```python
# ingest/size_check.py — check_youtube_size를 대체
class YoutubeProbe(BaseModel):          # frozen
    title: str | None
    duration_seconds: float | None
    estimated_bytes: int
    within_limit: bool

class YoutubeProbeError(Exception):     # 라우터가 422로 바꾼다
    ...

def probe_youtube(url: str) -> YoutubeProbe
```
`check_upload_size`는 그대로. 라우터는 `probe_youtube` 한 번으로 413/422 판정과 메타데이터 저장을 함께 한다.
