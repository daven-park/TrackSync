# 136 계약

## 1. 봇 확인 판정 (`src/setlister/ingest/youtube.py`)

```python
BOT_CHECK_HINTS = ("sign in to confirm",)


class BotCheckError(TransientError):
    """YouTube asked to confirm we are not a bot. Often clears within seconds to minutes."""


def is_bot_check(stderr: str | bytes | None) -> bool:
    """대소문자 무시, bytes는 failure_category와 같은 방식으로 decode(errors="replace")."""
```

```python
BOT_CHECK_COOLDOWN_SECONDS = 600.0


class BotCheckCooldown:
    """재시도를 다 쓴 봇 확인 뒤 10분은 재시도하지 않는다. 프로세스 안 한 개(모듈 전역 BOT_CHECK_COOLDOWN)."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None: ...
    def exhausted(self) -> None:  # 재시도를 다 쓰고도 봇 확인일 때 부른다(지금 시각 기록)
    def retries_allowed(self) -> bool:  # 마지막 exhausted 뒤 BOT_CHECK_COOLDOWN_SECONDS가 지났거나 한 번도 없으면 True


BOT_CHECK_COOLDOWN = BotCheckCooldown()
```

- 스레드에서 함께 쓰므로 내부 값은 `threading.Lock`으로 지킨다.
- `failure_category`·`_TRANSIENT_STDERR_HINTS`·`report_failure`는 바꾸지 않는다(봇 확인도 분류 이름은 `access`).
- `download_youtube_audio`: `returncode != 0`이고 `is_bot_check(result.stderr)`면 `raise BotCheckError(f"yt-dlp failed to download: {category}")`(category = `access`). 그 밖의 분기는 그대로.

## 2. 링크 조회 재시도 (`src/setlister/ingest/size_check.py`)

```python
LOOKUP_MAX_ATTEMPTS = 3
LOOKUP_BACKOFF_SECONDS = (5.0, 10.0)  # 1→2번째, 2→3번째 시도 사이


def probe_youtube(url: str, *, sleep: Callable[[float], None] = time.sleep) -> YoutubeProbe:
```

- yt-dlp가 `returncode != 0`이고 `is_bot_check(result.stderr)`이며 남은 시도가 있으면:
  `logger.warning("YouTube lookup: access, retry %d/%d in %.0fs", 다음 시도 번호, LOOKUP_MAX_ATTEMPTS, 대기)` 후 `sleep(대기)`, 다시 실행.
- 시작할 때 `BOT_CHECK_COOLDOWN.retries_allowed()`가 False면 시도 횟수를 1로 본다(재시도·대기 없음).
- 마지막 시도(시도 횟수가 1보다 클 때)도 봇 확인이면 `BOT_CHECK_COOLDOWN.exhausted()`를 부른다.
- 마지막 시도도 봇 확인이면 지금처럼 `report_failure("lookup", stderr)` 후 `YoutubeProbeError(_YOUTUBE_VIDEO_UNREADABLE)`.
- 봇 확인이 아닌 실패·타임아웃·OSError·JSON 오류는 지금 동작 그대로(재시도 없음).
- 호출부 `api/routers/jobs.py`는 바꾸지 않는다(기본 `sleep` 사용).

## 3. 다운로드 재시도 대기 (`src/setlister/ingest/pipeline.py`)

```python
DOWNLOAD_MAX_ATTEMPTS = 3  # 그대로
DOWNLOAD_BACKOFF_SECONDS = 30.0  # 새 상수
```

- `retry_with_backoff(..., max_attempts=DOWNLOAD_MAX_ATTEMPTS, retryable_exceptions=(TransientError,), backoff_seconds=DOWNLOAD_BACKOFF_SECONDS)`.
  `BotCheckError`는 `TransientError`의 하위라 따로 적지 않는다.
- 재시도 경고: `retry_with_backoff`에 키워드 `on_retry: Callable[[int, Exception], None] | None = None`(다음 시도 번호, 예외)을 더하고,
  파이프라인은 `logger.warning("YouTube download: %s, retry %d/%d in %.0fs", <예외 메시지의 분류>, n, DOWNLOAD_MAX_ATTEMPTS, DOWNLOAD_BACKOFF_SECONDS)`를 넘긴다.
  분류는 메시지 `"yt-dlp failed to download: <category>"`의 끝 단어(`access`·`network`·`timeout`). 메시지 원문·URL은 넣지 않는다.
- 파이프라인은 다운로드 시작 때 `BOT_CHECK_COOLDOWN.retries_allowed()`가 False면 `max_attempts=1`로 부른다. 재시도를 다 쓰고 마지막 예외가 `BotCheckError`면 `BOT_CHECK_COOLDOWN.exhausted()`를 부른 뒤 지금처럼 실패 처리한다.
- `retry_with_backoff`의 기존 동작(대기는 `time.sleep(backoff_seconds)`, 마지막 시도 뒤 예외 그대로)은 바꾸지 않는다.
