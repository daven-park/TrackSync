# 017 계약 — 구간 분류기 스파이크

API·화면 없음. 내부 인터페이스와 데이터 파일 형식만 정한다. 공통 타입은 015의 `SegmentSpan`·`SegmentLabel`
([segmentation.md](../../docs/contracts/domains/segmentation.md)).

## 내부 인터페이스

### 프레임 라벨 → 구간 — `src/setlister/segmentation/frames.py` (순수 Python, ML 라이브러리 없음)

```python
def spans_from_frame_labels(
    labels: Sequence[SegmentLabel],
    *,
    hop_seconds: float,                      # 프레임 간격(초) > 0
    model: str,                              # "name@version"
    confidences: Sequence[float] | None = None,  # 프레임별 0~1. 길이가 labels와 다르면 ValueError
) -> list[SegmentSpan]
    # 연속된 같은 라벨을 한 구간으로. i번째 프레임은 [i*hop, (i+1)*hop). 구간 신뢰도 = 그 프레임들의 평균(없으면 None).
    # 빈 입력 → []. 결과는 시작 시각 오름차순이고 빈틈이 없다.
```

### AudioSet 확률 → 우리 라벨 — `src/setlister/segmentation/audioset.py` (numpy, `ml` 그룹)

```python
class AudioSetThresholds(BaseModel):  # frozen
    singing: float = 0.3   # 가창 점수 하한
    humming: float = 0.3
    music: float = 0.5     # bgm 판정의 음악 점수 하한
    speech: float = 0.3    # bgm 판정에서 "말소리 없음"의 상한

SINGING_CLASSES = ("Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping")
HUMMING_CLASSES = ("Humming",)
SPEECH_CLASSES = ("Speech", "Male speech, man speaking", "Female speech, woman speaking", "Conversation", "Narration, monologue")
MUSIC_CLASSES = ("Music",)

def labels_from_audioset(
    probs: npt.NDArray[np.float32],          # (frames, classes) 0~1
    class_names: Sequence[str],              # 길이 = classes. 위 네 그룹의 이름이 하나라도 없으면 ValueError(빠진 이름 포함)
    thresholds: AudioSetThresholds = AudioSetThresholds(),
) -> tuple[list[SegmentLabel], list[float]]
    # 프레임마다 그룹 점수 = 그룹 클래스 확률의 최댓값.
    #   singing  if sing ≥ t.singing and sing ≥ speech
    #   humming  elif hum ≥ t.humming and hum ≥ speech
    #   bgm      elif music ≥ t.music and speech < t.speech
    #   talk     else
    # 신뢰도 = 이긴 라벨의 그룹 점수 (talk는 speech 점수).
```

### 기준선 휴리스틱 — `src/setlister/segmentation/heuristic.py` (librosa·soundfile, `ml` 그룹)

```python
HEURISTIC_MODEL = "heuristic@0"

def heuristic_frame_labels(
    y: npt.NDArray[np.float32], sr: int, *, hop_seconds: float = 1.0,
    flatness_max: float = 0.2,               # 스펙트럼 평탄도(0 톤 ~ 1 잡음)의 상한
    harmonic_min: float = 0.6,               # HPSS 조화 성분 에너지 비율의 하한
) -> list[SegmentLabel]
    # 1초 프레임마다 두 조건을 모두 만족하면 singing, 아니면 talk. 마지막 자투리 프레임도 센다.

def heuristic_classifier(path: str) -> list[SegmentSpan]   # SegmentClassifier 시그니처. 모듈 최상위(피클 가능)
    # soundfile로 모노 float32 로드 → heuristic_frame_labels → spans_from_frame_labels(model=HEURISTIC_MODEL). 신뢰도 None.
```

### 약한 라벨·지표 — `src/setlister/pipeline/segment_eval.py` (순수 Python)

```python
class Chapter(BaseModel):            # frozen. yt-dlp chapters 항목
    start: float; end: float; title: str

class LabeledSpan(BaseModel):        # frozen. 채점용 정답 구간 (불확실 구간은 목록에 없다)
    start: float; end: float; label: SegmentLabel

class KeywordRule(BaseModel):        # frozen
    keyword: str                     # 챕터 제목에 포함되면
    label: SegmentLabel | None       # 이 라벨, None이면 불확실

class WeakLabelRules(BaseModel):     # frozen
    song_pattern: str                # 정규식, 그룹 이름 artist·title. 매치되면 곡 챕터
    keywords: list[KeywordRule]      # 곡 패턴이 안 맞을 때 위에서부터 첫 매치
    boundary_margin: float = 15.0    # 곡 구간 양 끝 불확실(초)
    unknown_tail: float = 60.0       # 원곡 길이 모를 때 챕터 끝 불확실(초)

def weak_labels(
    chapters: Sequence[Chapter], rules: WeakLabelRules, durations: Mapping[str, float],  # key = 챕터 제목 그대로
) -> list[LabeledSpan]
    # 곡 챕터: core = [start+m, min(start+dur, end)−m] (dur 있음) / [start+m, end−tail] (없음). core가 비면 생략.
    # 키워드: 라벨이 있으면 챕터 전체. 그 외 불확실.

def write_labels_csv(path: Path, spans: Sequence[LabeledSpan]) -> None   # 헤더 start,end,label. 소수 셋째 자리
def read_labels_csv(path: Path) -> list[LabeledSpan]

class FrameMetrics(BaseModel):       # frozen
    confusion: dict[str, dict[str, int]]   # 정답 라벨(singing/talk/bgm) → 예측 라벨(4개) → 프레임 수
    singing_precision: float | None        # 예측 singing이 없으면 None
    singing_recall: float | None           # 정답 singing이 없으면 None

def frame_metrics(truth: Sequence[LabeledSpan], predicted: Sequence[SegmentSpan], *, hop_seconds: float = 1.0) -> FrameMetrics
    # 정답 구간 안의 프레임만 센다(프레임 중심이 들어가는지). 예측이 없는 프레임은 talk.

class CandidateMetrics(BaseModel):   # frozen
    songs: int; songs_hit: int; recall: float | None      # 정답 singing 구간 중 후보와 50% 이상 겹치는 비율
    false_candidates: int; talk_hours: float; false_per_talk_hour: float | None

def candidate_metrics(truth: Sequence[LabeledSpan], predicted: Sequence[SegmentSpan]) -> CandidateMetrics
    # 후보 = candidate_spans(merge_segments(predicted)) (015). 거짓 후보 = 길이의 50% 이상이 talk 정답 안.
```

## 스파이크 스크립트 — `scripts/spike_017.py` (mypy·커버리지 대상 아님, ruff는 적용)

실행: `uv run --with torch==2.15.0 --with panns-inference==0.1.1 python scripts/spike_017.py [--video A|B|C] [--skip-download] [--keep-audio] [--singing/--humming/--music/--speech <임계값>] [--rescore]`

1. manifest의 각 영상에 대해 `yt-dlp --dump-single-json`으로 챕터를 받고, 곡 챕터의 원곡 길이를 iTunes Search API(`country=KR`) →
   MusicBrainz 순으로 조회해 manifest의 `durations`에 캐시한다(이미 있으면 조회하지 않는다).
2. `weak_labels`로 `data/spike-017/labels/<videoId>.csv`를 쓴다.
3. `yt-dlp -f bestaudio`로 원본을 받아 `data/spike-017/audio/`(gitignore)에 둔다. FLAC 사본은 만들지 않는다(영상당 500MB 이상이라 디스크가 모자란다).
   600초 청크마다 ffmpeg로 32kHz 모노 WAV로 디코드해 쓰고, 청크별 결과(스팬·1초 풀링 확률·걸린 시간)를 `<videoId>.<분류기>.<시작초>.json`에
   캐시해 중단 후 이어서 돌 수 있다. 영상이 끝나면 원본을 지운다(`--keep-audio`로 유지).
4. 600초 청크(겹침 없음, 015의 청크 길이와 같음)마다 두 분류기를 돌리고 시간을 잰다:
   - `heuristic_classifier`
   - PANNs `Cnn14_DecisionLevelMax`(`panns_inference.SoundEventDetection`, 32kHz, 프레임 0.32초 → 1초로 최대 풀링) →
     `labels_from_audioset` → `spans_from_frame_labels(model="panns@0")`
5. 영상 기준으로 옮겨 합친 뒤 `frame_metrics`·`candidate_metrics`를 계산해 `data/spike-017/results.json`에 쓴다.

## 데이터 파일

`data/spike-017/manifest.json`
```json
{
  "videos": [
    {"id": "A", "videoId": "0LG-tokJBaI", "title": "...", "durationSeconds": 7532,
     "rules": {"song_pattern": "^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \\|.*)?$",
               "keywords": [{"keyword": "마무리", "label": "talk"}, {"keyword": "방송 시작", "label": null}]},
     "durations": {"이무진 - 에피소드": 205.0},
     "durationsNotFound": ["장범준 - 노래방에서"]}
  ]
}
```

`data/spike-017/labels/<videoId>.csv`
```
start,end,label
315.000,490.000,singing
```

`data/spike-017/results.json`: `{"<videoId>": {"<model>": {"frame": FrameMetrics, "candidates": CandidateMetrics, "secondsPer600s": float}}, "runs": [...], "supplementary": {...}}`
- 영상 키는 계약 기본 임계값 run의 결과. `runs`는 임계값별 run(영상별 결과·합산·R7 판정).
- `supplementary`: `--rescore`가 캐시된 PANNs 확률만으로 계산한 보충 재채점(후보 규칙 × 임계값 × 병합 간격 격자, 영상별·합산 후보 재현율과
  토크 시간당 거짓 후보). R7 run이 아니다.
