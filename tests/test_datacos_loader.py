import numpy as np
import pytest

from setlister.catalog.models import Performance
from setlister.features.datacos_loader import PrecomputedFeatureLoader

pytestmark = pytest.mark.unit


def test_extract_loads_and_normalizes_1d_feature_vector(tmp_path):
    path = tmp_path / "feat.npy"
    np.save(path, np.array([3.0, 4.0]))

    vec = PrecomputedFeatureLoader().extract(
        Performance(performance_id="p", song_id="s", source_path=str(path))
    )

    assert np.allclose(vec, [0.6, 0.8])


def test_extract_mean_pools_2d_feature_matrix(tmp_path):
    path = tmp_path / "feat.npy"
    np.save(path, np.array([[1.0, 0.0], [3.0, 0.0]]))

    vec = PrecomputedFeatureLoader().extract(
        Performance(performance_id="p", song_id="s", source_path=str(path))
    )

    assert np.allclose(vec, [1.0, 0.0])


def test_extract_without_source_path_raises_value_error():
    with pytest.raises(ValueError, match="no source_path"):
        PrecomputedFeatureLoader().extract(Performance(performance_id="p", song_id="s"))


def test_extract_handles_zero_vector_without_dividing_by_zero(tmp_path):
    path = tmp_path / "feat.npy"
    np.save(path, np.array([0.0, 0.0]))

    vec = PrecomputedFeatureLoader().extract(
        Performance(performance_id="p", song_id="s", source_path=str(path))
    )

    assert np.array_equal(vec, [0.0, 0.0])


def test_extract_rejects_unexpected_array_shape(tmp_path):
    path = tmp_path / "feat.npy"
    np.save(path, np.zeros((2, 2, 2)))  # 3D -- not a valid 1D/2D feature array

    with pytest.raises(ValueError, match="expected a 1D or 2D"):
        PrecomputedFeatureLoader().extract(
            Performance(performance_id="p", song_id="s", source_path=str(path))
        )
