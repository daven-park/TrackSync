# 127 계약 — 채널 이력 비교 목록

## 0. 패키지 배치 (2026-12-28 수정)

- ML 없는 부분(글자 규칙·파서·수집·곡 확인)은 기존 `src/setlister/catalog/`에 둔다. 이 패키지는 numpy·torch 등 ML 라이브러리와 `setlister.api`를 import할 수 없다
  (`tests/test_architecture.py::test_catalog_stays_free_of_ml_libraries_and_the_api`, specs/019 R9).
- numpy를 쓰는 번들 빌더·측정기·CLI는 `src/setlister/recognition/`에 둔다: `recognition/extend.py`(5절), `recognition/history_eval.py`(6절), `recognition/history.py`(7절, `python -m setlister.recognition.history`).
- iTunes 검색은 기존 `setlister.catalog.itunes.ItunesClient.find_track`을 쓴다(US 상점 — KR 상점은 검색에 빈 결과를 준다, 019). 새 HTTP 클라이언트를 만들지 않는다.
- 데이터 타입은 `@dataclass(frozen=True)`. 외부 호출(yt-dlp, iTunes, ffmpeg, CLEWS 임베딩)은 인자로 주입한다. 테스트는 네트워크·torch·ffmpeg 없이 돈다.

## 1. 공통 — `catalog/text.py`

- `norm(value: str) -> str`: NFKC → 소문자 → 한글·가나·한자·영숫자 외 제거.
- `core_title(value: str) -> str`: 끝의 `(feat. …)`·`(Feat …)`·`[…]`·` - …` 꼬리 하나씩 반복 제거 뒤 `norm`. 예: `거리에서 (feat. ASH ISLAND)` → `거리에서`, `To. X` → `tox`.
- `same_artist(a: str, b: str) -> bool`: `norm(a)`·`norm(b)` 둘 다 비어 있지 않고 한쪽이 다른 쪽에 포함.

## 2. 셋리스트 파서 — `catalog/setlist.py`

```python
@dataclass(frozen=True)
class SetlistEntry:
    seconds: int
    title: str
    artist: str | None
    raw: str          # 시각 뒤 글(기호 제거·앞뒤 공백 정리 후), 곡 확인 후보를 만드는 데 쓴다

def parse_setlist(text: str) -> list[SetlistEntry]
```

- 줄 규칙: `^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s+(.+?)\s*$`. 시각은 `h:mm:ss` 또는 `mm:ss`. 그 밖의 줄은 건너뛴다. 결과는 시각 순.
- 나머지 글: 기호 `★☆♥♡` 제거, 앞뒤 공백 정리.
- 깊이 0의 첫 `(`가 있으면 `title` = 그 앞(공백 정리), `artist` = 짝이 맞는 `)`까지의 안쪽(중첩 괄호 유지). 짝이 없으면 괄호 규칙을 쓰지 않는다.
- 괄호가 없으면 첫 ` - ` 앞이 `title`, `artist=None`.
- `artist` 정리: 끝의 `\s*외\s*\d+명`, 끝의 `\.?\s*ver\.?`(대소문자 무시) 제거. 비면 `None`.
- `title`이 비면 그 줄은 건너뛴다.

`raw`는 예: `17:49 Drama(IU) - 공주님` → `Drama(IU) - 공주님`, `02:24:14 그리워하다(비투비) 김뿡 ★` → `그리워하다(비투비) 김뿡`.

| 입력 줄 | seconds | title | artist |
|---|---|---|---|
| `17:49 Drama(IU) - 공주님` | 1069 | `Drama` | `IU` |
| `01:33:29 아픈 건 딱 질색이니까((여자)아이들) - 공주님` | 5609 | `아픈 건 딱 질색이니까` | `(여자)아이들` |
| `02:18:18 OHAYO MY NIGHT (디핵 외 1명) - 너불` | 8298 | `OHAYO MY NIGHT` | `디핵` |
| `02:24:14 그리워하다(비투비) 김뿡 ★` | 8654 | `그리워하다` | `비투비` |
| `04:41:10 밤의 여왕 아리아 - 탬기세` | 16870 | `밤의 여왕 아리아` | `None` |
| `05:37:04 고백(장범준.ver) - 김뿡` | 20224 | `고백` | `장범준` |
| `1:02:55 Yesterday(블락비) - 너불` | 3775 | `Yesterday` | `블락비` |
| `안녕하세요 오늘도 감사합니다` | (건너뜀) | | |

- `is_songlike(entry) -> bool`: `artist is not None` 이거나 `raw`에 ` - `가 있음(하이라이트 시각 댓글과 셋리스트를 가른다).

## 3. 수집기 — `catalog/collect.py`

```python
@dataclass(frozen=True)
class CollectedSetlist:
    video_id: str
    title: str | None
    source: Literal["description", "comment"]
    entries: list[SetlistEntry]

RunYtDlp = Callable[[list[str]], str]   # 표준 출력. 실패는 CollectError

def video_texts(run: RunYtDlp, video_id: str) -> tuple[str | None, list[str]]   # (title, [설명란, 댓글...])
def pick_setlist(texts: list[str]) -> tuple[int, list[SetlistEntry]] | None
def collect(run: RunYtDlp, videos: Sequence[ChannelVideo], exclude: set[str]) -> list[CollectedSetlist]
```

- `video_texts` 명령(정확히): `["yt-dlp", "--skip-download", "--write-comments", "--no-warnings", "--extractor-args", "youtube:max_comments=200,all,0,0;comment_sort=top", "-J", "--", f"https://www.youtube.com/watch?v={video_id}"]`.
  JSON의 `title`, `description`(문자열이면 첫 항목, 아니면 빈 문자열), `comments[].text`(문자열만, 순서 유지).
- `pick_setlist`(수정): 각 글을 `parse_setlist`. `is_songlike` 항목이 5개 이상인 글 중 그 수가 가장 많은 것, 같으면 앞의 것. 반환 항목은 그 글의 **전체** 항목. 없으면 `None`. 인덱스 0이면 `description`.
- `collect`: `exclude`에 든 영상은 부르지 않는다. 한 영상의 `CollectError`는 그 영상만 건너뛴다. 셋리스트가 없는 영상은 결과에 없다.
- 실제 실행기 `run_yt_dlp(args) -> str`: `subprocess.run(..., capture_output=True, text=True, encoding="utf-8", timeout=300, check=False)`, 0이 아니거나 시간 초과면 `CollectError`.
- 영상 목록: `setlister.ingest.channel.recent_streams(channel_url, limit, tab="streams")`에 키워드 인자 `tab: Literal["streams", "videos"] = "streams"`를 더해 명령의 `f"{channel_url}/streams"`를 `f"{channel_url}/{tab}"`로 바꾼다(기존 호출·동작 그대로). 다시보기를 일반 영상으로 올리는 채널이 있다(2026-12-27 실측: 작업 3 채널에는 streams 탭이 없음).

## 4. 곡 확인 — `catalog/resolve.py` (수정)

```python
@dataclass(frozen=True)
class ResolvedSong:
    song_id: str            # f"it{trackId}"
    title: str              # trackName
    artist: str             # artistName
    itunes_track_id: int
    duration_seconds: float # trackTimeMillis / 1000
    preview_url: str
    match: Literal["artist", "title"]   # 가수까지 맞음 / 제목만 맞음

class FindTrack(Protocol):
    def find_track(self, artist: str, title: str) -> ItunesTrack | None: ...

def candidates(entry: SetlistEntry) -> list[tuple[str, str]]   # (artist, title), 시도 순서
def resolve(entry: SetlistEntry, client: FindTrack) -> ResolvedSong | None
```

- `candidates`: 같은 쌍은 한 번만, 빈 제목은 뺀다.
  - `artist`가 있으면(괄호 형식): `[(artist, title), ("", title)]`.
  - 아니고 `raw`에 ` - `가 있으면: `L, R = raw.split(" - ", 1)`, `R = re.split(r"\s{2,}", R)[0].strip()`, `L = L.strip()` → `[(L, R), (R, L), ("", L), ("", R)]`.
  - 그 밖: `[("", title)]`.
- `resolve`: 후보 순서대로 `client.find_track(a, t)`. 결과 `track`(`previewUrl`이 문자열)을 받아들이는 조건:
  `core_title(track.trackName) == core_title(t)` 이고, `a`가 비어 있지 않으면 `same_artist(track.artistName, a)` → `match="artist"`, `a`가 비면 → `match="title"`. 첫 받아들인 곡을 반환, 없으면 `None`.
- `ItunesClient` 생성·호출 간격·오류 처리는 기존 코드 그대로(`ItunesError`는 그 후보만 실패로 보고 다음 후보로).
- T3의 자체 `itunes_search`(KR 상점)는 지운다.

예(테스트 기대값): `사자보이즈 - soda pop  채현찌` → 후보 `[("사자보이즈","soda pop"), ("soda pop","사자보이즈"), ("","사자보이즈"), ("","soda pop")]`.
`Drama(IU) - 공주님`(artist `IU`) → `[("IU","Drama"), ("","Drama")]`.

## 5. 확장 번들 — `recognition/extend.py`

```python
Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]   # recognition.clews.load_embed와 같은 모양
Fetch = Callable[[str, Path], None]     # 미리듣기 주소 → 파일
Decode = Callable[[Path, Path], float]  # 원본 → 22,050 Hz 모노 WAV, 길이(초)

def preview_windows(duration: float) -> list[tuple[float, float]]
def build_bundle(base: Path, output: Path, songs: Sequence[ResolvedSong], *, embed: Embed, fetch: Fetch, decode: Decode, reference_previews: Mapping[int, str], check_songs: int = 3) -> BuildReport
```

- `preview_windows`: `setlister.pipeline.recognition_eval.chunk_windows(duration, window=20, hop=10)`와 같은 규칙(recognition은 pipeline을 import할 수 없어 같은 규칙을 둔다): 길이 < 20이면 `[(0, duration)]`, 아니면 0부터 10초 간격으로 끝이 길이를 넘지 않는 20초 창들, 마지막 창 끝이 길이보다 짧으면 `(duration - 20, duration)`을 더한다(30초 → `[(0,20),(10,30)]`, 29.98초 → `[(0,20),(9.98,29.98)]`, 20초 → `[(0,20)]`). 2026-12-28 수정: 처음 계약은 끝 맞춤 창을 빠뜨려 실제 069 미리듣기(29.98초)에서 재현 검사가 멈췄다(첫 창 코사인 1.0).
- 기존 `catalog.json`의 `itunes_track_id`와 같은 곡, 같은 호출 안의 중복은 넣지 않는다(`skipped_existing`).
- 새 항목: `{"song_id","title","artist","itunes_track_id","duration_seconds","origin": "channel"}` (`match`·`preview_url`은 넣지 않는다). `catalog.json`은 기존 최상위 키를 유지하고 `entries` = 기존 + 새 항목(입력 순서).
- `references.npz`: `raw`(기존 + 새 벡터, float32), `norms`(각 행 L2 노름), `ids`(행별 song_id). 새 곡 하나의 창들은 연속 행.
- 재현 검사: 기존 카탈로그 앞에서부터 `check_songs`곡을 069 방식으로 다시 임베딩(미리듣기 주소는 `reference_previews[itunes_track_id]`에서 찾고, 없으면 그 곡을 건너뛰고 다음 곡으로 채운다. 검사할 곡이 하나도 없으면 `ValueError("no reference previews to check")`)해 같은 song_id 기존 행과 행별 코사인 ≥ 0.999가 아니면 `ValueError("reference method does not reproduce")`로 멈추고 `output`을 만들지 않는다.
- 한 곡의 다운로드·디코딩·임베딩 실패는 그 곡만 `failed`에 넣고 계속.
- 그 밖의 번들 파일(`model/**`, `code/**`, `catalog-search-aliases.json`)은 바이트 그대로 복사. 임시 디렉터리에서 만든 뒤 `output`으로 옮긴다(이미 있으면 `FileExistsError`).
- `output/bundle-hashes.json`: 번들 파일별 SHA-256(`bundle-hashes.json` 자신 제외, `/` 경로, 키 정렬).
- `BuildReport`: `added`, `skipped_existing`, `failed`(song_id 목록), `checked`(재현 검사 곡 수), `min_check_cosine`.

## 6. 측정 — `recognition/history_eval.py`

```python
@dataclass(frozen=True)
class TrackWindow:
    track_id: int
    start: float

def evaluate(*, references: Mapping[str, Bundle], queries: Mapping[int, npt.NDArray[np.float32]], tracks: Sequence[TrackWindow], truth: Sequence[SetlistEntry], thresholds: Sequence[float] = (0.58, 0.65, 0.70, 0.75)) -> dict[str, BundleScore]
```

- `Bundle`: `catalog: list[CatalogSong]`(song_id·title·artist), `raw`, `ids`. 점수는 `recognition.clews.song_scores(normalized(q), normalized(raw), ids)[:3]` — 앱 `ClewsSongRanker.rank`와 같은 규칙.
- 정답 대응: 셋리스트를 시각 순으로 두고 항목 i의 구간 `[t_i - 15, t_{i+1} - 15)`(마지막은 `+ 900`)에 곡 후보 `start`가 들면 그 곡. 어디에도 없으면 정답 없음.
- 곡이 목록에 있음(2026-12-28 수정): 카탈로그에 `core_title`이 같은 곡이 있으면 그 song_id 집합(가수는 보지 않는다). 그중 `same_artist`인 곡이 있는 정답 곡 수를 `artist_confirmed`로 따로 센다.
  이유: 곡 확인이 쓰는 iTunes US 상점은 가수를 영문으로 준다(`디핵`→`D-Hack & PATEKO`, `이문세`→`Lee Moon Sae`). 첫 실측에서 가수 규칙 때문에 맞힌 곡 4개가 오답으로 세어졌다. 같은 제목 다른 곡이 섞일 수 있어 `artist_confirmed`를 함께 본다.
- 적중: 정답 곡의 곡 후보 중 하나라도 1위 song_id가 집합 안이면 `top1`, Top 3 안이면 `top3`(곡 단위).
- `BundleScore`: `songs`(정답 곡 수), `in_catalog`, `artist_confirmed`, `top1`, `top3`, `no_track`(곡 후보가 없는 정답 곡), `wrong_max`(정답이 목록에 없는 곡 후보들의 1위 점수 최댓값, 없으면 `None`),
  `thresholds`: 기준마다 `{"accepted_correct", "accepted_wrong"}` — 곡 후보 단위로 1위 점수 ≥ 기준인 것 중 1위가 정답 집합 안이면 correct, 아니면 wrong(정답 없음 포함).
- 질의 임베딩 계산은 CLI(7절)가 한다: 곡 후보 시작부터 20초를 ffmpeg로 22,050 Hz 모노로 잘라 길이가 19.5~20.05초일 때만 `embed(wav, [(0, 20)])`(앱과 같은 규칙). 범위 밖이면 그 곡 후보는 질의 없음.

## 7. CLI — `recognition/history.py` (`python -m setlister.recognition.history`)

| 하위 명령 | 인자 | 출력 |
|---|---|---|
| `collect` | `--channel URL --limit N [--tab streams\|videos] [--title REGEX] --exclude ID ... --out DIR` | `DIR/setlists.json`(CollectedSetlist 목록). `--title`이 있으면 제목이 정규식과 맞는 영상만 댓글을 받는다 |
| `resolve` | `--setlists FILE --out DIR` | `DIR/resolved.json`(같은 song_id는 한 번, 등장 횟수·`match` 포함), `DIR/unresolved.json`(`raw`별 등장 횟수, 많은 순). 같은 `raw`는 한 번만 확인 |
| `build` | `--base DIR --resolved FILE --output DIR --check-previews FILE` (`{"<itunes_track_id>": "<preview_url>"}` JSON) | 새 번들, 표준 출력에 BuildReport JSON |
| `evaluate` | `--audio FILE --tracks FILE --truth FILE --bundle NAME=DIR ... --out FILE` | 6절 결과 JSON, 표준 출력에 표 |

- `--tracks`: `[{"track_id": int, "start": float}]` JSON. `--truth`: 셋리스트 원문 텍스트(UTF-8).
- 실제 임베더는 `setlister.recognition.clews.load_embed(bundle)`(지연 import), ffmpeg 호출은 `recognition.clews.run_ffmpeg`.
- 모든 파일은 UTF-8, JSON은 `ensure_ascii=False, indent=2`.
