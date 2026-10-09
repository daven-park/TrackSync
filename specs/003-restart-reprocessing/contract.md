# 003 계약

## API
외부 계약 변화 없음. 재시작 후에도 `GET /jobs/{jobId}`가 결국 끝 상태를 보여준다.

## 내부 인터페이스

```python
# ingest/resume.py
def recover_incomplete_sources(session: Session) -> list[int]
    """동기, 빠름. ① 미완료 작업의 done 아닌 청크를 pending으로 (기존 동작)
    ② 청크가 없고 queued/downloading/extracting_audio인 작업은 failed로
    ③ 재처리할(segmenting) 작업 id 목록을 반환한다."""

def reprocess_sources(
    session: Session, source_ids: list[int], *,
    processor: ChunkProcessor = stub_processor,
    executor_factory: Callable[[], Executor] = ProcessPoolExecutor,
) -> None
    """작업마다 pending 청크만 process_chunks → finalize_source(002)."""

def recover_on_startup() -> threading.Thread
    """자기 세션으로 recover_incomplete_sources를 동기 실행한 뒤,
    reprocess_sources를 데몬 스레드에서 시작하고 그 스레드를 반환한다 (테스트가 join할 수 있게)."""
```

`api/main.py`의 lifespan은 `recover_on_startup()`을 호출만 하고 스레드를 기다리지 않는다.
