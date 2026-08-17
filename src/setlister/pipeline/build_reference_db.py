"""
Phase 0 CLI: build the reference vector index from pre-extracted audio
features (e.g. Da-TACOS CQT/HPCP vectors) and save it to disk.

This is the production path for once real performance features are
available -- see data/performances_seed.example.json for the expected
input schema. Until real features are wired in, `setlister.pipeline.evaluate`
validates the same indexing/retrieval mechanics against synthetic data.

Usage:
    uv run python -m setlister.pipeline.build_reference_db \
        --performances data/performances_seed.example.json \
        --dim 64 \
        --out data/reference_index
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from setlister.catalog.models import Performance
from setlister.features.datacos_loader import PrecomputedFeatureLoader
from setlister.index.vector_store import VectorStore


def load_performances(path: Path) -> list[Performance]:
    records = json.loads(path.read_text())
    return [Performance(**r) for r in records]


def build_index(performances: list[Performance], dim: int) -> VectorStore:
    extractor = PrecomputedFeatureLoader()
    store = VectorStore(dim=dim)
    for performance in performances:
        vec = extractor.extract(performance)
        store.add(performance.performance_id, vec)
    return store


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the Phase 0 reference embedding index from precomputed features"
    )
    parser.add_argument("--performances", type=Path, required=True)
    parser.add_argument("--dim", type=int, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/reference_index"))
    args = parser.parse_args()

    performances = load_performances(args.performances)
    store = build_index(performances, dim=args.dim)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    store.save(args.out)
    print(f"Indexed {len(store)} performances -> {args.out}")


if __name__ == "__main__":
    main()
