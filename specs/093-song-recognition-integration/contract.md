# 093 서비스 곡명 추천 준비 계약

1·2절은 이 스펙의 확정 계약이다(T1). 3절은 후속 조율을 위한 제안이며 이 스펙에서 구현하지 않는다.

## 1. 인식 단계 모듈 — 확정

새 Python 패키지 `src/setlister/recognition/`. 새 의존성은 없다.
`setlister.api`, `setlister.ingest`, torch, numpy를 import하지 않는다(CONTRIBUTING.md 3.1, 순환 import 방지).

```python
# src/setlister/recognition/candidates.py
RECOGNITION_WINDOW_SECONDS = 20.0     # pipeline.py:42와 같은 값. pipeline 연결은 후속 조율

class RecognitionMode(StrEnum):
    OFF = "off"
    SUGGEST = "suggest"

class RankedSong(BaseModel):          # model_config = ConfigDict(frozen=True, extra="forbid")
    song: Song                        # setlister.catalog.models.Song
    score: float                      # 순위기 내부 점수. 저장·노출하지 않는다

class SongRanker(Protocol):
    @property
    def model(self) -> str: ...       # 예: "clews_raw@045"
    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...
        # audio 파일의 start초부터 RECOGNITION_WINDOW_SECONDS를 본다. 점수 내림차순. 입력이 무효하면 [].

class RecognitionPolicy(BaseModel):   # frozen, extra="forbid"
    mode: RecognitionMode = RecognitionMode.OFF
    top_k: int = Field(default=3, ge=1, le=5)

class SkipReason(StrEnum):
    NO_WINDOW = "no_window"
    EMPTY = "empty"
    FAILED = "failed"

class RecognitionStats(BaseModel):    # frozen, extra="forbid"
    mode: RecognitionMode
    model: str | None
    top_k: int
    candidates: int
    ranked: int
    skipped: dict[SkipReason, int]
    suggestions_saved: int
    window_seconds: list[float] | None

def recognize_candidates(
    session: Session,
    ranker: SongRanker | None,
    policy: RecognitionPolicy,
    chunks: list[ChunkRecord],
    candidates: list[TrackRecord],
    *,
    clock: Callable[[], float] = time.perf_counter,
) -> RecognitionStats: ...
```

`src/setlister/recognition/__init__.py`는 비워 둔다(docstring 한 줄만 허용).

## 2. 동작 규칙 — 확정

| 경우 | 반환 `RecognitionStats` | 부수 효과 |
|---|---|---|
| `policy.mode is OFF` 또는 `ranker is None` | `mode=OFF, model=None, top_k=policy.top_k, candidates=len(candidates), ranked=0, skipped={}, suggestions_saved=0, window_seconds=None` | 없음. 순위기를 부르지 않는다 |
| `SUGGEST`와 순위기 | `mode=SUGGEST, model=ranker.model`, `skipped`에 세 사유가 모두 키로 있다(0 포함) | 아래 규칙 |

SUGGEST에서 후보 트랙마다 다음 순서로 처리한다.

1. **창 선택**: `pipeline._recognize_local_candidates`(pipeline.py:118-135)와 같다. `chunk.status is ChunkStatus.DONE`이고 `start_time`·`end_time`이 None이 아니며,
   `start <= track.start_time`이고 `track.start_time + RECOGNITION_WINDOW_SECONDS <= end`이며 `Path(chunk.audio_path).is_file()`인 **첫** 청크를 고른다.
   입력은 `(Path(chunk.audio_path), track.start_time - start)`다. 없으면 `NO_WINDOW`로 세고 순위기를 부르지 않는다.
2. **호출**: `t0 = clock()`, `ranker.rank(...)`, 끝나거나 예외가 나면 `clock() - t0`를 `window_seconds`에 붙인다(EMPTY·FAILED 포함).
   예외는 `logger.warning("Song recognition failed for track %d", track.id, exc_info=True)` 후 `FAILED`로 센다.
3. **빈 결과**: `[]`이면 `EMPTY`로 센다.
4. **저장**: 반환 순서대로 `song.song_id`가 중복인 항목을 버리고 앞에서 `policy.top_k`개를 `setlister.tracklist.service.save_track_suggestions(session, track, songs)`로 저장한다.
   `ranked += 1`, `suggestions_saved += len(songs)`. 점수로 거르지 않는다.
5. 트랙의 `title`·`artist`·`method`·`confidence`는 바꾸지 않는다. 함수는 커밋하지 않는다(호출자의 커밋에 들어간다).

불변식: SUGGEST에서 `ranked + sum(skipped.values()) == candidates`.
저장된 추천은 071 계약대로 `GET /timeline/{job_id}`의 `suggestions`와 `confirm_track_suggestion`(service.py:164-197)으로 확정된다. 이 스펙은 그 경로를 바꾸지 않는다.

## 3. 후속 조율 제안 — 이 스펙에서 구현하지 않음

A의 기록 포트가 `RecognitionStats`를 받아 분석 Run 하나에 남기는 안이다. 확정은 A와 합의 후 별도 스펙으로 한다.

| 키 | 단위 | 분모·정의 | 결측 |
|---|---|---|---|
| `recognition.mode` (param) | 문자열 | `off` \| `suggest`. 분석 시점의 실제 값. 090 안내 문구의 근거 | 093 연결 전 분석은 "기록 없음". 소급 추정하지 않는다 |
| `recognition.model` (param) | 문자열 | 순위기 모델 ID | off면 기록 안 함 |
| `recognition.top_k` (param) | 정수 | 정책 K | off면 기록 안 함 |
| `recognition.candidates` | 개 | 제목 없는 노래 후보 수(가창 후보 수, 서로 다른 곡 수 아님) | 항상 |
| `recognition.ranked`, `recognition.skipped.{no_window,empty,failed}` | 개 | 분모 `candidates` | off면 기록 안 함(0으로 쓰지 않음) |
| `recognition.suggestions_saved` | 개 | 추천 행 수 | off면 기록 안 함 |
| `recognition.window_seconds.{p50,p95,max,sum}` | 초 | 순위기 호출 수 기준 | 호출 0이면 기록 안 함 |
| `recognition.user_confirmed` | 개 | 사용 지표, 분모 `ranked`. 정답 아님 | 기록 시점은 A가 정함 |

- 정확도(`eval.top1`, `eval.topk`)는 검증된 정답이 있는 표본만 계산한다. 정답이 없으면 `eval.status = "not_evaluable"`로 둔다.
- 기록하지 않는 것: 오디오, 영상 URL, 영상 제목, 사용자 입력 곡명·메모, 이메일, 점수 원값의 API 노출.
- 화면: 071 `track-list.tsx` 추천 UI를 그대로 쓴다. 090 문구가 분석별 모드를 보여 주려면 공용 API 필드가 필요하며, B·A·총괄이 조율한다.
