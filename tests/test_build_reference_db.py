import json
import sys

import numpy as np
import pytest
from pydantic import ValidationError

from setlister.catalog.models import Performance
from setlister.index.vector_store import VectorStore
from setlister.pipeline.build_reference_db import build_index, load_performances, main

pytestmark = pytest.mark.unit


def test_load_performances_parses_json_records(tmp_path):
    path = tmp_path / "performances.json"
    path.write_text(
        json.dumps([{"performance_id": "p1", "song_id": "s1", "is_original": True, "source_path": "x.npy"}])
    )

    performances = load_performances(path)

    assert len(performances) == 1
    assert performances[0].performance_id == "p1"
    assert performances[0].song_id == "s1"


def test_load_performances_rejects_record_missing_required_field(tmp_path):
    path = tmp_path / "performances.json"
    path.write_text(json.dumps([{"performance_id": "p1"}]))  # missing song_id

    with pytest.raises(ValidationError, match="song_id"):
        load_performances(path)


def test_build_index_extracts_and_adds_each_performance(tmp_path):
    feature_path = tmp_path / "feat.npy"
    np.save(feature_path, np.array([1.0, 0.0]))
    performances = [Performance(performance_id="p1", song_id="s1", source_path=str(feature_path))]

    store = build_index(performances, dim=2)

    assert isinstance(store, VectorStore)
    assert len(store) == 1


def test_main_builds_and_saves_index(tmp_path, monkeypatch):
    feature_path = tmp_path / "feat.npy"
    np.save(feature_path, np.array([1.0, 0.0]))

    performances_path = tmp_path / "performances.json"
    performances_path.write_text(
        json.dumps([{"performance_id": "p1", "song_id": "s1", "source_path": str(feature_path)}])
    )

    out_path = tmp_path / "out" / "index"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_reference_db",
            "--performances",
            str(performances_path),
            "--dim",
            "2",
            "--out",
            str(out_path),
        ],
    )

    main()

    assert out_path.with_suffix(".vectors.npy").exists()
