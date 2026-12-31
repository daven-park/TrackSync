# 139 계약

## 1. 출처값과 여러 해석 파일 (`catalog/resolve.py`, `recognition/extend.py`, `recognition/history.py`)

- `ResolvedSong`에 마지막 필드 `origin: Literal["channel", "chart", "artist"] = "channel"`.
- `build_bundle`은 새 항목의 `"origin"`에 `song.origin`을 쓴다(지금은 `"channel"` 고정).
- `history build --resolved PATH`를 여러 번 받는다(`action="append"`, 최소 1개). 파일 순서대로 이어 붙여 `build_bundle`에 넘긴다.
  각 파일 항목의 `count` 같은 여분 키는 지금처럼 무시한다.

## 2. 노래방·iTunes 차트 (`src/setlister/catalog/charts.py` 새 파일)

```python
TJ_CHART_URL = "https://www.tjmedia.com/legacy/api/topAndHot100"
TJ_GENRES = ("1", "2", "3")  # 가요, 팝, J-POP
KY_CHART_URL = "https://kysing.kr/popular/"
KY_PERIODS = ("", "w", "m", "y")
REQUEST_INTERVAL_SECONDS = 1.2


@dataclass(frozen=True)
class ChartRow:
    title: str
    artist: str


def tj_chart_rows(body: bytes) -> list[ChartRow]:
    """API 응답 JSON. resultCode가 "99"가 아니면 []. items의 indexTitle·indexSong에서 ​와 앞뒤 공백 제거."""


def ky_chart_rows(html: str) -> list[ChartRow]:
    """<span title="곡명" class="tit">…</span> 바로 다음 <span title="가수" class="tit mo-art"> 쌍을 순서대로. HTML 엔티티는 html.unescape."""


def month_ranges(first: date, today: date) -> list[tuple[str, str]]:
    """first가 속한 달부터 today의 지난달까지 ("YYYY-MM-01", "YYYY-MM-말일")."""


def chart_setlist(rows: Sequence[ChartRow], video_id: str = "charts") -> CollectedSetlist:
    """(title, artist) 처음 나온 순서대로 중복 제거, SetlistEntry(seconds=i, title=title, artist=artist, raw=f"{title}({artist})")."""
```

- `CollectedSetlist.source`의 Literal에 `"chart"`를 더한다(`catalog/collect.py`).
- 요청 함수(HTTP)는 `history.py`에 두고 주입한다. TJ는 `POST`(form: `chartType=TOP`, `searchStartDate`, `searchEndDate`, `strType`), KY는 `GET ?period=`. User-Agent는 기존 `USER_AGENT`.
- iTunes 한국 차트: `client.chart_track_ids()` → `client.lookup_tracks(ids, country="KR")` → `ChartRow(trackName, artistName)`.

## 3. `history charts`

```
history charts --out OUT --tj-from YYYY-MM [--no-ky] [--no-itunes]
```

- TJ: `month_ranges(tj-from, 오늘)` × `TJ_GENRES` 요청, KY: `KY_PERIODS` 요청, iTunes 차트 1번. 모든 요청 사이 `sleep(REQUEST_INTERVAL_SECONDS)`(주입 가능).
- 한 요청이 실패(HTTP 오류·JSON 오류)하면 경고 로그 후 그 요청만 건너뛴다.
- `OUT/setlists.json` = `[asdict(chart_setlist(모든 행))]`(출처 `"chart"`). 요약 출력 `{"tj": 행 수, "ky": 행 수, "itunes": 행 수, "unique": 고유 곡 수}`.
- `history resolve --origin chart`일 때는 `is_not_song`을 적용하지 않는다(차트 곡명에는 "(드라마 OST)"처럼 OST·OP가 들어가는 정상 곡이 많다 — 2026-12-31 실제 수집에서 121줄이 빠졌다). 다른 출처는 지금처럼 적용한다.
- 이 파일을 `history resolve`에 넣으면 줄마다 가수가 있으므로 137 가수 확인 경로로 해석된다. 해석 결과 곡의 `origin`은 `chart`로 둔다: `history resolve --origin chart`(기본 `channel`)를 더한다.

## 4. `history collect --video`

- `--channel`과 `--video ID`(여러 번) 중 하나는 꼭 있어야 한다(둘 다 없으면 argparse 오류 2). `--video`면 채널 목록을 읽지 않고 `ChannelVideo(video_id, None, f"https://www.youtube.com/watch?v={video_id}", None, None)`들로 `collect`(`ChannelVideo`의 필드는 `video_id, title, url, thumbnail_url, duration_seconds` — `collect`는 `video_id`만 쓴다).
- `--exclude`는 두 경우 모두 적용한다. `--title`·`--limit`·`--tab`은 `--channel`일 때만 쓴다(`--limit`은 `--channel`일 때만 필수).

## 5. `history artists`

```
history artists --resolved PATH [--resolved PATH ...] --out OUT [--per-artist 25]
```

1. 입력 해석 파일들의 `match == "artist"` 곡의 iTunes 번호로 `lookup_tracks(ids, country="US")`를 해 `artistId`를 모은다(처음 나온 순서, 중복 제거).
2. 가수마다 `client.artist_tracks(artist_id)`(한국 상점) 중 `track.artistId == artist_id`·`isinstance(previewUrl, str)`·`usable(track, "")`인 곡을 처음부터 `per-artist`개.
3. 모은 곡 번호로 `lookup_tracks(ids, country="US")` 해 미국 이름을 얻는다(없으면 한국 이름).
4. `OUT/resolved.json` = `ResolvedSong(f"it{id}", 한국곡명, 한국가수, id, 길이, preview, "artist", 미국곡명, 미국가수, origin="artist")` 목록. 요약 `{"artists": n, "songs": n}`.
- 요청 사이 쉬기는 `ItunesClient`의 기존 간격을 따른다.
