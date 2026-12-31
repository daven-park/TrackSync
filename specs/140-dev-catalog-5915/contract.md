# 140 계약

## 1. 곡별 최고 점수 (`src/setlister/recognition/clews.py`)

```python
@dataclass(frozen=True)
class SongIndex:
    """참조 벡터를 곡 id 순으로 정렬해 둔 것. ClewsSongRanker가 초기화 때 한 번 만든다."""

    references: npt.NDArray[np.float32]  # 곡 id 순으로 정렬한 정규화 벡터
    song_ids: tuple[str, ...]  # 고유 곡 id, 오름차순
    starts: npt.NDArray[np.intp]  # 각 곡의 첫 줄 위치(np.maximum.reduceat용)


def song_index(references: npt.NDArray[np.float32], reference_ids: Sequence[str]) -> SongIndex: ...


def indexed_song_scores(query: npt.NDArray[np.float32], index: SongIndex) -> list[tuple[str, float]]:
    """song_scores와 같은 결과: 곡마다 (query @ ref.T)의 최댓값, (-점수, 곡 id) 순."""
```

- 구현: `chunk = (query @ index.references.T).max(axis=0)`, `best = np.maximum.reduceat(chunk, index.starts)`,
  정렬은 `np.lexsort((ids_array, -best))`처럼 (-점수, 곡 id) 순. 반환은 `[(song_id, float(score)), ...]` 전체(지금 `song_scores`와 같은 모양).
- 정렬은 `np.argsort(reference_ids, kind="stable")`로 한 번. `song_scores`(기존 함수)는 그대로 둔다(다른 곳이 쓴다 — `history_eval.py`, `pipeline/retrieval_diagnostics.py`).
- `ClewsSongRanker.__init__`은 `self._index = song_index(normalized(raw), ids)`를 만들고, `rank`는 `indexed_song_scores(normalized(raw), self._index)[:3]`을 쓴다.

## 2. 번들 (`src/setlister/recognition/bundle.py`)

```python
CLEWS_140_HASHES = MappingProxyType(
    {
        **FILE_HASHES,  # 같은 키 순서
        "references.npz": "e31752c781ecee04ebd11d306d3d2db6af1a29e8bdcbb7dfe69ab16f4c370bfa",
        "catalog.json": "5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095",
    }
)
# BUNDLE_HASHES에 "clews-140": CLEWS_140_HASHES를 네 번째로
SUGGESTION_CONFIDENCE = 0.80
```

나머지 6개 파일 해시는 069와 같다(`clews-140/bundle-hashes.json`으로 확인).

## 3. 배포

- `deploy/compose.recognition.yaml` 첫 줄 주석: `# Dev only (specs/123, 128, 129, 140). release-compose.sh adds it with the newest installed bundle.`
- `deploy/gcp/release-compose.sh`(`test` 가지): `for name in clews-140 clews-129 clews-127 clews-069; do`.
- `deploy/gcp/install-recognition-bundle.sh`: 사용법 `usage: $0 <staging-dir> [clews-069|clews-127|clews-129|clews-140]`, `clews-140` 표는 069 표에서 두 줄만 2절 값.
- `tests/check_recognition_release.sh`: 129 검사를 본떠 140 우선·129 대체 검사와 설치 이름 검사를 더한다.

## 4. Dev 설치 (Claude, 승인된 Dev 절차)

128·129와 같다: 바뀐 2개 파일(`catalog.json`, `references.npz` 47 MB)만 VM 홈으로 올려 `clews-069` 6개 파일과 합쳐
`install-recognition-bundle.sh <staging> clews-140`. 릴리스 전 develop 포함·진행 중 분석 없음 확인.
