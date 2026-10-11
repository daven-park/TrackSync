# 002 계약

## API
외부 계약은 바뀌지 않는다. 다만 `GET /jobs/{jobId}`의 `status`가 이제 실제로 `done`/`partial`/`failed`에
도달하고, `progressText`는 규칙대로 `완료 (3/3)`, `부분 완료 (2/3)`, `실패 (0/3)`가 된다.

## 내부 인터페이스

```python
# ingest/pipeline.py — 신규 모듈 설정
CHUNK_EXECUTOR_FACTORY: Callable[[], Executor] = ProcessPoolExecutor

# ingest/pipeline.py — 키워드 인자 추가 (기존 호출부는 그대로 동작)
def process_youtube_job(
    session: Session, source_id: int, url: str, *, processor: ChunkProcessor = stub_processor
) -> None
def process_upload_job(
    session: Session, source_id: int, uploaded_path: str | Path, *, processor: ChunkProcessor = stub_processor
) -> None

# ingest/pipeline.py — 신규
def finalize_source(session: Session, source: SourceRecord) -> None
    """청크 상태만 보고 끝 상태를 정해 커밋한다. 청크를 다시 처리하지 않는다."""
```

흐름: `_extract_chunks_and_finish`(청크 기록, `segmenting`) →
`process_chunks(…, processor, executor_factory=CHUNK_EXECUTOR_FACTORY)` → `finalize_source`.

실행기는 인자가 아니라 **모듈 설정**이다. `BackgroundTasks` 진입점(`run_youtube_job`, `run_upload_job`)은 인자를
받지 않으므로, 테스트는 `SessionLocal`·`DATA_ROOT`처럼 `pipeline.CHUNK_EXECUTOR_FACTORY`를 `ThreadPoolExecutor`로
monkeypatch한다 — 단위 테스트가 실제 프로세스를 띄우지 않게 (CONTRIBUTING.md 5.2: unit은 서브프로세스 없음).
실제 프로세스 풀은 e2e(AC-6)가 검증한다.

끝 상태 결정표:

| `done` 청크 | `failed` 청크 | 끝 상태 |
|---|---|---|
| 전부 | 0 | `done` |
| 1개 이상 | 1개 이상 | `partial` |
| 0 | 전부 | `failed` |

`finalize_source`는 003(재시작 재처리)에서 재사용한다. 004는 여기에 정리를 붙인다.
_2026-10-11 015에서 갱신: 끝 상태를 정하기 전에 구간 병합·후보 트랙을 만들고 같은 커밋에 담는다 ([015 계약](../015-segment-pipeline/contract.md))._
