# 004 계약

## API
외부 계약 변화 없음.

## 내부 인터페이스

```python
# ingest/pipeline.py
def remove_source_dir(source_id: int) -> None
    """DATA_ROOT/<source_id>를 지운다. 없으면 아무것도 안 한다.
    그 밖의 삭제 오류(권한 등)는 삼키지 않고 올린다 — 조용히 오디오가 남는 것보다 로그가 낫다."""
```

호출 지점 (끝 상태가 정해지는 모든 곳):

| 경로 | 위치 |
|---|---|
| `done` / `partial` / 청크 전부 실패 `failed` | `finalize_source` 끝 (002) |
| 처리 중 예외 → `failed` | `process_youtube_job` / `process_upload_job`의 `except` 블록, `raise` 전 |
| 시작 시 복구로 `failed` | `recover_incomplete_sources` (003) |

순서 규칙: 끝 상태 처리 = 청크 처리 → (015 구간 병합·트랙 후보, 끝 상태 결정과 한 커밋) → (ML 020 곡 인식) → **정리**. 정리는 항상 마지막.
_2026-10-11 015에서 갱신: `finalize_source`가 끝 상태 결정 앞에 병합·후보를 넣고 한 번에 커밋한다 ([015 계약](../015-segment-pipeline/contract.md))._
