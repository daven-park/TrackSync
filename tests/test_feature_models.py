import re

import pytest

from setlister.features.chroma import ChromaFeatureExtractor
from setlister.features.datacos_loader import PrecomputedFeatureLoader
from setlister.features.synthetic import SyntheticCoverFeatureExtractor

pytestmark = pytest.mark.unit


def test_every_feature_extractor_names_its_model():
    models = {
        ChromaFeatureExtractor: "chroma@0",
        SyntheticCoverFeatureExtractor: "synthetic@0",
        PrecomputedFeatureLoader: "precomputed@0",
    }

    assert {extractor: extractor.model for extractor in models} == models
    assert all(re.fullmatch(r"\S+@\S+", model) for model in models.values())
