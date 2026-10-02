"""
Phase 0 validation: build a synthetic cover-song catalog, index it, and
measure retrieval accuracy with leave-one-out queries.

This does NOT measure real-world recognition accuracy -- the embeddings
are synthetic, not derived from audio. It validates that the indexing and
nearest-neighbor retrieval mechanics correctly recover a performance's
song_id from among its labeled cover group: the plumbing that Phase 1-3
will plug real embeddings into.

Usage:
    uv run python -m setlister.pipeline.evaluate
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import Performance
from setlister.features.synthetic import SyntheticCoverFeatureExtractor
from setlister.index.vector_store import VectorStore


def make_synthetic_performances(n_songs: int = 30, covers_per_song: int = 4) -> list[Performance]:
    performances = []
    for s in range(n_songs):
        song_id = f"song_{s:03d}"
        for c in range(covers_per_song):
            performances.append(
                Performance(
                    performance_id=f"{song_id}_perf_{c}",
                    song_id=song_id,
                    is_original=(c == 0),
                )
            )
    return performances


class EvalResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    top1_accuracy: float
    top5_accuracy: float
    n_queries: int


def evaluate(
    n_songs: int = 30,
    covers_per_song: int = 4,
    noise_std: float = 0.15,
    dim: int = 64,
    seed: int = 0,
) -> EvalResult:
    performances = make_synthetic_performances(n_songs, covers_per_song)
    extractor = SyntheticCoverFeatureExtractor(dim=dim, noise_std=noise_std, seed=seed)

    store = VectorStore(dim=dim)
    vectors = {}
    for p in performances:
        vec = extractor.extract(p)
        vectors[p.performance_id] = vec
        store.add(p.performance_id, vec)

    top1_hits = 0
    top5_hits = 0
    for p in performances:
        results = store.search(vectors[p.performance_id], k=5, exclude_ids={p.performance_id})
        result_song_ids = [rid.rsplit("_perf_", 1)[0] for rid, _ in results]
        if result_song_ids and result_song_ids[0] == p.song_id:
            top1_hits += 1
        if p.song_id in result_song_ids:
            top5_hits += 1

    n = len(performances)
    return EvalResult(top1_accuracy=top1_hits / n, top5_accuracy=top5_hits / n, n_queries=n)


def main() -> None:
    result = evaluate()
    print(f"Queries: {result.n_queries}")
    print(f"Top-1 accuracy: {result.top1_accuracy:.1%}")
    print(f"Top-5 accuracy: {result.top5_accuracy:.1%}")


if __name__ == "__main__":
    main()
