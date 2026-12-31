# 135 계약

## 0. 앱 로그 설정 (`src/setlister/api/log_setup.py` 새 파일)

```python
LOG_LEVEL_ENV = "SETLISTER_LOG_LEVEL"
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
HANDLER_NAME = "setlister-stderr"
LOG_FORMAT = "%(levelname)s: %(name)s: %(message)s"


def configure_logging(environ: Mapping[str, str]) -> None:
    """SETLISTER_LOG_LEVEL이 있으면 setlister 로거에 그 수준과 stderr 처리기 하나를 붙인다."""
```

- 값이 없거나 빈 문자열 → 아무것도 하지 않는다.
- `LOG_LEVELS`에 없는 값 → `ValueError(f"{LOG_LEVEL_ENV} must be one of DEBUG, INFO, WARNING, ERROR, got {value!r}")`.
- `logging.getLogger("setlister").setLevel(value)`. 이름이 `HANDLER_NAME`인 처리기가 없을 때만 `logging.StreamHandler()`(stderr)에
  `logging.Formatter(LOG_FORMAT)`와 이름을 붙여 더한다(두 번 불러도 1개). `propagate`는 그대로 둔다.
- `api/main.py` `lifespan`: `jwt_secret()` 바로 다음 줄에서 `configure_logging(os.environ)`.
- `deploy/backend.Dockerfile` 런타임 `ENV` 묶음 마지막에 `SETLISTER_LOG_LEVEL=INFO`.

## 1. 구간 분류 로그 (`src/setlister/ingest/orchestrator.py` `process_chunks`)

시그니처에 키워드 하나를 더한다: `clock: Callable[[], float] = time.monotonic`(기존 호출부는 바꾸지 않는다).

```python
started = clock()
# 시작 로그(조각이 있을 때) → 제출
with executor_factory() as executor:
    future_to_chunk = {executor.submit(processor, chunk.audio_path): chunk for chunk in chunks}
    for future, chunk in future_to_chunk.items():
        future.add_done_callback(<조각 로그를 남기는 함수>)  # 끝나는 순간(끝난 순서대로) 불린다
# 실행기를 나온 뒤의 상태·구간 저장·commit은 지금 그대로.
# 마지막에 요약 한 줄.
```

메시지(로거 `setlister.ingest.orchestrator`, `%` 인자 형식 그대로):

| 언제 | 수준 | 메시지 | 인자 |
|---|---|---|---|
| 제출 직후 | INFO | `"Segmenting source %d: %d chunks"` | `source_id`, `len(chunks)` |
| 조각 성공 | INFO | `"Chunk %d done for source %d (%d/%d) after %.1fs"` | `chunk.chunk_index`, `source_id`, 끝난 순번(1부터), `len(chunks)`, `clock() - started` |
| 조각 실패 | WARNING | `"Chunk %d failed for source %d (%d/%d) after %.1fs"` + `exc_info=<그 예외>` | 위와 같음 |
| commit 뒤 | INFO | `"Segmenting finished for source %d: %d done, %d failed in %.1fs"` | `source_id`, 성공 수, 실패 수, `clock() - started` |

- `source_id`는 `chunks[0].source_id`. `chunks`가 비면 로그를 남기지 않는다(동작도 지금 그대로).
- 조각 로그는 `Future.add_done_callback`으로 남긴다. **실행기 블록 안에서 `as_completed`·`result()`·`exception()`으로 기다리지 않는다**: 테스트용 가짜 실행기(`tests/test_orchestrator.py` `ReverseExecutor`)처럼 `__exit__`에서야 Future를 끝내는 실행기가 있어 기다리면 멈춘다. 콜백은 다른 스레드에서 불릴 수 있으므로 끝난 순번은 `threading.Lock`으로 센다. 콜백 안에서는 `future.cancelled()`면 실패로 보고 `exc_info` 없이, 아니면 `future.exception()`(이미 끝났으므로 기다리지 않음)으로 예외를 얻는다. 콜백 안에서 로그 외 다른 일(DB)은 하지 않는다.
- 실패 예외는 콜백의 `future.exception()`으로 얻는다. 실행기를 나온 뒤의 기존 `future.result()` 처리(상태 `FAILED`)는 그대로.
- 조각 오디오 경로·영상 정보는 메시지에 넣지 않는다.

## 2. 곡명 추천 요약 (`src/setlister/ingest/pipeline.py` `_suggest_songs`) — 2026-12-30 수정

처음 설계는 `recognize_candidates` 안에 두었으나, 파이프라인이 그 함수를 **트랙마다 한 번씩** 부르므로(`_suggest_songs`, 트랙 하나씩 `[track]`) Dev 작업 7에서 요약이 43줄 찍혔다. 요약은 모든 트랙을 합친 뒤 한 번 남긴다. `candidates.py`의 요약 로그는 지운다.

아래 원래 문구·인자 규칙은 그대로이되 위치가 `_suggest_songs`의 `combine_stats(...)` 결과로 바뀐다:

SUGGEST이고 `candidates`가 비어 있지 않을 때, 반환 직전에 INFO 한 줄(로거 `setlister.recognition.candidates`):

```
"Song suggestions for source %d: %d candidates, %d ranked, skipped %d no_window / %d empty / %d failed, %d windows, inference %.1fs"
```

인자(합친 통계 `combined`): `source_id`, `combined.candidates`, `combined.ranked`, `combined.skipped[NO_WINDOW]`, `combined.skipped[EMPTY]`, `combined.skipped[FAILED]`, `len(combined.window_seconds)`, `math.fsum(combined.window_seconds)`.
로거는 `setlister.ingest.pipeline`. `combined.mode`가 SUGGEST이고 `combined.candidates > 0`일 때만 남긴다(예외로 중간에 멈춘 경우도 합친 만큼 남긴다).

- 시간은 이미 잰 `window_seconds`의 합을 쓴다. `clock`을 더 부르지 않는다(기존 테스트가 `clock` 호출 수를 센다).
- OFF·런타임 없음·후보 0개면 로그 없음. 통계·저장은 그대로.
