"""e2e: the real CNN14 checkpoint on a synthetic file. Skipped where ~/panns_data has no checkpoint (CI)."""

import time
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from setlister.db.models import SegmentLabel
from setlister.segmentation.panns import DEFAULT_CHECKPOINT, PANNS_MODEL, panns_classifier

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        not DEFAULT_CHECKPOINT.exists(), reason=f"no PANNs checkpoint at {DEFAULT_CHECKPOINT}"
    ),
]

SR = 22050


def test_panns_classifier_runs_on_the_real_checkpoint(tmp_path: Path) -> None:
    """10 s of a 220 Hz tone, then 10 s of noise. What the model calls them is its business, not asserted."""
    rng = np.random.default_rng(0)
    tone = 0.3 * np.sin(2 * np.pi * 220 * np.arange(10 * SR) / SR)
    noise = rng.normal(0.0, 0.1, 10 * SR)
    path = tmp_path / "chunk.wav"
    sf.write(path, np.concatenate([tone, noise]).astype(np.float32), SR)

    began = time.perf_counter()
    spans = panns_classifier(str(path))
    elapsed = time.perf_counter() - began

    assert spans[0].start == 0
    assert spans[-1].end == 20
    assert all(a.end == b.start for a, b in zip(spans, spans[1:], strict=False))
    assert {span.model for span in spans} == {PANNS_MODEL}
    assert all(isinstance(span.label, SegmentLabel) for span in spans)
    assert elapsed < 60
