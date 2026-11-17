# 019 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 도메인은 [recognition.md](../../docs/contracts/domains/recognition.md).

## API
변경 없음.

## 외부 API (iTunes)

| 용도 | 요청 | 쓰는 응답 필드 |
|---|---|---|
| 차트 | `GET https://rss.marketingtools.apple.com/api/v2/kr/music/most-played/100/songs.json` (옛 호스트 `rss.applemarketingtools.com`은 301로 여기로 간다 — 새 호스트를 직접 부른다) | `feed.updated`, `feed.results[].id`(곡 id 문자열), `artistId` |
| 곡 정보 | `GET https://itunes.apple.com/lookup?id=<id,…최대 200>&country=KR` (US 스토어 곡은 KR에서 안 나온다 — 검색으로 찾은 stream·seed 곡의 프리뷰는 `country=US`로 다시 받는다, 2026-11-16 실측: 400곡 중 11곡) | `results[]`의 `wrapperType=="track"`: `trackId`, `trackName`, `artistName`, `artistId`, `collectionName`, `trackTimeMillis`, `previewUrl` |
| 아티스트 곡 | `GET https://itunes.apple.com/lookup?id=<artistId>&entity=song&limit=25&country=KR` | 위와 같음 (`wrapperType=="artist"` 첫 행은 버린다) |
| 검색 | `GET https://itunes.apple.com/search?term=<artist title>&media=music&entity=song&limit=10&country=US` | 위와 같음 |

- `country=KR` 검색은 0건이라 쓰지 않는다(2026-11-16 실측). 공백은 `+`(`quote_via=quote_plus`).
- 모든 요청: `User-Agent: setlister/0.1 (+https://github.com/daven-park/TrackSync)`, timeout 30초. 개인 정보(이메일 등)를 넣지 않는다.
- API 요청 사이 3.0초(`API_INTERVAL_SECONDS`). sleep은 주입한다(테스트는 호출만 센다).
- HTTP 오류·JSON 아님은 `ItunesError`로 올린다. 카탈로그 CLI는 그 곡을 `notFound`에 넣지 **않고** 실패로 끝낸다(다음 실행에서 캐시로 이어간다) — 017과 같은 "조회 실패는 부정 캐시하지 않는다".

## 내부 인터페이스

```python
# src/setlister/catalog/models.py (확장)
CatalogOrigin = StrEnum("stream" | "seed" | "chart" | "artist")      # class CatalogOrigin(StrEnum)
class CatalogEntry(BaseModel):          # frozen, extra="forbid"
    song_id: str; title: str; artist: str
    itunes_track_id: int; duration_seconds: float; origin: CatalogOrigin
class ItunesTrack(BaseModel):           # frozen, extra="ignore" — iTunes 응답 한 행
    trackId: int; trackName: str; artistName: str; artistId: int
    collectionName: str = ""; trackTimeMillis: int = 0; previewUrl: str | None = None

# src/setlister/catalog/seed_catalog.py (확장)
CATALOG_COLUMNS = ("song_id", "title", "artist", "itunes_track_id", "duration_seconds", "origin")
def load_catalog(path: str | Path) -> list[CatalogEntry]      # 열이 CATALOG_COLUMNS와 다르면 ValueError(행 번호), 값이 틀리면 ValidationError
def write_catalog(path: str | Path, entries: Sequence[CatalogEntry]) -> None   # duration은 소수 1자리

# src/setlister/catalog/itunes.py (새) — httpx만. numpy·librosa·setlister.api 금지
USER_AGENT = "setlister/0.1 (+https://github.com/daven-park/TrackSync)"
API_INTERVAL_SECONDS = 3.0
LOOKUP_BATCH = 200
MIN_TRACK_SECONDS = 60.0
OTHER_VERSIONS = ("inst", "instrumental", "karaoke", "mr", "remix", "sped up", "slowed", "live", "acoustic ver", "commentary", "語る", "남자키", "여자키", "반주")      # 뒤 셋은 032에서 더했다
class ItunesError(Exception)
def is_other_version(name: str, collection: str, wanted: str) -> bool
    # name/collection(casefold)에 OTHER_VERSIONS 단어가 있고 wanted(casefold)에는 없으면 True. "mr"은 단어 경계로만 본다(`\bmr\b`).
def song_key(artist: str, title: str) -> str
    # casefold → 괄호 () [] 안 제거 → "feat." 이후 제거 → 영숫자·한글·가나·한자만 남김 → f"{artist}|{title}"
def usable(track: ItunesTrack, wanted: str) -> bool
    # previewUrl 있음 ∧ trackTimeMillis ≥ 60000 ∧ not is_other_version(trackName, collectionName, wanted)
class ItunesClient:
    def __init__(self, http: httpx.Client, sleep: Callable[[float], None] = time.sleep) -> None   # 첫 요청 전에는 sleep 안 함
    def chart_track_ids(self) -> tuple[str, list[int]]        # (feed.updated, 곡 id 순서대로)
    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]      # 200개씩, track 행만, 응답 순서
    def artist_tracks(self, artist_id: int) -> list[ItunesTrack]          # limit=25, country=KR, track 행만
    def find_track(self, artist: str, title: str) -> ItunesTrack | None
        # search country=US. 곡명 토큰(2자 이상) 하나 이상이 trackName에 있고 usable(·, title)인 첫 행. 017 scripts/spike_017.py의 search_terms처럼
        # "(Feat. …)"·" / …"를 뗀 질의로 먼저, 결과가 없으면 괄호를 모두 뗀 질의로 한 번 더.
def default_client() -> ItunesClient      # httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True)

# src/setlister/catalog/build.py (새) — 조립은 순수 함수, CLI는 main
TARGET_SIZE = 400
PER_ARTIST = 3
def stream_songs(manifest: Mapping[str, object]) -> list[tuple[str, str]]
    # videos[]마다 rules.song_pattern(정규식, 이름 그룹 artist·title)으로 durations 키와 durationsNotFound를 파싱. 영상·챕터 순서, song_key로 중복 제거.
class Found(NamedTuple):
    track: ItunesTrack; origin: CatalogOrigin; seed: Song | None      # seed: 시드 CSV의 곡(origin=seed일 때) — id와 표기를 준다
def assemble_catalog(found: Sequence[Found], *, target_size: int = TARGET_SIZE, per_artist: int = PER_ARTIST) -> list[CatalogEntry]
    # 입력 순서대로. trackId 또는 song_key(iTunes 표기)가 이미 있으면 건너뛰되, 건너뛴 쪽이 시드 곡이면 먼저 들어간 항목의 song_id·title·artist를 시드 것으로 바꾼다
    # (origin은 처음 출처 그대로; 시드 곡은 항상 시드 id를 가진다). origin=artist는 artistId당 per_artist개까지. target_size에서 멈춤.
    # song_id = seed.song_id or f"it{trackId}". title/artist는 시드 곡이면 시드 표기, 아니면 iTunes 표기. duration = trackTimeMillis/1000.
def main(argv: Sequence[str] | None = None, *, client: ItunesClient | None = None) -> None
    # --manifest data/spike-017/manifest.json --seed data/catalog_seed.csv --out data/catalog.csv --cache data/catalog-build
    # 단계별 결과를 cache 디렉터리 JSON에 저장하고 있으면 다시 쓴다: chart.json, stream.json, seed.json, artists/<artistId>.json.
    # stream 곡은 032 `stream_tracks`(교정 `--overrides data/catalog_stream_overrides.csv`가 있으면 find_track 대신 그 id), seed 곡은 find_track, chart는 lookup_tracks, artist 확장은 (stream, seed, chart 순 첫 등장 artistId)마다 artist_tracks. chart·artist 곡은 `usable(·, "")`로 거른다
    # (찾는 곡명이 없으니 곡명·앨범명에 다른 버전 표시가 하나라도 있으면 제외 — 곡명 자신을 wanted로 넘기면 `X (Sped Up)`이 통과한다).
    # artist 확장은 목표 크기에 닿으면 멈춘다(남은 아티스트는 조회하지 않는다). 조회 결과(곡 없음 포함)는 곧바로 캐시에 쓴다. 곡 없음 = 검색은 성공했고 쓸 곡이 없음.
    # 쓰고 나서 catalog.meta.json: {"builtAt", "chartUpdated", "counts": {origin: n}, "total", "notFound": [{"origin","artist","title"}]}

# src/setlister/features/base.py (확장)
class FeatureExtractor(ABC):
    model: ClassVar[str]        # "이름@버전"; ChromaFeatureExtractor "chroma@0", SyntheticCoverFeatureExtractor "synthetic@0", PrecomputedFeatureLoader "precomputed@0"

# src/setlister/pipeline/build_catalog_index.py (새)
INDEX_SAMPLE_RATE = 22050
def decode_to_wav(source: Path, target: Path) -> None
    # subprocess.run(["ffmpeg","-y","-v","error","-i",source,"-ac","1","-ar","22050",target], capture_output=True, text=True, check=False); 실패 → RuntimeError(stderr)
def download(url: str, target: Path, http: httpx.Client) -> None
class IndexMeta(BaseModel):     # frozen
    model: str; dim: int; builtAt: str; count: int; missing: list[str]     # builtAt = datetime.now(UTC).isoformat(timespec="seconds")
def build_catalog_index(
    entries: Sequence[CatalogEntry], previews: Mapping[str, str],      # song_id → previewUrl (lookup으로 받은 것)
    extractor: FeatureExtractor, out: Path, *,
    fetch: Callable[[str, Path], None], decode: Callable[[Path, Path], None] = decode_to_wav, work_dir: Path | None = None,
) -> IndexMeta
    # 기존 out.meta.json의 model이 extractor.model과 같으면 VectorStore.load로 이어가고 있는 id는 건너뜀. 다르면 새로.
    # 곡마다 tempfile.TemporaryDirectory(dir=work_dir) 안에서 fetch → decode → extractor.extract(Performance(performance_id=song_id, song_id, is_original=True, source_path=wav))
    # → store.add(song_id). 예외(ffmpeg·HTTP·추출)는 missing에 넣고 계속. previews에 없는 곡도 missing. 디렉터리는 곡마다 지워진다.
    # 25곡마다, 그리고 끝에 store.save(out) + meta 저장(이어가기용). 차원은 첫 임베딩에서 정한다.
def main(argv: Sequence[str] | None = None, *, client: ItunesClient | None = None, http: httpx.Client | None = None) -> None
    # --catalog data/catalog.csv --out data/reference_index ; previewUrl은 client.lookup_tracks(모든 itunes_track_id)로 받고, KR에서 안 나온 id는 country="US"로 한 번 더;
    # extractor는 ChromaFeatureExtractor()

# src/setlister/api/seed.py (변경)
DEFAULT_CATALOG = Path("data/catalog.csv")       # load_catalog 사용. data/catalog_seed.csv는 카탈로그 빌드의 입력으로 남는다
```

- 시각은 ISO 8601 UTC 문자열로 쓴다. `UtcDateTime`은 `setlister.api.schemas`에 있어 도메인이 import할 수 없다(CONTRIBUTING.md 3.1).
- `catalog/`는 httpx·pydantic·stdlib만. `pipeline/build_catalog_index.py`는 numpy·librosa(추출기 경유)를 쓴다.
- 테스트는 실제 네트워크·ffmpeg를 쓰지 않는다: httpx `MockTransport`, 가짜 fetch/decode/extractor, `subprocess.run` monkeypatch.

## 파일

| 경로 | 커밋 | 내용 |
|---|---|---|
| `data/catalog.csv` | 예 | R5 열 |
| `data/catalog.meta.json` | 예 | 위 `main`의 meta |
| `data/catalog-build/` | 아니오 (gitignore) | 외부 응답 캐시 |
| `data/reference_index.vectors.npy`, `.ids.json`, `.meta.json` | 아니오 (gitignore) | 임베딩 인덱스 (프리뷰에서 파생, 다시 만들 수 있음) |

## 실행 (README에 적는다)

```bash
uv run python -m setlister.catalog.build                 # data/catalog.csv + meta (처음 약 10분: API 간격 3초)
uv run python -m setlister.api.seed                      # songs 테이블에 적재
uv run python -m setlister.pipeline.build_catalog_index  # data/reference_index.* (프리뷰는 받자마자 지움)
```
