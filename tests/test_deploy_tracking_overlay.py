import re
from pathlib import Path, PurePosixPath
from typing import TypedDict
from urllib.parse import urlsplit

import pytest
import yaml

from setlister.tracking.config import load_tracking_config

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ["python", "/opt/tracksync/live_tracking.py", "--dev"]
ENVIRONMENT = {
    "SETLISTER_TRACKING_URI": "http://mlflow:5000",
    "SETLISTER_TRACKING_EXPERIMENT": "TrackSync/service-analysis-dev",
    "SETLISTER_TRACKING_SALT": "${SETLISTER_TRACKING_SALT:?set SETLISTER_TRACKING_SALT}",
    "SETLISTER_GIT_SHA": "${TRACKSYNC_RELEASE_TAG:?set TRACKSYNC_RELEASE_TAG}",
}
SUBSTITUTIONS = [
    "SETLISTER_TRACKING_SALT:?set SETLISTER_TRACKING_SALT",
    "TRACKSYNC_RELEASE_TAG:?set TRACKSYNC_RELEASE_TAG",
]


class Volume(TypedDict):
    type: str
    source: str
    target: str
    read_only: bool
    bind: dict[str, bool]


VOLUME: Volume = {
    "type": "bind",
    "source": "../scripts/live_tracking.py",
    "target": "/opt/tracksync/live_tracking.py",
    "read_only": True,
    "bind": {"create_host_path": False},
}


class Service(TypedDict, total=False):
    command: list[str]
    environment: dict[str, str]
    volumes: list[Volume]


class Compose(TypedDict):
    services: dict[str, Service]


def _read(name: str = "compose.tracking.yaml") -> str:
    return (ROOT / "deploy" / name).read_text(encoding="utf-8")


def _load(name: str = "compose.tracking.yaml") -> Compose:
    compose: Compose = yaml.safe_load(_read(name))
    return compose


def test_overlay_only_adds_the_backend_launch() -> None:
    overlay = _load()
    assert set(overlay) == {"services"}
    assert set(overlay["services"]) == {"backend"}
    assert set(overlay["services"]["backend"]) == {"command", "environment", "volumes"}
    assert "command" not in _load("compose.yaml")["services"]["backend"]


def test_backend_runs_the_mounted_launcher_in_dev_mode() -> None:
    backend = _load()["services"]["backend"]
    assert backend["command"] == COMMAND
    assert backend["volumes"] == [VOLUME]
    assert VOLUME["target"] == backend["command"][1]
    source = (ROOT / "deploy" / VOLUME["source"]).resolve()
    assert source == (ROOT / "scripts" / "live_tracking.py").resolve()
    assert source.is_file()
    for volume in _load("compose.yaml")["services"]["backend"]["volumes"]:
        assert not PurePosixPath(VOLUME["target"]).is_relative_to(volume["target"])


def test_tracking_environment_reaches_the_dev_mlflow() -> None:
    environment = _load()["services"]["backend"]["environment"]
    assert environment == ENVIRONMENT
    uri = urlsplit(environment["SETLISTER_TRACKING_URI"])
    services = _load("compose.mlflow.yaml")["services"]
    assert uri.hostname in services
    command = services["mlflow"]["command"]
    (hosts,) = [arg.removeprefix("--allowed-hosts=") for arg in command if arg.startswith("--allowed-hosts=")]
    assert uri.netloc in hosts.split(",")
    assert environment.keys().isdisjoint(_load("compose.yaml")["services"]["backend"]["environment"])


def test_overlay_secrets_come_only_from_the_runtime() -> None:
    text = _read()
    assert re.findall(r"\$\{([^}]*)\}", text) == SUBSTITUTIONS
    assert "SETLISTER_TRACKING_OUTBOX_PATH" not in text
    assert "SETLISTER_TRACKING_TIMEOUT_SECONDS" not in text
    environment = _load()["services"]["backend"]["environment"]
    assert environment["SETLISTER_TRACKING_SALT"] == ENVIRONMENT["SETLISTER_TRACKING_SALT"]


def test_substituted_environment_is_a_valid_dev_configuration() -> None:
    environment = _load()["services"]["backend"]["environment"]
    assert environment == ENVIRONMENT
    values = {
        ENVIRONMENT["SETLISTER_TRACKING_SALT"]: "s" * 32,
        ENVIRONMENT["SETLISTER_GIT_SHA"]: "abc1234",
    }
    config = load_tracking_config({key: values.get(value, value) for key, value in environment.items()})
    assert config is not None
    assert config.uri == "http://mlflow:5000"
    assert config.experiment == "TrackSync/service-analysis-dev"
    assert config.git_sha == "abc1234"
    assert config.salt == b"s" * 32
