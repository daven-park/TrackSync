# 093 서비스 곡명 추천 연동 계약 (Draft)

`확정`은 E 단독으로 정할 수 있어 첫 태스크(T1)가 따르는 값이다. `Draft`는 A·총괄·사용자 결정 후 바뀔 수 있다.

## 1. 인식 도메인 모듈 — 확정

새 패키지 `src/setlister/recognition/`. 도메인은 `setlister.api`에 의존하지 않는다(CONTRIBUTING.md 3.1).
모델 구현(CLEWS)은 Protocol 뒤에 있고 이 모듈은 torch·numpy를 import하지 않는다.

```python
# src/setlister/recognition/candidates.py
class RecognitionMode(StrEnum):
    OFF = "off"
    SUGGEST = "suggest"
    AUTOFILL = "autofill"

class RankedSong(BaseModel):          # frozen, extra="forbid"
    song: Song                        # setlister.catalog.models.Song
    score: float                      # 정규화 cosine. 저장·노출하지 않는다(4절 Draft 제외)

class SongRanker(Protocol):
    @property
    def model(self) -> str: ...       # 예: "clews_raw@045"
    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...
        # audio 파일의 start초부터 RECOGNITION_WINDOW_SECONDS(20.0)를 본다. 점수 내림차순. 입력이 무효하면 [].

class RecognitionPolicy(BaseModel):   # frozen, extra="forbid"
    mode: RecognitionMode = RecognitionMode.OFF
    top_k: int = Field(default=3, ge=1, le=5)
    threshold: float | None = None
    # mode == AUTOFILL이면 threshold 필수, 아니면 None이어야 한다 (model_validator, 위반 시 ValueError)

class SkipReason(StrEnum):
    NO_WINDOW = "no_window"           # 20초 창이 완료(DONE) 청크 하나 안에 없음 또는 청크 파일 없음
    EMPTY = "empty"                   # 순위기가 [] 반환
    FAILED = "failed"                 # 순위기 예외 (logger.warning, exc_info)

class RecognitionStats(BaseModel):    # frozen, extra="forbid"
    mode: RecognitionMode
    model: str | None                 # OFF면 None
    top_k: int
    candidates: int                   # 분모: 전달받은 후보 트랙 수
    ranked: int                       # 순위기가 1곡 이상 반환한 후보 수
    skipped: dict[SkipReason, int]    # 세 사유 모두 키로 존재(0 포함). OFF면 빈 dict
    suggestions_saved: int            # 저장한 추천 행 수 (SUGGEST만, 그 외 0)
    autofilled: int                   # AUTOFILL에서 문턱 이상으로 채운 수 (그 외 0)
    window_seconds: list[float] | None  # 순위기 호출마다 걸린 초(EMPTY·FAILED 포함, NO_WINDOW 제외). OFF면 None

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

규칙:

- `policy.mode is OFF` 또는 `ranker is None`이면 순위기를 부르지 않고 `mode=OFF, model=None, skipped={}, window_seconds=None`,
  `candidates=len(candidates)`, 나머지 0을 반환한다.
- 창 선택은 현재 `pipeline._recognize_local_candidates`(pipeline.py:118-135)와 같다: `status is DONE`이고 시작·끝이 있는 청크 중
  `start <= track.start_time`이고 `track.start_time + 20.0 <= end`이며 파일이 있는 첫 청크, 입력 시작은 `track.start_time - chunk.start`.
- 불변식: `ranked + sum(skipped.values()) == candidates` (OFF 제외).
- SUGGEST: 반환 순서대로 `song_id` 중복을 버리고 앞에서 `top_k`개를 `tracklist.service.save_track_suggestions`로 저장한다.
  트랙의 `title`·`artist`·`method`·`confidence`는 바꾸지 않는다. 문턱은 쓰지 않는다(071 계약).
- AUTOFILL: 1위 `score >= threshold`면 `title, artist = song.title, song.artist`, `method = EMBEDDING`, `confidence = None`(020 계약). 미만이면 아무것도 바꾸지 않는다. 추천은 저장하지 않는다.
- 커밋하지 않는다. 호출자(`finalize_source`)의 한 커밋에 들어간다.
- 점수는 `TrackRecord.confidence`에 넣지 않는다.

## 2. CPU 순위기 — Draft (의존성·번들 경로 결정 후)

- `src/setlister/recognition/clews.py`의 `ClewsRanker`가 `SongRanker`를 구현한다. `scripts/local_recognition.py:47-101`의 ffmpeg 20초 추출(22050Hz mono),
  길이 가드 19.5~20.05초, `song_scores` 곡별 최대 cosine, `normalized` L2를 그대로 옮긴다. 상위 개수는 `top_k`가 아니라 내부 상수 5까지 반환하고 잘라내기는 1절이 한다.
- 장치는 설정 `device: Literal["cpu","cuda"] = "cpu"`, `threads: int = 2`. `scripts/raw_045_adapter.py:33-34`의 CUDA 단언을 쓰지 않는다. 추론은 프로세스 안 `Lock` 하나로 직렬화한다.
- 모델 로드는 서버 프로세스마다 한 번. 이 PC 실측: 로드 5.7~22.6초(캐시 영향), 상주 약 1.2~1.4GB, 최대 작업 집합 약 2.0GB(RESEARCH.md 3절).
- 의존성: `ml` 그룹에 `nnAudio`, `einops`, `omegaconf`(버전은 연구 venv에서 확인 후 고정). `pyproject.toml`·`uv.lock` 편집 담당은 총괄 지정(Q4).

## 3. 설정과 수명주기 — Draft

| 환경 변수 | 값 | 기본 |
|---|---|---|
| `SETLISTER_RECOGNITION_MODE` | `off` \| `suggest` \| `autofill` | `off` |
| `SETLISTER_RECOGNITION_BUNDLE` | 070 번들 디렉터리 | 없음 → `off` |
| `SETLISTER_RECOGNITION_DEVICE` | `cpu` \| `cuda` | `cpu` |
| `SETLISTER_RECOGNITION_TOP_K` | 1~5 | 3 |

- `autofill`의 문턱은 번들 상수 `THRESHOLD`(0.5815728306770325)만 쓴다. 환경 변수로 바꿀 수 없다.
- 시작 시 `verify_bundle`(scripts/recognition_bundle.py:25) 실패·파일 없음·ImportError → `off`, `logger.warning` 1회, 앱은 계속 시작(fail-closed).
- 루프백 실행기 `scripts/local_recognition.py --mode review|autofill`은 같은 정책 객체를 만들도록 바꾸고 기존 사용법은 유지한다.
- `api/main.py` 수명주기 편집 담당은 총괄 지정(Q4).

## 4. 저장 — 확정 + Draft

- 확정: 071의 `track_song_suggestions`(id UUID, track_id, song_id, title, artist, rank)와 확정 API·화면을 그대로 쓴다. 응답에 점수 없음.
- Draft (A·D와 합의 필요, DB 모델 소유권 Q4): 평가 재현을 위해 같은 표에 `score REAL NULL`, `model TEXT NULL`을 추가하는 안.
  API 스키마 `TrackSuggestionOut`에는 넣지 않는다. 대안은 A의 Run Artifact(트랙별 CSV)에만 남기는 것. 권장: Artifact만(스키마 변경 없음).

## 5. A와의 기록 계약 제안 — Draft (Q2)

E는 `RecognitionStats`를 만든다. A의 기록 포트가 받아 MLflow Run 하나(분석 하나)에 남긴다. 제안 이름·단위·분모:

| 키 | 단위 | 분모·정의 | 결측 |
|---|---|---|---|
| `recognition.mode` (param) | 문자열 | off/suggest/autofill | 항상 있음 |
| `recognition.model`, `recognition.bundle_sha256` (param) | 문자열 | `RankedSong` 모델 ID, 번들 파일 해시 8개를 정렬해 다시 해시 | off면 기록 안 함 |
| `recognition.top_k`, `recognition.threshold` (param) | 정수, 실수 | threshold는 autofill만 | 그 외 기록 안 함 |
| `recognition.catalog_songs`, `recognition.references` (param) | 개 | 408, 816 | off면 기록 안 함 |
| `recognition.candidates` | 개 | SEG가 만든 제목 없는 노래 후보 수(가창 후보 수와 같음, 서로 다른 곡 수 아님) | 항상 |
| `recognition.ranked`, `recognition.skipped.{no_window,empty,failed}` | 개 | 분모 `candidates` | off면 기록 안 함(0으로 쓰지 않음) |
| `recognition.suggestions_saved`, `recognition.autofilled` | 개 | 행 수 / 채운 트랙 수 | off면 기록 안 함 |
| `recognition.window_seconds.{p50,p95,max,sum}` | 초 | 순위기 호출 수 기준 | 호출 0이면 기록 안 함 |
| `recognition.model_load_seconds` | 초 | 프로세스당 1회. 분석 Run에는 그 분석이 로드를 유발했을 때만 | 그 외 기록 안 함 |
| `recognition.user_confirmed` | 개 | 사용 지표. 분모 `ranked`. **정답 아님** | 작업 종료 후 갱신 가능 여부는 A 결정 |

정확도 지표(AC-8)는 검증된 정답이 있는 표본에서만:

| 지표 | 분자 / 분모 |
|---|---|
| `eval.top1`, `eval.topk` | 정답 곡이 1위·K위 안 / 정답이 카탈로그 안인 가창 표본 |
| `eval.outside_reject` (autofill만) | 채우지 않음 / 정답이 카탈로그 밖인 가창 + 비가창 표본 |
| `eval.misrecognition` (autofill만) | 틀린 곡으로 채움 / 채운 수 |

정답이 없으면 값 대신 `eval.status = "not_evaluable"` 태그. 사용자 확정·정정(`track_corrections`)은 정답으로 쓰지 않는다.
봉인된 058·069는 이미 소비된 test이므로 개발/진단 자료로만 표시한다.
제외 필드: 오디오, 영상 URL, 영상 제목, 사용자 입력 곡명·메모, 이메일.

## 6. 화면 — 변경 없음

071 `track-list.tsx` 추천 곡 UI를 그대로 쓴다. "곡명 미확인" 문구·상단 안내(자동 식별 활성화 여부)는 B 소유이며,
E는 B에 `GET /timeline/{job_id}`로 활성화 여부를 알릴 필드가 필요한지 묻는다(Draft, 공용 API 스키마).
