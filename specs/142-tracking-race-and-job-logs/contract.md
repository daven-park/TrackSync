# 142 계약

## 1. 보냄 표시 (`src/setlister/tracking/outbox.py`)

`mark_event_sent`만 바꾼다. `finalize`(종료 이벤트)는 그대로 `_send_event`를 쓴다(종료 이벤트는 대체되지 않는다).

```python
def mark_event_sent(self, claim: Claim, seq: int, *, now_ms: int) -> None:
    with self._engine.begin() as conn:
        try:
            _send_event(conn, claim, seq, now_ms)
        except LeaseLostError:
            raise
        except OutboxError:
            state = conn.scalar(
                select(_EVENTS.c.state).where(
                    _EVENTS.c.analysis_key == claim.analysis_key, _EVENTS.c.seq == seq
                )
            )
            if state != EventState.SUPERSEDED:
                raise
```

- `_send_event`가 먼저 `_update_owned`로 임대를 확인하므로 임대를 잃었으면 지금처럼 `LeaseLostError`. `LeaseLostError`는 `OutboxError`의 하위(105줄)라서 `except LeaseLostError: raise`를 먼저 둔다.
- `superseded`일 때 트랜잭션 안의 `_update_owned`가 바꾼 `updated_ms`는 그대로 커밋돼도 된다.

## 2. 송신기

코드 변경 없음. 1절 덕분에 `_send_events`의 반복이 이어지고, 같은 패스에서 claim 때 받은 목록의 나머지를 보낸 뒤 `release`한다. 새 진행 이벤트는 `next_attempt_ms`가 이미 있어 다음 패스에서 잡힌다.

## 3. 분석 진입점 (`src/setlister/ingest/pipeline.py`)

```python
# 64줄의 기존 logger = logging.getLogger(__name__)를 쓴다


def run_youtube_job(source_id: int, url: str, *, processor: ChunkProcessor = stub_processor) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    timer = fresh_analysis_timer()
    try:
        with SessionLocal() as session:
            ...  # 지금 본문 그대로
    except Exception as exc:
        logger.warning("Analysis failed for source %d: %s", source_id, type(exc).__name__)
```

`run_upload_job`도 같다. 메시지 원문 `Analysis failed for source %d: %s`, 인자는 `source_id`와 `type(exc).__name__`. `exc_info`를 넘기지 않는다.
