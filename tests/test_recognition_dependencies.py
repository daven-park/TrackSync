"""The CLEWS runtime dependencies are pinned in the ml group and checked in the backend image (specs/123)."""

import tomllib
from importlib.metadata import version
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
PINS = {"nnAudio": "0.3.3", "einops": "0.8.0", "omegaconf": "2.3.0"}


def test_ml_group_pins_research_versions() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert project["dependency-groups"]["ml"][-3:] == [f"{name}=={pin}" for name, pin in PINS.items()]


def test_installed_versions_match_pins() -> None:
    assert {name: version(name) for name in PINS} == PINS


def test_backend_image_imports_clews_dependencies() -> None:
    dockerfile = (ROOT / "deploy" / "backend.Dockerfile").read_text(encoding="utf-8")

    assert dockerfile.count("--no-default-groups --group ml --no-install-project") == 1
    assert dockerfile.count("import yt_dlp_ejs, nnAudio, einops, omegaconf") == 1
