# 002 계약

## API
외부 계약은 바뀌지 않는다. 다만 `GET /jobs/{jobId}`의 `status`가 이제 실제로 `done`/`partial`/`failed`에
도달하고, `progressText`는 규칙대로 `완료 (3/3)`, `부분 완료 (2/3)`, `실패 (0/3)`가 된다.

## 내부 인터페이스

```python
# ingest/pipeline.py — 키워드 인자 추가 (기존 호출부는 그대로 동작)
def process_youtube_job(
    session: Session, source_id: int, url: str, *,
    processor: ChunkProcessor = stub_processor,
    executor_factory: Callable[[], Executor] = ProcessPoolExecutor,
) -> None
def process_upload_job(
    session: Session, source_id: int, uploaded_path: str | Path, *,
    processor: ChunkProcessor = stub_processor,
    executor_factory: Callable[[], Executor] = ProcessPoolExecutor,
) -> None

# ingest/pipeline.py — 신규
def finalize_source(session: Session, source: SourceRecord) -> None
    """청크 상태만 보고 끝 상태를 정해 커밋한다. 청크를 다시 처리하지 않는다."""
```

흐름: `_extract_chunks_and_finish`(청크 기록, `segmenting`) → `process_chunks(…, processor, executor_factory)`
→ `finalize_source`.

끝 상태 결정표:

| `done` 청크 | `failed` 청크 | 끝 상태 |
|---|---|---|
| 전부 | 0 | `done` |
| 1개 이상 | 1개 이상 | `partial` |
| 0 | 전부 | `failed` |

`finalize_source`는 003(재시작 재처리)에서 재사용한다. 004는 여기에 정리를 붙인다.
