# 018 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 분류기 자리·라벨·병합·후보 규칙은
[segmentation.md](../../docs/contracts/domains/segmentation.md)가 기준이고, 017이 만든 인터페이스는
[017 contract.md](../017-segment-classifier-spike/contract.md)에 있다. 이 문서는 018이 더하거나 바꾸는 것만 적는다.

## API

변경 없음. `GET /timeline/{id}`의 `segments`에 실제 모델이 낸 `singing`·`talk`(규칙에 따라 `humming`) 구간이 들어온다(015 모양).

## 환경 변수

| 변수 | 값 | 기본 | 읽는 곳 |
|---|---|---|---|
| `SETLISTER_SEGMENT_CLASSIFIER` | `panns` \| `stub` | `panns` | `ingest/orchestrator.configured_processor` (작업 요청·재처리 때마다) |
| `SETLISTER_PANNS_CHECKPOINT` | 체크포인트 파일 경로 | `~/panns_data/Cnn14_DecisionLevelMax.pth` | `segmentation/panns.PannsScorer` (워커 프로세스에서 처음 쓸 때) |

- 그 외 값의 `SETLISTER_SEGMENT_CLASSIFIER`는 `ValueError`로 즉시 실패한다(조용히 스텁으로 떨어지지 않는다).
- e2e는 `stub`: `frontend/e2e/e2e-env.ts`의 `E2E_ENV`, 백엔드 e2e 서버 테스트의 env. CI에는 체크포인트가 없다.
- 체크포인트·클래스 CSV 준비(README에 적는다; `panns_inference`는 없으면 `wget`으로 받으려 하는데 macOS에는 wget이 없다):
  ```bash
  mkdir -p ~/panns_data
  curl -L -o ~/panns_data/class_labels_indices.csv \
    https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/master/metadata/class_labels_indices.csv
  curl -L -o ~/panns_data/Cnn14_DecisionLevelMax.pth \
    "https://zenodo.org/record/3987831/files/Cnn14_DecisionLevelMax_mAP%3D0.385.pth?download=1"   # 327MB
  ```

## 내부 인터페이스

```python
# src/setlister/segmentation/audioset.py (017 확장)
def labels_from_audioset(
    probs: npt.NDArray[np.float32], class_names: Sequence[str],
    thresholds: AudioSetThresholds = AudioSetThresholds(), *, smooth_seconds: int = 1,
) -> tuple[list[SegmentLabel], list[float]]
    # smooth_seconds: 홀수 ≥ 1. 네 그룹 점수에 길이 smooth_seconds의 이동 중앙값(np.pad mode="edge" 뒤 sliding_window_view)을 적용한 뒤
    # 017의 규칙 순서(singing → humming → bgm → talk)를 적용한다. 1이면 017과 결과가 같다. 짝수·0 이하 → ValueError.

# src/setlister/pipeline/segment_eval.py (017 확장) — R1 결정 규칙. 순수 함수라 unit 테스트 대상
CandidateRule = Literal["singing-only", "music-present"]
class TuningCell(BaseModel):            # frozen
    rule: CandidateRule; singing: float; speech: float; smooth_seconds: int; merge_gap_seconds: float
    recall: float | None; false_per_talk_hour: float | None
class TuningChoice(BaseModel):          # frozen
    cell: TuningCell; target_met: bool
def choose_setting(
    cells: Sequence[TuningCell], *, max_false: float = 1.0, fallback_false: float = 2.0, min_recall: float = 0.8
) -> TuningChoice
    # 1) false ≤ max_false 중 recall 최대 (동률: false 작은 쪽 → smooth_seconds 작은 쪽 → merge_gap_seconds 작은 쪽); target_met = recall ≥ min_recall
    # 2) 1)이 없거나 recall < min_recall이면 false ≤ fallback_false 중 같은 순서로 최대, target_met=False   3) 그것도 없으면 ValueError.
    #    recall·false가 None인 셀은 제외. 1)의 최대 재현율이 0.8 미만이면 그 셀에 머물지 않고 2)로 간다(실제 격자에서 ≤ 1.0의 최대 재현율은 0.09였다).

# src/setlister/segmentation/panns.py (새) — torch·panns_inference·librosa는 이 모듈의 함수/메서드 안에서만 import
PANNS_MODEL = "panns@1"
PANNS_SAMPLE_RATE = 32000
PANNS_WINDOW_SECONDS = 30
PANNS_FRAMES_PER_SECOND = 100
CHECKPOINT_ENV = "SETLISTER_PANNS_CHECKPOINT"
DEFAULT_CHECKPOINT = Path.home() / "panns_data" / "Cnn14_DecisionLevelMax.pth"
PANNS_THRESHOLDS: AudioSetThresholds     # R1 선택 셀의 singing·speech (humming 0.3, music 0.5)
PANNS_SMOOTH_SECONDS: int                # R1 선택 셀
PANNS_MUSIC_IS_SINGING: bool             # R1 선택 셀의 규칙이 music-present면 True — humming·bgm 프레임을 singing으로 접는다 (R1 격자의 "음악 있음"과 같다)

class AudioSetScorer(Protocol):
    @property
    def class_names(self) -> Sequence[str]: ...
    def __call__(self, samples: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]: ...
        # 32kHz 모노 float32 → (ceil(len/32000), len(class_names)) 초당 최대 확률

class PannsScorer:                       # AudioSetScorer 구현
    def __init__(self, checkpoint: Path = DEFAULT_CHECKPOINT) -> None
        # 파일이 없으면 FileNotFoundError(f"PANNs checkpoint not found at {checkpoint}; set {CHECKPOINT_ENV} or download: curl …")
        # from panns_inference import SoundEventDetection, labels  ← 여기서만. SoundEventDetection(checkpoint_path=str(checkpoint), device="cpu")
    class_names: Sequence[str]           # panns_inference.labels (527개)
    def __call__(self, samples) -> npt.NDArray[np.float32]
        # 30초(PANNS_WINDOW_SECONDS × 32000 샘플) 창마다 inference → (frames, 527) 100fps → 초당 np.maximum.reduceat → 이어 붙임 (017 스크립트와 같음)

def frame_labels(probs: npt.NDArray[np.float32], class_names: Sequence[str]) -> tuple[list[SegmentLabel], list[float]]
    # 운영 매핑: labels_from_audioset(probs, class_names, PANNS_THRESHOLDS, smooth_seconds=PANNS_SMOOTH_SECONDS); PANNS_MUSIC_IS_SINGING이면 humming·bgm → singing
def classify(audio_path: str, scorer: AudioSetScorer) -> list[SegmentSpan]
    # librosa.load(audio_path, sr=PANNS_SAMPLE_RATE, mono=True) → scorer → frame_labels → spans_from_frame_labels(hop_seconds=1.0, model=PANNS_MODEL, confidences)
def panns_classifier(audio_path: str) -> list[SegmentSpan]
    # ChunkProcessor(= SegmentClassifier). classify(audio_path, _scorer()); _scorer()는 모듈 전역에 PannsScorer를 프로세스당 한 번 만들어 둔다
    # (ProcessPoolExecutor의 워커는 spawn되어 모듈을 새로 import하므로 워커마다 한 번).

# src/setlister/segmentation/spans.py (015 변경)
MERGE_GAP_SECONDS = <R1 선택 셀의 merge_gap_seconds>    # 2.0이 뽑히면 그대로. 바뀌면 015 테스트의 기본값 의존 단언은 gap=2.0을 명시해 유지한다

# src/setlister/ingest/orchestrator.py (015 확장) — numpy·librosa·torch를 모듈 수준에서 import하지 않는다
CLASSIFIER_ENV = "SETLISTER_SEGMENT_CLASSIFIER"
def configured_processor() -> ChunkProcessor
    # os.environ.get(CLASSIFIER_ENV, "panns"): "panns" → from setlister.segmentation.panns import panns_classifier (함수 안에서) ; "stub" → stub_processor
    # 그 외 → ValueError(f"{CLASSIFIER_ENV} must be 'panns' or 'stub', got {value!r}")

# src/setlister/ingest/pipeline.py (001 변경)
MAX_CHUNK_WORKERS = 2
CHUNK_EXECUTOR_FACTORY: Callable[[], Executor] = partial(ProcessPoolExecutor, max_workers=MAX_CHUNK_WORKERS)

# 진입점 (R5)
# src/setlister/api/routers/jobs.py:   background_tasks.add_task(run_youtube_job, source.id, body.url, processor=configured_processor())
#                                      background_tasks.add_task(run_upload_job, source.id, upload_path, processor=configured_processor())
# src/setlister/ingest/resume.py:      _reprocess_in_background → reprocess_sources(session, source_ids, processor=configured_processor())
# src/setlister/ingest/pipeline.py: run_youtube_job / run_upload_job이 `*, processor: ChunkProcessor = stub_processor`를 받아 process_*_job에 넘긴다 (지금은 키워드가 없다).
# run_youtube_job / run_upload_job / reprocess_sources의 기본값 stub_processor는 그대로다(테스트·015 AC-12).
```

### 의존성 (R7)

```toml
[dependency-groups]
ml = ["librosa>=1.0.0", "numpy>=1.26", "torch>=2.15.0", "panns-inference>=0.1.1"]

[tool.uv.sources]
torch = [{ index = "pytorch-cpu", marker = "sys_platform == 'linux'" }]   # macOS 휠은 PyPI(CPU)

[[tool.uv.index]]
name = "pytorch-cpu"
url = "https://download.pytorch.org/whl/cpu"
explicit = true

[[tool.mypy.overrides]]
module = ["panns_inference.*"]
ignore_missing_imports = true
```

`tests/test_architecture.py`: `ML_LIBRARIES`에 `torch`·`panns_inference`를 더해 `api`·`ingest`·`db`가 import하지 않음을 지키고, `ml` 그룹에
`torch`·`panns-inference`가 있는지 확인한다(import 이름 `panns_inference` ↔ 패키지 이름 `panns-inference`).

## 스크립트 (`scripts/spike_017.py`, mypy·커버리지 밖)

```
uv run python scripts/spike_017.py --tune              # 캐시 확률만 읽음. 네트워크·추론 없음. results.json["tuning"]을 쓴다
uv run python scripts/spike_017.py --video D           # 영상 D 다운로드 → 라벨 → 두 분류기 → results.json. PANNs 행은 panns.frame_labels(운영 매핑)
```

- `--tune`: R1 격자(2 × 3 × 3 × 3 × 3 = 162셀). 셀마다 `labels_from_audioset(…, smooth_seconds)` → (음악 있음이면 bgm→singing) →
  `spans_from_frame_labels` → `merge_segments(gap)` → `candidate_spans` → 017의 `cell_stats`/`rates`. 결과:
  ```json
  "tuning": {
    "note": "R1 grid over cached PANNs probabilities (A, B, C pooled); bgm chapters are not graded",
    "cells": [{"rule": "singing-only", "singing": 0.05, "speech": 0.3, "smoothSeconds": 5, "mergeGapSeconds": 10,
               "videos": {"0LG-tokJBaI": {…}, …}, "pooled": {"songs": 32, "songs_hit": 30, "recall": 0.94, "false_candidates": 5, "talk_hours": 2.65, "false_per_talk_hour": 1.89}}, …],
    "chosen": {"rule": "…", "singing": …, "speech": …, "smoothSeconds": …, "mergeGapSeconds": …, "recall": …, "false_per_talk_hour": …},
    "targetMet": true
  }
  ```
  선택은 `choose_setting`이 한다(스크립트는 셀을 `TuningCell`로 만들어 넘긴다).
- 영상 D 매니페스트 항목(017 `videos[]` 형식):
  ```json
  {"id": "D", "videoId": "Dx3uh5yxPnU", "title": "[26.04.17] 와우! PJX 3인 싱크룸 | 유람 다시보기", "durationSeconds": 7598,
   "role": "holdout",
   "rules": {"song_pattern": "^(?:PJX 3인 싱크룸|앵콜) \\| \\S+ (?P<title>.+?) - (?P<artist>.+)$",
             "keywords": [{"keyword": "방송 시작", "label": null}, {"keyword": "마이크 ON", "label": null}, {"keyword": "PJX 3인 등장", "label": null},
                          {"keyword": "PJX 3인 싱크룸", "label": null}, {"keyword": "마무리", "label": "talk"}]},
   "durations": {}, "durationsNotFound": []}
  ```
  이모지 접두(`💛💙(🩷)`, `💙(🎸/🎹)`)는 `\S+ `가 삼킨다. 아티스트가 없는 챕터(`아기 상어 (발라드 ver.)`, `아빠와 크레파스 (발라드 ver.)`)와 인트로
  챕터는 불확실로 빠진다. 토크 라벨은 "마무리" 두 챕터(약 2.3분)뿐이라 D는 **재현율 확인용**이다(3인 화음·듀엣이라 A~C와 조건이 다르다).
- 캐시 위치: `data/spike-017/audio/`는 017 작업 트리의 캐시를 가리키는 심볼릭 링크일 수 있다(gitignore). D의 다운로드·청크 캐시도 거기에 쓴다.

## DESIGN.md 3장에 적을 것 (R9)

"구간 분류기 선택" 절 아래에 "018 확정값" 소절: R1 격자 요약 표(규칙별 최선 셀 3~5줄), 선택 셀과 목표 달성 여부, `panns@1` 상수
(임계값·평활화·규칙·병합 간격), 홀드아웃 D의 재현율·거짓 후보/토크시간과 그 해석, 남은 한계(토크 위 BGM, 같은 영상에서 고른 임계값, bgm 미분리 → 020).
