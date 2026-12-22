from pathlib import Path
from types import ModuleType
from unittest.mock import Mock

import pytest

pytestmark = pytest.mark.unit


@pytest.fixture
def raw_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import raw_045_adapter

    return raw_045_adapter


def test_cpu_device_skips_cuda_requirement(raw_module: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    inference_device = Mock()
    monkeypatch.setattr(raw_module, "inference_device", inference_device)

    assert raw_module.resolve_device("cpu") == ("cpu", None)
    inference_device.assert_not_called()


def test_cuda_device_still_required_by_default(
    raw_module: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    inference_device = Mock(return_value=("cpu", None))
    monkeypatch.setattr(raw_module, "inference_device", inference_device)

    with pytest.raises(AssertionError, match="GTX1080 CUDA environment is required"):
        raw_module.resolve_device("cuda")
    inference_device.assert_called_once_with("cuda")

    inference_device.reset_mock()
    inference_device.return_value = ("cuda:0", "GTX 1080")
    assert raw_module.resolve_device("cuda") == ("cuda:0", "GTX 1080")
    inference_device.assert_called_once_with("cuda")
