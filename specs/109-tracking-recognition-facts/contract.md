# 109 계약

1~4절은 **확정**이며 T1~T3의 기준이다(spec "결정 기록", 2026-12-23). 5절은 선행 계약과의 관계다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·093·095·100·102·108 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/pipeline/recognition_facts.py` (새 파일) | `runtime_facts` | T1 |
| 같은 파일 | `recognition_facts` | T2 |
| `tests/recognition_facts_fixtures.py` (새 테스트 도우미) | 4절 입력 도우미 | T1(만듦), T2·T3(덧붙임) |
| `tests/test_recognition_facts.py` (새 파일, `pytest.mark.unit`) | 2·3절, 4.1~4.3절 | T1, T2 |
| `tests/test_recognition_facts_payload.py` (새 파일, `pytest.mark.unit`) | 확인 테스트(102 빌더와 연결), 4.4절 | T3 |

- `recognition_facts.py`가 import하는 것: `setlister.recognition.candidates`(`RecognitionMode`·`RecognitionStats`), `setlister.recognition.runtime`(`RuntimeReport`),
  `setlister.tracking.payload`(`RecognitionFacts`·`RuntimeFacts`). **그 밖의 모듈(표준 라이브러리 포함)·`logging`·`pathlib`·`sqlalchemy`·`scripts`는 import하지 않는다.**
- **의존 방향**: `src/setlister/tracking/**`은 `setlister.recognition`·`setlister.pipeline`을, `src/setlister/recognition/**`은 `setlister.tracking`·`setlister.pipeline`을 import하지 않는다. T1 테스트가 `ast`로 확인한다(절대·상대 import 모두).
  `tests/test_architecture.py`는 고치지 않는다.
- 수정하지 않는 것: `src/setlister/recognition/*`(093·095·100), `src/setlister/tracking/*`(102 사실 모델·`RUNTIME_STATUSES`·빌더·결측 규칙), `src/setlister/pipeline/segment_facts.py`·`segment_audit.py`(108·096),
  앱 파일(`ingest/pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`), `scripts/*`, 기존 테스트·도우미(`tests/tracking_payload_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`.
- 시계·난수·환경 변수·파일·DB·네트워크·서브프로세스를 쓰지 않는다. 런타임을 만들거나 `prepare()`·`recognize_candidates`를 부르지 않는다. 로그를 남기지 않는다. 새 의존성·락파일 변경 없음.
- `Any`·맨 컬렉션·`# type: ignore` 금지. Protocol·추상 클래스·새 pydantic 모델을 만들지 않는다(093·095·102 모델만 쓴다).

## 2. `runtime_facts` (T1)

```python
def runtime_facts(report: RuntimeReport) -> RuntimeFacts:
    """Carry a 095 runtime report into 102 facts; the model id is recorded once, from RecognitionStats."""
    return RuntimeFacts.model_validate(report.model_dump(mode="json", exclude={"model"}))
```

- `status`는 `RuntimeStatus` 값 문자열(`model_dump(mode="json")`), `load_seconds`·`memory_bytes_after_load`·`failure`는 원값 그대로. `model`은 버린다(102 `RuntimeFacts`에 없음, `extra="forbid"`).
- 값을 고치거나 채우지 않는다. 102 위반(`failure`가 `ExceptionName` 패턴 밖, 음수·비유한 `load_seconds`, 음수 메모리)은 `ValidationError`로 그대로 낸다. 예외를 잡지 않는다.
- `model_dump(mode="json")`은 `nan`·`±inf`를 `None`으로 바꾸지 않고 float로 둔다(108 T2 탐침과 같음). 그래서 비유한 값은 숨지 않고 102에서 거절된다.

## 3. `recognition_facts` (T2)

```python
def recognition_facts(
    stats: RecognitionStats,
    runtime: RuntimeReport | None,
    *,
    catalog_sha256: str | None = None,
) -> RecognitionFacts:
    """Carry 093 stats and the 095 report into 102 facts; OFF keeps only the candidate count (093 3절)."""
    runtime_fact = None if runtime is None else runtime_facts(runtime)
    if stats.mode is RecognitionMode.OFF:
        return RecognitionFacts(mode="off", candidates=stats.candidates, runtime=runtime_fact)
    data = stats.model_dump(mode="json")
    return RecognitionFacts.model_validate(
        {**data, "catalog_sha256": catalog_sha256, "runtime": runtime_fact}
    )
```

줄 나눔은 `ruff format`을 따른다(마지막 `return`은 110자를 넘어 괄호 안으로 접힌다). 설계 시 이 본문을 저장소 밖 임시 파일로 `mypy --strict`(통과)·`ruff check`(줄 길이만)로 확인했다.

규칙(순서대로):

1. `runtime`이 None이면 결과 `runtime`도 None(102: `recognition.runtime`·`load_seconds`·`memory_mib_after_load` `not_measured`). 아니면 2절 `runtime_facts`.
2. `stats.mode is RecognitionMode.OFF`면 `mode="off"`, `candidates`, `runtime`만 넣는다. OFF 통계의 `model`·`top_k`·`ranked`·`skipped`·`suggestions_saved`·`window_seconds`와 인자 `catalog_sha256`은 **버린다**(102 OFF 규칙, 093 3절 "0으로 쓰지 않음").
3. SUGGEST면 `stats.model_dump(mode="json")`에 `catalog_sha256`·`runtime`을 더해 `RecognitionFacts.model_validate`. `SkipReason` 키는 값 문자열, `window_seconds` 목록은 튜플로 바뀐다(pydantic 기본 변환).
   빠진 `SkipReason` 키를 채우지 않고, 093 불변식(`ranked + Σ skipped == candidates`, 창 수 = `ranked + empty + failed`, 129부터 그 수의 1~6배)을 검사·보정하지 않는다. 불일치는 102 빌더의 `inconsistent`가 드러낸다.
4. 예외를 잡지 않는다. 102 구조 위반은 `ValidationError`(Z2가 잡는다).
5. SUGGEST 통계와 런타임 상태의 조합을 검사하지 않는다(102에 규칙 없음).

## 4. 테스트 입력과 기대값

모든 입력은 합성 값이다. 실제 번들·카탈로그·모델·DB·서브프로세스를 쓰지 않는다. `RecognitionStats`·`RuntimeReport`는 093·095 생성자로 직접 만든다(`model_construct` 금지).

### 4.1 상태별 095 모양 보고서 (`reports()` 도우미, T1)

095 1절 상태 표와 100 2절 경로별 결과에서 나올 수 있는 모양이다.

| status | model | load_seconds | memory_bytes_after_load | failure |
|---|---|---|---|---|
| `off` | None | None | None | None |
| `rights_unconfirmed` | None | None | None | None |
| `bundle_missing` | None | None | None | None |
| `pending` | None | None | None | None |
| `bundle_invalid` | None | 0.5 | None | `"ValueError"` |
| `load_failed` | None | 1.5 | None | `"IsolatedRankerError"` |
| `ready` | `"clews_raw@045"` | 4.0 | 1073741824 | None |
| `timed_out` | `"clews_raw@045"` | 4.0 | 1073741824 | None |

기대: `runtime_facts(r).model_dump() == {"status": r.status.value, "load_seconds": …, "memory_bytes_after_load": …, "failure": …}`(표의 값 그대로), `type(result.status) is str`, 결과 필드 집합에 `model` 없음.

### 4.2 통계 도우미 (T2)

- `off_stats(candidates=2)`: 093 OFF 반환과 같은 모양 — `mode=OFF, model=None, top_k=3, candidates=2, ranked=0, skipped={}, suggestions_saved=0, window_seconds=None`.
- `suggest_stats(candidates, ranked, skipped=(no_window, empty, failed), saved, windows)`: `mode=SUGGEST, model="clews_raw@045", top_k=3`, `skipped`는 `dict.fromkeys(SkipReason, 0)`에 세 값을 넣은 dict(093 구현과 같은 키 순서), `window_seconds=list(windows)`.
- `live_full_stats()` = `suggest_stats(2, 1, (0, 1, 0), 3, (1.0, 3.0))`, `CATALOG = "cd" * 32`(102 LIVE_FULL과 같은 값).

기대:

| 입력 | 결과 |
|---|---|
| `off_stats()`, `reports()["ready"]`, `catalog_sha256=CATALOG` | `== RecognitionFacts(mode="off", candidates=2, runtime=runtime_facts(reports()["ready"]))` (카탈로그·집계 버림) |
| `off_stats()`, None | `== RecognitionFacts(mode="off", candidates=2)` |
| `live_full_stats()`, `reports()["ready"]`, `catalog_sha256=CATALOG` | `== live_full_facts().recognition`(102 도우미, `==`), `skipped` 키 타입이 모두 `str`, `window_seconds == (1.0, 3.0)` 튜플 |
| `live_full_stats()`, None | `runtime is None`, `catalog_sha256 is None`(인자 생략) |

### 4.3 거절 입력 (T2, 모두 `pytest.raises(ValidationError)`)

| 입력 | 막는 102 규칙 |
|---|---|
| 보고서 `failure="ValueError: C:/secret/path"` | `ExceptionName` (예외 메시지·경로) |
| 보고서 `failure="valueError"`, `"_Private"` | `ExceptionName` |
| 보고서 `load_seconds=float("nan")`, `-1.0` | `NonNegativeFloat` |
| SUGGEST `model="C:/bundle@x"`, `"Clews@1"` | `ModelId` (경로·대문자) |
| SUGGEST `skipped`에서 `SkipReason.FAILED` 키를 뺀 dict | `recognition skipped must have no_window, empty, failed` |
| SUGGEST `window_seconds=[1.0, float("nan")]`, `[-0.5]` | `NonNegativeFloat` |
| SUGGEST `catalog_sha256="cd" * 31`, `"CD" * 32` | `Hex64` |

- OFF 통계에 위 거절 `catalog_sha256`을 줘도 버리므로 예외가 없다(규칙 2). 테스트로 고정한다.
- `inspect.signature(recognition_facts).parameters`의 이름이 정확히 `("stats", "runtime", "catalog_sha256")`이고 `catalog_sha256`은 키워드 전용·기본 None이다. `runtime_facts`는 `("report",)`.

### 4.4 102 빌더 확인 (T3)

`live_full_facts().model_copy(update={"recognition": <어댑터 결과>})` → `build_run_payload`. 비교 대상은 `recognition.`로 시작하는 지표·파라미터·태그, 파라미터 `catalog`, `missing` 중 `recognition.`·`catalog` 키다.

- **LIVE_FULL 재현**: `recognition_facts(live_full_stats(), reports()["ready"], catalog_sha256=CATALOG)` → 원래 `build_run_payload(live_full_facts())`와 위 비교 대상이 **정확히 `==`**(지표는 float 그대로, 2.9 등 102 계산 결과 동일).
  전체 `missing`도 같다(`{"chunks.retries": "not_measured"}`).
- **결측·태그 표** (`missing`은 `recognition.`·`catalog` 키만, 값은 `MissingReason` 문자열):

| 경우 | 입력 | `missing` | 태그·지표 |
|---|---|---|---|
| OFF × `off`·`rights_unconfirmed`·`bundle_missing`·`pending`·`bundle_invalid` | `off_stats()`, `reports()[s]`, `CATALOG` | `catalog`·`recognition.model`·`.top_k`·`.counts`·`.window`·`.load_seconds`·`.memory_mib_after_load` 모두 `not_applicable` | `recognition.runtime_status = s`, `recognition.failure` = `none`(`bundle_invalid`만 `ValueError`), 인식 지표는 `recognition.candidates 2.0` 하나, 파라미터 `recognition.mode = off`만 |
| OFF × `load_failed` | 같음 | 위에서 `.load_seconds` 빠지고 `.memory_mib_after_load = not_measured` | `recognition.load_seconds 1.5`, `recognition.failure = IsolatedRankerError` |
| OFF × `ready`·`timed_out` | 같음 | `catalog`·`.model`·`.top_k`·`.counts`·`.window` `not_applicable` | `recognition.load_seconds 4.0`, `recognition.memory_mib_after_load 1024.0`, `recognition.failure = none` |
| OFF, 런타임 없음 | `off_stats()`, None | OFF 다섯 개 `not_applicable` + `recognition.runtime`·`.load_seconds`·`.memory_mib_after_load` `not_measured` | `recognition.runtime_status`·`recognition.failure` 태그 없음 |
| SUGGEST 창 호출 0건 | `suggest_stats(2, 0, (2, 0, 0), 0, ())`, `ready`, `CATALOG` | `recognition.window = no_values` 하나 | `recognition.ranked 0.0`, `.skipped.no_window 2.0`, `.skipped.empty 0.0`, `.skipped.failed 0.0`, `.suggestions_saved 0.0`, 창 지표 없음 |
| SUGGEST 진행 중 트립 | `suggest_stats(3, 1, (0, 0, 2), 3, (1.0, 30.0, 0.0))`, `timed_out`, `CATALOG` | 없음 | `recognition.runtime_status = timed_out`, `.skipped.failed 2.0`, `.window_seconds.max 30.0`, `.sum 31.0`, `.p50 1.0` |
| SUGGEST 카탈로그 없음 | `live_full_stats()`, `ready`, 인자 생략 | `catalog = not_measured` 하나 | 파라미터 `catalog` 없음, 그 밖은 LIVE_FULL과 같음 |
| SUGGEST 런타임 없음 | `live_full_stats()`, None, `CATALOG` | `recognition.runtime`·`.load_seconds`·`.memory_mib_after_load` `not_measured` | 런타임 태그 없음 |
| SUGGEST 불변식 위반 | `suggest_stats(3, 1, (0, 1, 0), 3, (1.0, 3.0))`, `ready`, `CATALOG` | `recognition.counts = inconsistent` 하나 | 어댑터는 예외 없이 옮기고 102가 판정(규칙 3) |

- 수 비교는 `pytest.approx(…, abs=1e-9, rel=0)`(창 `p95`처럼 계산값인 것), 정수에서 온 지표·태그·결측은 `==`.
- 설계 시 읽기 전용 probe(제품 미수정, 저장소 밖 임시 스크립트)로 위 표 전체를 확인했다(같은 어댑터 본문을 임시로 정의해 102 빌더에 넣음).

## 5. 선행 계약과의 관계

| 선행 | 109가 확인·사용하는 것 | 바꾸는 것 |
|---|---|---|
| 089 4절 `catalog`·Q8 `recognition.mode` | 102가 정한 결측 규칙 그대로 | 없음. 카탈로그 해시 출처는 Z2(spec O2) |
| 093 2·3절 | `RecognitionStats`·`SkipReason`·`RecognitionMode`, OFF는 집계 기록 안 함 | 없음 |
| 095 1·4절 | `RuntimeReport`·`RuntimeStatus` 여덟 값, `failure` = 클래스 이름 | 없음 |
| 100 2절 | 격리 실패 `IsolatedRankerError`·`RecognitionTimeout`, 자식 사망은 `ready` + `skipped.failed` | 없음 |
| 102 3·6·10절 | `RecognitionFacts`·`RuntimeFacts`·`RUNTIME_STATUSES`·결측 규칙. 10절 Z4-E 세 대조(키 문자열·보고서 변환·값 집합)를 이 계약이 수행한다 | 없음(102 문서·코드 무수정) |
| 108 | 어댑터 위치(`setlister.pipeline`), `model_dump(mode="json")` → `model_validate`, 예외는 Z2가 잡음, `ast` 의존 검사 | 없음 |
