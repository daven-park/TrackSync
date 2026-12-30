# 123 Dev 곡명 추천 활성화 계약

093(`recognize_candidates`·`SongRanker`·`RankedSong`·`RecognitionStats`), 095(`RecognitionRuntime`·`RuntimeReport`), 100(`IsolatedSongRanker`),
102(`RecognitionFacts`·`RuntimeFacts`), 109(`recognition_facts`), 122(`open_song_recognition`·두 단계 finalize)는 아래에 적은 것 말고는 바꾸지 않는다.
071 확정 API(`POST .../confirm-suggestion`)와 그 동작은 그대로다.

## 1. 의존성 — `pyproject.toml`, `uv.lock`, `deploy/backend.Dockerfile`

세 패키지를 **기존 `ml` 그룹 끝에** 정확한 버전으로 더한다. 별도 그룹을 만들지 않는다:
`tests/test_architecture.py::test_ml_libraries_live_in_the_ml_dependency_group`이 기본 그룹을 `["dev", "ml"]`로 고정하고,
ML 라이브러리는 `ml` 그룹에 둔다(CONTRIBUTING.md 3.1). Dev 이미지는 이미 `--group ml`을 설치한다.

```toml
ml = [
    "librosa>=1.0.0",
    "numpy>=1.26",
    "torch>=2.15.0",
    "panns-inference>=0.1.1",
    # CLEWS song suggestions (specs/123), pinned to the 033/070 research environment.
    "nnAudio==0.3.3",
    "einops==0.8.0",
    "omegaconf==2.3.0",
]
```

- `uv.lock`은 `uv lock`으로만 갱신한다. 추가되는 패키지는 이 셋과 `antlr4-python3-runtime`(omegaconf 의존)뿐이고 기존 버전은 바뀌지 않는다.
- `backend.Dockerfile`의 `uv sync` 줄은 그대로이고, 두 번째 `RUN`의 확인 줄에 `import nnAudio, einops, omegaconf`를 더한다:
  `.venv/bin/python -c "from importlib.metadata import version; assert version('yt-dlp') == '2026.8.19'; import yt_dlp_ejs, nnAudio, einops, omegaconf"`.
- `.dockerignore`·릴리스 아카이브(`release.yml`)는 바꾸지 않는다. 서비스 경로는 `scripts/`가 필요 없다.

## 2. 번들 규칙 — `src/setlister/recognition/bundle.py` (새 파일)

`scripts/recognition_bundle.py`의 상수와 `verify_bundle`을 **글자 그대로** 옮긴다.

```python
THRESHOLD = 0.5815728306770325
MODEL_COMMIT = "517de18676e08799b51c6597a0f2af61f7a70799"
MODEL_ID = "clews_raw@045"
FILE_HASHES: Mapping[str, str] = MappingProxyType({...})  # 연구 파일의 8개 항목, 같은 순서·값
CATALOG_SHA256 = FILE_HASHES["catalog.json"]


def verify_bundle(root: Path, hashes: Mapping[str, str] | None = None) -> None: ...
```

- `verify_bundle`: `hashes`가 None이면 이 모듈의 `FILE_HASHES`를 호출 시점에 읽어 쓴다. `hashes` 순서대로 열어 SHA-256을 비교한다. 없는 파일은 `open`의 `FileNotFoundError`가 그대로 올라간다.
  다르면 `ValueError(f"SHA-256 mismatch for {relative}")`. 그 뒤 `root / "code"` 아래 모든 파일 중 `hashes`에 없는 것이 있으면
  `ValueError(f"Unexpected files in the model code: {sorted(extras)}")`.
- `scripts/recognition_bundle.py`는 상수 정의를 지우고 `from setlister.recognition.bundle import FILE_HASHES, MODEL_COMMIT, THRESHOLD`로 같은 객체를 내보낸다.
  `verify_bundle`은 **자기 모듈의 `FILE_HASHES`를 넘기는 한 줄 래퍼**로 남긴다:
  `def verify_bundle(root: Path) -> None: package_verify_bundle(root, FILE_HASHES)`(`from setlister.recognition.bundle import verify_bundle as package_verify_bundle`).
  기존 `tests/test_recognition_bundle.py`가 스크립트 모듈의 `FILE_HASHES`만 바꿔 끼우므로, 래퍼가 그 이름을 호출 시점에 읽어야 한다(2026-12-26 T2 STOPPED에서 확인).
  `publish_bundle`·`main`은 그대로 남는다. `FILE_HASHES`가 `MappingProxyType`이라도 `publish_bundle`의 반복·`in`·`.keys()`는 그대로 동작한다.
- 이 모듈은 numpy·torch를 import하지 않는다.

## 3. CLEWS 순위기 — `src/setlister/recognition/clews.py` (새 파일)

연구 `scripts/local_recognition.py`(`_make_ranker`·`BundleSongRanker`·`load_embed`)와 `scripts/raw_045_adapter.py`(`raw_adapter`의 CPU 경로),
`scripts/spike_033.py`(`normalized`)의 **서비스에 필요한 부분만** 옮긴다. 수치 동작(샘플레이트, 시드 33, shingle 길이, 정규화, 동점 처리)은 바꾸지 않는다.

```python
type Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]
type RunCommand = Callable[[list[str]], None]


def normalized(vectors: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]: ...
def run_ffmpeg(
    command: list[str],
) -> None: ...  # subprocess.run(command, capture_output=True, timeout=40, check=True)
def load_embed(bundle: Path) -> Embed: ...


class ClewsSongRanker:
    def __init__(self, bundle: Path, embed: Embed, *, run: RunCommand = run_ffmpeg) -> None: ...
    @property
    def model(self) -> str: ...  # MODEL_ID
    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...


def load_suggest_ranker(bundle: Path) -> SongRanker: ...  # ClewsSongRanker(bundle, load_embed(bundle))
```

- `normalized`: 2차원·비어 있지 않음·전부 유한이 아니면 `ValueError("an embedder must return a finite, non-empty (chunks, dimensions) array")`.
  아니면 행마다 `max(norm, 1e-12)`로 나눈 float32.
- `ClewsSongRanker.__init__`: `np.load(bundle / "references.npz", allow_pickle=False)`의 `raw`를 `normalized`, `ids`를 `list[str]`로.
  `catalog.json`의 `entries`를 `list[CatalogEntry]`로 검증해 `song_id → Song(song_id, title, artist)`. `threading.Lock` 하나.
- `rank(audio, start)`:
  1. 임시 디렉터리의 `window.wav`로 `run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(start), "-t", str(RECOGNITION_WINDOW_SECONDS), "-i", str(audio), "-vn", "-ac", "1", "-ar", "22050", str(clip)])`.
     `RECOGNITION_WINDOW_SECONDS`는 `setlister.recognition.candidates`의 값(20.0)이다.
  2. `wave`로 읽은 길이가 `19.5 <= d <= 20.05`가 아니면 `[]`.
  3. 잠금 안에서 `raw = embed(clip, [(0.0, min(d, RECOGNITION_WINDOW_SECONDS))])`.
  4. `raw.shape != (1, references.shape[1])`이거나 비유한 값이 있거나 전부 0이면 `[]`.
  5. `song_scores(normalized(raw), references, ids)[:3]`을 `RankedSong(song=songs[id], score=score)` 목록으로.
     `song_scores`는 **clews.py 안의 모듈 함수**로 `setlister.pipeline.recognition_eval.song_scores`와 글자 그대로 같은 규칙이다
     (`(query @ references.T).max(axis=0)`, 곡별 최댓값, `(-score, song_id)` 정렬). recognition은 `setlister.pipeline`을 import할 수 없다
     (`tests/test_recognition_facts.py::test_adapter_imports_and_dependency_direction`, 2026-12-26 T3 STOPPED).
- `load_embed(bundle)` — CPU 전용(장치 인자 없음). torch·librosa·omegaconf는 **이 함수 안에서** import한다.
  1. `OmegaConf.load(bundle / "model/configuration.yaml")`를 `OmegaConf.to_container(..., resolve=True)`로 바꿔 `data.samplerate`(int)와 `model`(dict)을 꺼낸다.
  2. `sys.dont_write_bytecode = True`인 동안 `str(bundle / "code")`를 `sys.path` 맨 앞에 **없을 때만** 넣고 `importlib.import_module("models.clews")`. 끝나면 `dont_write_bytecode`를 원래 값으로.
  3. `model = module.Model(OmegaConf.create(model_config), sr=samplerate)`. `state = torch.load(bundle / "model/checkpoint_best.ckpt", map_location="cpu", weights_only=False, mmap=True)`.
     `state["model"]`이 `dict[str, torch.Tensor]`가 아니면 `TypeError("CLEWS checkpoint has no model weights")`. `model.load_state_dict(weights)`, `torch.set_num_threads(2)`, `model.float().eval()`.
  4. 돌려주는 `embed(wav, windows)`: `librosa.load(wav, sr=samplerate, mono=True)`. `torch.inference_mode()` 안에서 창마다 `torch.manual_seed(33)`,
     `clip = audio[round(start*sr):round(end*sr)]`(float32, 비면 `ValueError("empty CLEWS window")`), `length = (len(clip) + 0.5) / sr`,
     `output = model(torch.from_numpy(clip).unsqueeze(0), shingle_len=length, shingle_hop=length)`. 텐서가 아니면 `TypeError("official CLEWS did not return a tensor")`.
     `values = output.cpu().numpy().reshape(-1, output.shape[-1])`(float32)가 `(1, 1024)`이고 유한이 아니면 `ValueError("CLEWS returned an unexpected embedding")`. 결과는 `np.stack(vectors).astype(np.float32)`.
- `load_suggest_ranker`는 모듈 최상위 함수다(100 spawn 자식이 이름으로 가져온다).
- 연구 경로는 바꾸지 않는다: `scripts/local_recognition.py`(`load_suggest_ranker`·`BundleSongRanker`·`load_embed`·`make_*`)와 `raw_045_adapter.py`는 그대로 남는다.
  서비스는 더 이상 이 스크립트를 부르지 않는다. 기존 `tests/test_local_recognition_launcher.py`가 연구 `load_suggest_ranker`를 그대로 검증하므로 위임하지 않는다(2026-12-26 T3 STOPPED).

## 4. 서비스 연결 — `src/setlister/recognition/service.py`

122 1절에서 `SCRIPTS_DIR`·`_include_scripts`와 `importlib`·`sys` 사용을 지운다.

```python
from setlister.recognition.bundle import verify_bundle


def load_bundle_ranker(bundle: Path) -> SongRanker:
    from setlister.recognition.clews import load_suggest_ranker

    return load_suggest_ranker(bundle)
```

- `clews`(numpy 최상위 import)는 **함수 안에서만** import한다. API·ingest를 import해도 numpy가 올라오지 않아야 한다
  (`tests/test_architecture_runtime.py::test_api_and_ingest_import_without_ml_libraries`, 2026-12-26 T3 STOPPED).
- `load_bundle_ranker`는 모듈 최상위 함수다(100 spawn 자식이 이름으로 가져온다).
- `open_song_recognition`의 동작·환경 변수·오류 문구는 그대로다(`verify=verify_bundle`, `IsolatedSongRanker(load_bundle_ranker, ...)`).

## 5. 추천 점수 — DB·저장·API

### 5.1 칸 — `src/setlister/db/models.py`, `src/setlister/db/upgrade.py`(새 파일), `src/setlister/api/main.py`

```python
class TrackSuggestionRecord(Base):
    ...
    rank: Mapped[int]
    score: Mapped[float | None]  # cosine, specs/123. 123 이전 행은 NULL


ADDED_COLUMNS: tuple[tuple[str, str, str], ...] = (("track_song_suggestions", "score", "REAL"),)


def add_missing_columns(
    engine: Engine, columns: Sequence[tuple[str, str, str]] = ADDED_COLUMNS
) -> list[str]: ...
```

- `add_missing_columns`: 표마다 `inspect(engine).get_columns(table)`로 칸 이름을 읽어, 표가 있고 칸이 없을 때만
  `ALTER TABLE {table} ADD COLUMN {column} {sql_type}`(NULL 허용, 기본값 없음)을 한 트랜잭션(`engine.begin()`)에서 실행한다. 표가 없으면 건너뛴다(`create_all`이 새로 만든다).
  추가한 `"{table}.{column}"` 목록을 돌려준다. 이름은 이 상수에서만 오므로 SQL 문자열 조합을 허용한다(사용자 입력 없음).
- `main.lifespan`: `Base.metadata.create_all(bind=engine)` **바로 뒤**에 `add_missing_columns(engine)`. 추가가 있으면 `logger.info("Added columns: %s", ", ".join(added))`.

### 5.2 저장 — `src/setlister/recognition/candidates.py`, `src/setlister/tracklist/service.py`

```python
def save_track_suggestions(
    session: Session, track: TrackRecord, songs: list[Song], scores: Sequence[float] | None = None
) -> None: ...
```

- `scores`가 있으면 `len(scores) == len(songs)`이어야 한다(아니면 `ValueError("scores must match songs")`). rank `i`의 `score = scores[i-1]`, 없으면 `None`.
- `candidates._top_songs`는 `list[RankedSong]`(곡 ID 중복 제거·첫 등장 유지, 최대 `top_k`)을 돌려주고,
  `recognize_candidates`는 `save_track_suggestions(session, track, [r.song for r in top], [r.score for r in top])`를 부른다.
  점수는 `float(score)`로 저장한다(비유한 값은 순위기가 이미 거른다).
- 연구 경로 `pipeline._recognize_local_candidates`의 `save_track_suggestions` 호출은 바꾸지 않는다(점수 없음 → NULL).

### 5.3 API — `src/setlister/api/schemas.py`

```python
class TrackSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    title: str
    artist: str
    score: float | None = None
    low_confidence: bool = Field(default=False, alias="lowConfidence")

    @model_validator(mode="after")
    def flag_low_confidence(self) -> Self:
        self.low_confidence = (
            self.score is not None and self.score < THRESHOLD
        )  # setlister.recognition.bundle
        return self
```

- `@computed_field` + `@property`는 mypy `prop-decorator`로 막혀 쓰지 않는다(2026-12-26 T5 STOPPED). 입력에 `lowConfidence`가 와도 검증 뒤 점수로 다시 계산한다.

- 응답 JSON 키는 `score`·`lowConfidence`다. `score: null`도 키가 나간다(생략하지 않는다).
  `TrackOut`의 다른 필드와 `suggestions`의 생략 규칙(`exclude_if`)은 그대로다.

## 6. 결과 화면 — `frontend/src/lib/tracks.ts`, `frontend/src/components/track-list.tsx`

- 타입: `TrackSuggestion = { id: string; title: string; artist: string; score?: number | null; lowConfidence?: boolean }`.
  `isTrackSuggestion`은 `score`가 없음·`null`·유한 숫자, `lowConfidence`가 없음·boolean일 때만 참이다(옛 응답과 호환).
- `SongSuggestions`의 항목 `<label>` 안, 아티스트 줄 아래:
  - `score`가 숫자면 `<span className="block text-xs text-on-surface-variant">점수 {score.toFixed(2)}</span>`.
  - `lowConfidence`가 참이면 같은 줄 끝에 ` · 확신 낮음`을 붙이고, 제목·아티스트를 감싼 `<span>`에 `opacity-60`을 더한다.
  - 점수가 없으면 이 줄을 그리지 않는다.
- 요약 문구 `추천 곡 N개`, 라디오 `name="suggestion"`, 버튼 `선택한 곡 확정`, 오류 `추천 곡을 확정하지 못했어요`, legend `추천 곡 선택`은 그대로다.
- 추천 순서는 서버 rank 순서 그대로다(점수로 다시 정렬하지 않는다).

## 7. 분석 시점 기록 — `src/setlister/ingest/pipeline.py`, `src/setlister/pipeline/live_facts.py`, `src/setlister/recognition/candidates.py`

```python
# candidates.py
def combine_stats(stats: Sequence[RecognitionStats], *, candidates: int, top_k: int) -> RecognitionStats: ...


# pipeline.py — AnalysisTiming에 추가
recognition_stats: RecognitionStats | None = None
recognition_runtime: RuntimeReport | None = None
```

- `combine_stats`: `mode is SUGGEST`인 항목이 없으면 `RecognitionStats(mode=OFF, model=None, top_k=top_k, candidates=candidates, ranked=0, skipped={}, suggestions_saved=0, window_seconds=None)`
  (093 OFF와 같은 모양). 있으면 SUGGEST 항목만 모아 `model`=첫 항목, `top_k`=첫 항목, `candidates`=인자, `ranked`·`suggestions_saved` 합,
  `skipped`=`SkipReason` 세 키 모두의 합, `window_seconds`=순서대로 이어 붙인 목록.
- `_suggest_songs`는 `RecognitionStats`를 돌려준다: 후보마다 받은 통계를 모아 `combine_stats(..., candidates=len(candidates), top_k=prepared.policy.top_k)`.
  예외로 멈추면 그때까지 모은 통계로 같은 계산을 한다(남은 후보는 ranked·skipped 어디에도 세지 않는다).
- `finalize_source`는 후보를 만든 뒤 아래 표대로 `timer._recognition(stats, report)`를 부른다(`timer`가 None이면 부르지 않는다). 끝 상태 커밋 **전**이다.

| 상태 | stats | report |
|---|---|---|
| `LOCAL_RECOGNIZER` 설치됨 | 기록하지 않음(연구 경로) | — |
| `SONG_RECOGNITION is None` | `combine_stats([], candidates=len(candidates), top_k=3)` | None |
| 런타임이 `pending`·`ready`가 아님 | 위와 같은 OFF | `SONG_RECOGNITION.report()` |
| `pending`·`ready` | `_suggest_songs`의 반환값 | `_suggest_songs` 뒤의 `SONG_RECOGNITION.report()` |

- `AnalysisTimer._recognition(stats, report)`: 잠금 안에서 저장만 한다. 예외를 밖으로 내지 않는다(111 측정기 규칙). `timing()`이 두 필드로 돌려준다.
- `live_analysis_facts`: `timing.recognition_stats`가 None이면 `recognition=None`(지금과 같음). 아니면
  `recognition_facts(stats, timing.recognition_runtime, catalog_sha256=CATALOG_SHA256 if stats.mode is RecognitionMode.SUGGEST else None)`(109)을 `"recognition"`에 넣는다.
- 기록 결과 예(102 `RecognitionFacts`):

| 경우 | `mode` | `candidates` | `model` | `catalog_sha256` | `runtime.status` |
|---|---|---|---|---|---|
| 런타임 없음 | `off` | 후보 수 | None | None | (runtime None) |
| 사용권 없음 | `off` | 후보 수 | None | None | `rights_unconfirmed` |
| 준비 성공 | `suggest` | 후보 수 | `clews_raw@045` | `CATALOG_SHA256` | `ready` |
| 로드 실패 | `off` | 후보 수 | None | None | `load_failed` |

## 8. Dev 오버레이·설치 — `deploy/compose.recognition.yaml`(새), `deploy/gcp/release-compose.sh`, `deploy/gcp/install-recognition-bundle.sh`(새), `tests/check_recognition_release.sh`(새)

```yaml
# Dev only (specs/123). release-compose.sh adds it when $TRACKSYNC_STATE_DIR/recognition/clews-069 exists.
services:
  backend:
    environment:
      SETLISTER_RECOGNITION_MODE: suggest
      SETLISTER_RECOGNITION_BUNDLE: /opt/tracksync/recognition/clews-069
      SETLISTER_RECOGNITION_CHECKPOINT_RIGHTS: "true"  # Dev 비공개 테스트 한정 확인(2026-12-26)
      SETLISTER_RECOGNITION_CATALOG_RIGHTS: "true"
    volumes:
      - type: bind
        source: ${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/recognition/clews-069
        target: /opt/tracksync/recognition/clews-069
        read_only: true
        bind:
          create_host_path: false
```

- `release-compose.sh`의 `test)` 가지 끝(트래킹 오버레이 뒤)에:
  `if [[ -d "$TRACKSYNC_STATE_DIR/recognition/clews-069" ]]; then compose+=(-f deploy/compose.recognition.yaml); fi`. `production)`은 그대로.
- `install-recognition-bundle.sh <staging-dir>` (VM에서 root로 실행, `TRACKSYNC_STATE_DIR` 필요):
  1. 스크립트 안에 `FILE_HASHES` 8줄을 `sha256sum --strict --check` 형식으로 둔다(2절과 같은 값). 스테이징에서 `--check`가 실패하면 종료 코드 1, 아무것도 게시하지 않는다.
  2. 스테이징의 `code/` 아래 파일이 정확히 3개(해시 목록의 `code/` 항목)가 아니면 종료 코드 1.
  3. `$TRACKSYNC_STATE_DIR/recognition/.clews-069.new`에 8개 파일만 복사하고(디렉터리 0750, 파일 0640, 소유 `root:10001`) 같은 검사를 다시 한 뒤,
     이미 `clews-069`가 있으면 `clews-069.previous`로 옮기고 `.new`를 `clews-069`로 `mv`한다(같은 파일시스템, 원자적 이름 변경).
  4. 성공하면 `installed $TRACKSYNC_STATE_DIR/recognition/clews-069`를 출력한다.
- `tests/check_recognition_release.sh`: `check_sqlite_release.sh`처럼 VM·컨테이너 없이 `release-compose.sh`를 source해 `docker compose config --format json`을 검사한다.
  (a) `test` + 번들 디렉터리 없음 → `SETLISTER_RECOGNITION_MODE` 없음, (b) `test` + 디렉터리 있음 → 환경 변수 4개 값과 읽기 전용 마운트,
  (c) `production` + 디렉터리 있음 → 없음. 그리고 설치 스크립트를 임시 디렉터리에서 (d) 해시가 맞지 않는 스테이징 → 종료 1·게시 없음을 확인한다
  (`chown`이 필요한 성공 경로는 VM에서만 검증한다. 테스트는 `INSTALL_OWNER` 환경 변수로 소유자 지정을 건너뛸 수 있다: 비어 있으면 `chown` 생략).

## 9. Dev 운영 (Claude, 승인 뒤)

- **GCS 업로드**: 비공개 버킷(서울 리전, 균일 접근, 공개 차단)에 로컬 번들에서 `FILE_HASHES`의 8개 파일만 스테이징해 올린다(`__pycache__` 제외).
- **VM 반입**: VM에 서비스 계정이 없으므로 운영자 PC에서 만든 서명 URL(유효 1시간)로 VM에서 받아 스테이징하거나, 계정을 붙인다 — T10 직전 사용자와 정한다. 받은 뒤 `install-recognition-bundle.sh`.
- **실측 기준(관문 2)**: Dev VM에서 (1) 모델 로드 ≤ 120초(100 `load_timeout_seconds`), (2) 창당 추론 중앙값 ≤ 10초·최대 < 20초(100 `inference_timeout_seconds`),
  (3) PANNs 워커 2개와 겹친 backend 컨테이너 최대 메모리 ≤ 6.5 GiB(8 GiB VM에서 MLflow 1 GiB 한도·OS 여유), (4) finalize 지연(후보 수 × 창당 시간)을 기록한다.
  (1)~(3) 중 하나라도 넘으면 켜지 않고 보고한다.
- **롤백**: `mv recognition/clews-069 recognition/clews-069.off` 뒤 같은 릴리스를 다시 적용하면 오버레이가 빠지고 OFF가 된다.
