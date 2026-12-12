"""Explain stored embedding geometry without proposing labels or changing acceptance rules."""

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict

from setlister.pipeline.raw_distance import raw_song_scores
from setlister.pipeline.recognition_eval import song_scores


class ReferenceGeometry(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: str
    reference_index: int
    query_norm: float
    reference_norm: float
    raw_distance: float
    cosine: float
    radial_term: float
    directional_term: float


class RetrievalDiagnosis(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    raw_ranking: list[tuple[str, float]]
    cosine_ranking: list[tuple[str, float]]
    expected_raw_rank: int
    expected_cosine_rank: int
    chunks: list[ReferenceGeometry]


def diagnose_query(
    query: npt.NDArray[np.float32],
    references: npt.NDArray[np.float32],
    ids: Sequence[str],
    expected_id: str,
) -> RetrievalDiagnosis:
    """Decompose raw distance into radial and directional terms for a single stored query."""
    if query.ndim != 1:
        raise ValueError("diagnosis requires a single one-dimensional query")
    raw = raw_song_scores(query[None, :], references, ids)
    q64, r64 = query.astype(np.float64), references.astype(np.float64)
    q_norm = float(np.linalg.norm(q64))
    r_norms = np.linalg.norm(r64, axis=1)
    if q_norm == 0 or np.any(r_norms == 0):
        raise ValueError("diagnosis requires nonzero vector norms")
    if expected_id not in ids:
        raise ValueError("expected song is absent from reference IDs")
    q_unit = np.asarray(query / np.maximum(np.linalg.norm(query), 1e-12), dtype=np.float32)
    r_unit = np.asarray(
        references / np.maximum(np.linalg.norm(references, axis=1, keepdims=True), 1e-12), dtype=np.float32
    )
    cosines = np.asarray(q_unit @ r_unit.T, dtype=np.float32)
    cosine = song_scores(q_unit[None, :], r_unit, ids)
    chunks: list[ReferenceGeometry] = []
    dimensions = query.shape[0]
    for index, name in enumerate(ids):
        ref_norm = float(r_norms[index])
        alignment = float(np.clip((q64 @ r64[index]) / (q_norm * ref_norm), -1, 1))
        chunks.append(
            ReferenceGeometry(
                song_id=name,
                reference_index=index,
                query_norm=q_norm,
                reference_norm=ref_norm,
                raw_distance=float(np.square(q64 - r64[index]).sum() / dimensions),
                cosine=float(cosines[index]),
                radial_term=(q_norm - ref_norm) ** 2 / dimensions,
                directional_term=2 * q_norm * ref_norm * (1 - alignment) / dimensions,
            )
        )
    return RetrievalDiagnosis(
        raw_ranking=raw,
        cosine_ranking=cosine,
        expected_raw_rank=[name for name, _ in raw].index(expected_id) + 1,
        expected_cosine_rank=[name for name, _ in cosine].index(expected_id) + 1,
        chunks=chunks,
    )
