"""Sony nsqeuc geometry on raw vectors, with stable CPU accumulation."""

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt


def raw_song_scores(
    q: npt.NDArray[np.float32], r: npt.NDArray[np.float32], ids: Sequence[str]
) -> list[tuple[str, float]]:
    if (
        q.ndim != 2
        or r.ndim != 2
        or not len(q)
        or not len(r)
        or not q.shape[1]
        or q.shape[1] != r.shape[1]
        or len(ids) != len(r)
        or any(not name for name in ids)
        or not np.isfinite(q).all()
        or not np.isfinite(r).all()
    ):
        raise ValueError("raw distances require finite nonempty 2D arrays with matching dimensions and IDs")
    query = q.astype(np.float64)
    references = r.astype(np.float64)
    distances = np.maximum(
        (query * query).sum(axis=1)[:, None]
        + (references * references).sum(axis=1)[None, :]
        - 2 * query @ references.T,
        0,
    )
    best: dict[str, float] = {}
    for name, distance in zip(ids, distances.min(axis=0) / q.shape[1], strict=True):
        best[name] = min(best.get(name, float("inf")), float(distance))
    return sorted(best.items(), key=lambda row: (row[1], row[0]))
