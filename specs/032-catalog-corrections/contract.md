# 032 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 도메인은 [recognition.md](../../docs/contracts/domains/recognition.md).

## API
변경 없음. 외부 API(iTunes)도 019와 같다: 교정 id 조회는 019의 `lookup`(`GET https://itunes.apple.com/lookup?id=<id,…>&country=US|KR`)을 쓴다.

## 내부 인터페이스

```python
# src/setlister/catalog/itunes.py (변경)
OTHER_VERSIONS = (..., "남자키", "여자키", "반주")      # 019 목록 뒤에 더한다. 비 ASCII는 부분 일치(기존 _mark_pattern)

# src/setlister/catalog/build.py (확장)
def load_overrides(path: str | Path) -> dict[str, int | None]
    # 열 chapter,itunes_track_id,note. 값은 정수 또는 "none"(→ None). 열이 다르거나 값이 틀리거나 chapter가 겹치면 ValueError("row N: …"; 1은 헤더).
def stream_tracks(
    cache: Path, wanted: Mapping[str, tuple[str, str]], overrides: Mapping[str, int | None], client: ItunesClient
) -> dict[str, ItunesTrack | None]
    # wanted: 스트림 곡 키 → (artist, title) (main의 `streamed`). 반환 순서·키는 wanted와 같다.
    # 1) overrides의 키가 wanted에 없으면 ValueError. 2) 교정이 없는 키만 기존 `_find_all`(cache/stream.json, find_track).
    # 3) 교정의 id는 cache/overrides.json({trackId: ItunesTrack})에 없는 것만 client.lookup_tracks(ids, country="US") → 안 나온 id만 country="KR".
    #    그래도 없는 id, previewUrl 없는 곡은 ValueError(id를 적는다). 4) 교정 `none` → None. 교정된 곡에는 usable()을 적용하지 않는다.
def main(argv=None, *, client=None) -> None      # 새 인자 --overrides data/catalog_stream_overrides.csv. 스트림 곡은 stream_tracks로 얻는다. 나머지(seed·chart·artist·meta)는 019 그대로.

# src/setlister/catalog/answers.py (새) — catalog 패키지 규칙(httpx·pydantic·stdlib) 그대로
ANSWER_COLUMNS = ("video_id", "start", "end", "chapter", "song_id")
SKIP = "skip"; NONE = "none"
MASHUPS = frozenset({"박재범, Zion. T (Feat. 에리스) - All I Wanna Do × Click Me(Remix ver.)"})   # 스트림 곡 키. 채점에서 뺀다
class AnswerRow(BaseModel):        # frozen, extra="forbid"
    video_id: str; start: float; end: float; chapter: str; song_id: str
class VideoChapters(NamedTuple):   # 한 영상의 정답표 입력
    video_id: str; song_pattern: str; chapters: Sequence[tuple[float, float, str]]      # (start, end, title)
def answer_key(
    videos: Sequence[VideoChapters],
    resolved: Mapping[tuple[str, str], ItunesTrack | None],
    catalog: Sequence[CatalogEntry],
) -> list[AnswerRow]
    # resolved: 스트림 곡 (artist, title) → 해석된 곡(main이 stream_tracks 결과를 이 모양으로 바꾼다).
    # 곡 챕터 = song_pattern에 match(parse_song_chapter, stream_songs와 같은 다듬기). 챕터의 곡 = song_key(artist, title)가 같은 resolved 항목
    # (없으면 ValueError). 챕터 키 f"{artist} - {title}"가 MASHUPS면 skip, 곡이 None이면 none,
    # 아니면 catalog에서 itunes_track_id가 같은 항목의 song_id (없으면 ValueError). 영상·챕터 순서.
def main(argv=None, *, client=None) -> None
    # --manifest data/spike-017/manifest.json --audio data/spike-017/audio --cache data/catalog-build
    # --overrides data/catalog_stream_overrides.csv --catalog data/catalog.csv --out data/spike-017/answers.csv
    # 영상마다 <audio>/<videoId>.info.json의 chapters[{start_time,end_time,title}]를 읽는다. 스트림 곡은 stream_tracks(…)로 해석 — 빌드를 먼저 돌려 캐시가 차 있어야 네트워크를 안 쓴다.
```

- `stream_songs`의 곡명·아티스트 다듬기(`/ …` 꼬리 제거)는 `build.py`의 `parse_song_chapter(pattern, chapter) -> tuple[str, str] | None`로 뽑아 `answers.py`가 같이 쓴다(복사하지 않는다).
- `catalog/`는 httpx·pydantic·stdlib만(019 AC-14가 계속 지킨다).
- 테스트는 실제 네트워크·`data/`를 쓰지 않는다: 가짜 `ItunesClient`, tmp 경로, 작은 인라인 `info.json`.

## 파일

| 경로 | 커밋 | 내용 |
|---|---|---|
| `data/catalog_stream_overrides.csv` | 예 | `chapter,itunes_track_id,note` (교정 16행) |
| `data/spike-017/answers.csv` | 예 | `video_id,start,end,chapter,song_id` (시작·끝은 소수 3자리, 영상 A·B·D 곡 챕터) |
| `data/catalog.csv`, `data/catalog.meta.json` | 예 | 재빌드 결과 |
| `data/catalog-build/overrides.json` | 아니오 (gitignore) | 교정 id 조회 캐시 `{trackId: ItunesTrack}` |
| `data/spike-017/audio/*.info.json` | 아니오 (gitignore) | 챕터 시작·끝의 출처 |

## 실행 (README에 적는다)

```bash
uv run python -m setlister.catalog.build      # 교정 적용 + 카탈로그 재빌드 (캐시 재사용)
uv run python -m setlister.catalog.answers    # 020 정답표 (data/spike-017/answers.csv)
```
