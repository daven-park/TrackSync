# 095 곡명 추천 격리 런타임 계약

1~3절은 이 스펙의 확정 계약이다. 4절은 다음 연결을 위한 계약과 소유권 요청이며 이 스펙에서 구현하지 않는다.

## 1. 런타임 관문 — `src/setlister/recognition/runtime.py` (T1)

새 의존성은 없다. `setlister.api`, `setlister.ingest`, torch, numpy, `scripts/`를 import하지 않는다.
검증 함수와 로드 함수는 주입받는다. 실제 값은 4절 연결 때 `scripts/recognition_bundle.verify_bundle`과 3절의 `load_suggest_ranker`가 된다.

```python
class RuntimeStatus(StrEnum):
    OFF = "off"
    RIGHTS_UNCONFIRMED = "rights_unconfirmed"
    BUNDLE_MISSING = "bundle_missing"
    PENDING = "pending"
    BUNDLE_INVALID = "bundle_invalid"
    LOAD_FAILED = "load_failed"
    READY = "ready"
    TIMED_OUT = "timed_out"


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: RecognitionMode = RecognitionMode.OFF
    bundle: Path | None = None
    checkpoint_rights_confirmed: bool = False
    catalog_rights_confirmed: bool = False
    top_k: int = Field(default=3, ge=1, le=5)
    window_timeout_seconds: float = Field(default=30.0, gt=0, le=300)


class RuntimeReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: RuntimeStatus
    model: str | None
    load_seconds: float | None
    memory_bytes_after_load: int | None
    failure: str | None


class PreparedRecognition(NamedTuple):
    ranker: SongRanker | None
    policy: RecognitionPolicy


class RecognitionRuntime:
    def __init__(
        self,
        config: RuntimeConfig,
        *,
        verify: Callable[[Path], None],
        load: Callable[[Path], SongRanker],
        clock: Callable[[], float] = time.perf_counter,
        memory_bytes: Callable[[], int | None] | None = None,
    ) -> None: ...

    @property
    def status(self) -> RuntimeStatus: ...

    def prepare(self) -> PreparedRecognition: ...

    def report(self) -> RuntimeReport: ...
```

`RecognitionMode`, `RecognitionPolicy`, `SongRanker`는 093의 `setlister.recognition.candidates`에서 가져온다.

### 상태 결정 (생성 시 1~3, 첫 `prepare()` 때 4~6)

| 순서 | 조건 | 상태 | 검증 호출 | 로드 호출 |
|---|---|---|---|---|
| 1 | `config.mode is OFF` | `off` | 안 함 | 안 함 |
| 2 | 사용권 두 값 중 하나라도 False | `rights_unconfirmed` | 안 함 | 안 함 |
| 3 | `bundle is None` 또는 `not bundle.is_dir()` | `bundle_missing` | 안 함 | 안 함 |
| — | 1~3에 해당하지 않음, `prepare()` 전 | `pending` | — | — |
| 4 | `verify(bundle)`가 `Exception`을 던짐 | `bundle_invalid` | 1회 | 안 함 |
| 5 | `load(bundle)`가 `Exception`을 던짐(ImportError 포함) | `load_failed` | 1회 | 1회 |
| 6 | 둘 다 성공 | `ready` | 1회 | 1회 |

- `prepare()`의 반환: `ready`이면 `PreparedRecognition(ranker=<2절 TimedRanker>, policy=RecognitionPolicy(mode=SUGGEST, top_k=config.top_k))`. 그 밖의 상태(`timed_out` 포함)는 `PreparedRecognition(None, RecognitionPolicy(top_k=config.top_k))`(mode OFF).
- 4~6은 `threading.Lock` 안에서 프로세스당 한 번만 실행한다. 결과는 실패도 캐시한다. 다른 스레드는 잠금이 풀릴 때까지 기다렸다가 같은 결과를 받는다.
- `load_seconds`는 4~6 구간의 `clock()` 차이(검증+로드)이고, 4~6을 실행하지 않았으면 None이다. `memory_bytes_after_load`는 `ready`가 됐고 `memory_bytes`가 주어졌을 때 그 반환값이며, 그 밖에는 None이다.
- `model`은 `ready`·`timed_out`에서 순위기의 `model`, 그 밖에는 None. `failure`는 4·5에서 예외 클래스 이름(`type(error).__name__`)만, 그 밖에는 None.
- 2~5와 `timed_out`이 처음 정해질 때 `logger.warning("Song recognition disabled: %s", status.value)`를 한 번 남긴다. `exc_info`·경로·예외 메시지는 남기지 않는다. `off`는 로그를 남기지 않는다.
- 런타임은 어떤 경우에도 호출자에게 예외를 던지지 않는다(생성자 검증 실패인 pydantic `ValidationError`는 설정 오류이므로 예외).

## 2. 호출자 대기 상한과 직렬 실행 — `TimedRanker` (T2, 같은 파일)

### 근거와 한계

- Python 3.12 `concurrent.futures` 문서: `Future.cancel()`은 이미 실행 중인 호출을 취소하지 못한다. `ThreadPoolExecutor`의 작업 스레드는 인터프리터가 종료될 때 합류(join)된다.
  그래서 `ThreadPoolExecutor`를 쓰면 막힌 추론이 프로세스 종료까지 막는다. 이 계약은 `ThreadPoolExecutor`를 쓰지 않는다.
- Python 3.12 `threading` 문서: daemon 스레드는 종료 시 합류하지 않고 갑자기 멈춘다. 그 스레드가 가진 자원은 제대로 정리되지 않을 수 있다.
- 같은 프로세스 안의 스레드에서는 **실행 중인 추론의 연산 시간을 강제로 끊을 수 없다.** T2가 보장하는 것은 아래 세 가지다.
  - 호출자 대기 상한
  - 동시에 실행되는 추론은 최대 1개
  - 트립 뒤에는 새 추론을 시작하지 않음
- 실제 연산 상한과 종료 상한(강제 종료)은 이 스펙이 보장하지 않는다. spec.md "실제 활성화 관문" 4번의 후속 조건이다.

```python
class RecognitionTimeout(Exception):
    pass


class TimedRanker:
    def __init__(self, ranker: SongRanker, wait_seconds: float, on_timeout: Callable[[], None]) -> None: ...

    @property
    def model(self) -> str: ...

    @property
    def tripped(self) -> bool: ...

    @property
    def inference_running(self) -> bool: ...

    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...
```

- `TimedRanker`는 `SongRanker`를 만족한다. `model`은 감싼 순위기의 값이다.
- `wait_seconds`는 **호출자 대기 상한**이다. 런타임은 `config.window_timeout_seconds`(T1 필드, 이름 유지)를 넘긴다. 실행 슬롯을 기다린 시간과 결과를 기다린 시간을 합쳐 `time.monotonic()` 마감 시각 하나로 잰다.

`rank()` 순서:

1. `tripped`이면 감싼 순위기를 부르지 않고 바로 `RecognitionTimeout`을 던진다.
2. **실행 슬롯**(`threading.Lock` 하나)을 마감까지 기다린다(`acquire(timeout=남은 시간)`). 얻지 못하면 4번(트립)으로 간다. 슬롯은 한 번에 하나라서 대기열에 추론이 쌓이지 않는다. 기다리는 호출자는 많아도 마감 뒤에는 모두 빠져나간다.
3. 슬롯을 얻은 뒤 다시 `tripped`를 확인한다. 트립됐으면 슬롯을 놓고 `RecognitionTimeout`을 던진다. 아니면 `threading.Thread(daemon=True, name="song-recognition")`를 하나 시작해 감싼 순위기를 실행한다.
   그 스레드는 끝날 때 결과나 예외를 결과 칸에 넣고 `threading.Event`를 set한 뒤 `finally`에서 슬롯을 놓는다. 호출자가 먼저 포기해도 슬롯은 추론이 실제로 끝날 때 풀린다.
   호출자는 남은 시간만큼 Event를 기다린다. 끝나면 결과를 돌려주거나 감싼 순위기의 예외를 그대로 다시 던진다.
4. **트립**: 슬롯 대기나 결과 대기가 마감을 넘기면 트립한다. 트립은 `threading.Lock`으로 보호된 한 번짜리 전이다. 여러 호출자가 동시에 시간을 넘겨도 `tripped`가 True가 되는 것과 `on_timeout()` 호출은 정확히 한 번이다. 모든 호출자는 `RecognitionTimeout`을 받는다.
- `inference_running`은 시작한 추론 스레드가 아직 끝나지 않았으면 True다. 트립 뒤에도 막힌 추론이 끝날 때까지 True일 수 있다. 진단용이고 보고서 필드는 늘리지 않는다(T1 `RuntimeReport` 그대로).
- 트립은 프로세스 재시작 전까지 유지된다. 트립 뒤에는 새 추론 스레드를 만들지 않는다.
- 런타임의 `on_timeout`은 상태를 `timed_out`으로 바꾸고 1절 경고 `Song recognition disabled: timed_out`을 한 번 남긴다. 이후 `prepare()`는 `(None, OFF 정책)`이다.
- 093 `recognize_candidates`는 `RecognitionTimeout`을 일반 예외로 받아 `SkipReason.FAILED`로 센다. 093 계약은 바꾸지 않는다.
- 종료: 남은 추론 스레드는 daemon이라 인터프리터 종료를 막지 않는다. 종료 순간의 자원 정리는 보장하지 않는다. 이 위험 때문에 Dev 활성화 전 관문(spec.md 4번)을 둔다.

## 3. 연구 스크립트 어댑터 (T3)

- `scripts/local_recognition.py`
  - `class BundleSongRanker`: `SongRanker` 구현. `model == "clews_raw@045"`. `rank(audio, start)`는 기존 `_make_ranker`(47-101행)의 결과를 `[RankedSong(song=..., score=...)]`로 바꿔 돌려준다. 점수 내림차순 최대 3개이고 무효한 창이면 `[]`다. 계산 방식, 길이 가드, 정규화는 바꾸지 않는다.
  - `load_embed(bundle, device="cuda")`: 기존 호출과 기본 동작은 같다. `device`를 `raw_adapter`에 넘긴다.
  - `load_suggest_ranker(bundle: Path) -> SongRanker`: `BundleSongRanker(bundle, load_embed(bundle, device="cpu"))`. 번들 검증은 하지 않는다(런타임의 `verify`가 한다).
  - `make_recognizer`, `make_recommender`, `main()`의 동작은 그대로다.
- `scripts/raw_045_adapter.py`
  - `resolve_device(requested: Literal["cuda", "cpu"]) -> tuple[str, str | None]`: `"cuda"`면 기존 `inference_device("cuda")`를 쓰고 CUDA 단언(33-34행)을 유지한다. `"cpu"`면 `("cpu", None)`이고 `inference_device`를 부르지 않는다.
  - `raw_adapter(root, device="cuda")`: 장치 결정을 `resolve_device(device)`로 바꾼다. 그 밖의 로드, 시드, 스레드, 출력 형식은 바꾸지 않는다. 기본값 때문에 `embed_045/056/062/066/069.py`의 동작은 같다.

## 4. 다음 연결 계약과 소유권 요청 — 이 스펙에서 구현하지 않음

| 대상 | 소유 | 요청 |
|---|---|---|
| `src/setlister/ingest/pipeline.py` `finalize_source` | A | 후보 재생성 뒤, 커밋(182행)과 오디오 삭제(183행) 전에 `runtime.prepare()`로 받은 순위기와 정책으로 `recognize_candidates`를 부른다. `LOCAL_RECOGNIZER`를 대체하고, 창 상수 중복(pipeline.py:42)을 candidates.py 상수로 정리한다. 인식이나 기록이 실패해도 작업 끝 상태와 오디오 삭제는 기존대로 진행한다. |
| 분석 시점 기록 | A | 분석마다 `recognition.mode`(실제 정책), `recognition.runtime_status`, `RuntimeReport`, 093 `RecognitionStats`를 남긴다. 090은 이 기록만 읽는다. 연결 전 분석은 "기록 없음"으로 두고 소급 추정하지 않는다. |
| 재처리 일관성 | A | 재시작 재처리(resume.py:100)도 같은 경로를 탄다. `replace_candidate_tracks`(service.py:245)가 이전 추천을 지우고 같은 커밋에서 다시 저장한다. 확정된 트랙과 정정 기록은 보존하고 중복 행이 생기지 않는지 연결 테스트로 확인한다. |
| 동시 작업 | A, 총괄 | 런타임과 순위기는 프로세스에 하나다. 여러 작업의 finalize가 동시에 와도 로드는 한 번이고, 추론은 기존 `_make_ranker`의 `Lock`과 2절 실행 슬롯으로 한 번에 하나씩 실행된다. 대기 상한을 넘기면 트립되어 새 추론이 쌓이지 않는다. uvicorn `workers=1`을 유지한다. PANNs 청크 워커(ProcessPoolExecutor)는 CLEWS를 로드하지 않는다. |
| 앱 수명주기 | 총괄 | 런타임을 앱 시작 때 만들지, 첫 finalize에서 준비할지 정한다. 첫 준비는 이 PC에서 5.7~22.6초가 걸렸다. 앱 시작 때 미리 준비하는 쪽을 권장한다. 설정은 환경 변수(`SETLISTER_RECOGNITION_MODE`, `_BUNDLE`, `_CHECKPOINT_RIGHTS`, `_CATALOG_RIGHTS`)로 받고 기본값은 OFF다. |
| 제품 의존성 | 총괄 | CPU 실행에 nnAudio·einops·omegaconf가 필요하다. 제품 `ml` 그룹과 락파일 반영은 활성화 관문 통과 뒤에 한다. 그 전에는 연구 venv에서만 로드한다. |
| 메모리 측정기 | E | 실측 단계에서 `scripts/`에 OS별 측정기(Linux `resource.getrusage`, Windows `GetProcessMemoryInfo`)를 두고 `memory_bytes`로 주입한다. src에는 두지 않는다. |

준비에 필요한 입력과 메타데이터는 다음과 같다. 사용자가 준비하고 런타임은 이 값을 바꾸지 않는다.

| 입력 | 값 | 검증 |
|---|---|---|
| 번들 디렉터리 | `references.npz`, `catalog.json`, `catalog-search-aliases.json`, `model/checkpoint_best.ckpt`, `model/configuration.yaml`, `code/models/clews.py`, `code/lib/{tensor_ops,layers}.py` | `verify_bundle`의 고정 SHA-256 8개, `code/`의 추가 파일 거절 |
| 모델 | `clews_raw@045`, 코드 커밋 `517de18676e08799b51c6597a0f2af61f7a70799`, float32, seed 33, batch 1, 16kHz 입력 | 번들 해시, 어댑터 상수 |
| 카탈로그 | 408곡, 참조 816개, `original_entries_unchanged=true`, `operational_catalog_modified=false` | 번들 해시. 내용은 바꾸지 않는다 |
| 창 | 후보 시작부터 20초, ffmpeg 22050Hz mono 추출, 길이 19.5~20.05초 | 기존 `_make_ranker` |
| 사용권 | 체크포인트·카탈로그 사용권 확인 두 값 | 사용자 확인. 런타임은 값만 읽는다 |
