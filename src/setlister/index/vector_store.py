from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import numpy.typing as npt


class VectorStore:
    """
    Brute-force cosine-similarity nearest-neighbor index backed by numpy.

    Sized for reference catalogs up to a few thousand vectors -- swap for
    FAISS or pgvector (see DESIGN.md Phase 5) once the catalog outgrows
    what a dense numpy matmul can search in acceptable time.
    """

    def __init__(self, dim: int):
        self.dim = dim
        self._vectors = np.empty((0, dim), dtype=np.float32)
        self._ids: list[str] = []

    def add(self, vector_id: str, vector: npt.NDArray[np.floating]) -> None:
        vector = np.asarray(vector, dtype=np.float32).reshape(1, -1)
        if vector.shape[1] != self.dim:
            raise ValueError(f"expected dim {self.dim}, got {vector.shape[1]}")
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
        self._vectors = np.vstack([self._vectors, vector])
        self._ids.append(vector_id)

    def search(
        self, query: npt.NDArray[np.floating], k: int = 5, exclude_ids: set[str] | None = None
    ) -> list[tuple[str, float]]:
        if not self._ids:
            return []
        q = np.asarray(query, dtype=np.float32)
        norm = np.linalg.norm(q)
        if norm > 0:
            q = q / norm
        sims = self._vectors @ q
        order = np.argsort(-sims)

        results: list[tuple[str, float]] = []
        for i in order:
            vector_id = self._ids[i]
            if exclude_ids and vector_id in exclude_ids:
                continue
            results.append((vector_id, float(sims[i])))
            if len(results) >= k:
                break
        return results

    def save(self, path: str | Path) -> None:
        path = Path(path)
        np.save(path.with_suffix(".vectors.npy"), self._vectors)
        path.with_suffix(".ids.json").write_text(json.dumps(self._ids))

    @classmethod
    def load(cls, path: str | Path) -> VectorStore:
        path = Path(path)
        vectors = np.load(path.with_suffix(".vectors.npy"))
        ids = json.loads(path.with_suffix(".ids.json").read_text())
        if not isinstance(ids, list) or not all(isinstance(vector_id, str) for vector_id in ids):
            raise ValueError(f"expected {path.with_suffix('.ids.json')} to contain a JSON array of strings")
        if len(ids) != vectors.shape[0]:
            raise ValueError(
                f"{len(ids)} ids but {vectors.shape[0]} vectors -- index files are inconsistent/corrupt"
            )
        store = cls(dim=vectors.shape[1])
        store._vectors = vectors
        store._ids = ids
        return store

    @property
    def ids(self) -> list[str]:
        """The ids in insertion order (a copy)."""
        return list(self._ids)

    def __len__(self) -> int:
        return len(self._ids)
