from __future__ import annotations

from pathlib import Path
from typing import TypedDict

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "brainicism/bgutil-ytdlp-pot-provider:2.0.2@sha256:"
    "d7d34108b76e52c7d3b575fe9e797e4bf41c1b2a08f80c5292eff6f851ce8472"
)


class Healthcheck(TypedDict):
    test: list[str]
    interval: str
    timeout: str
    retries: int
    start_period: str


class Service(TypedDict, total=False):
    image: str
    read_only: bool
    tmpfs: list[str]
    cap_drop: list[str]
    security_opt: list[str]
    mem_limit: str
    cpus: float
    pids_limit: int
    healthcheck: Healthcheck
    restart: str
    logging: dict[str, str | dict[str, str]]
    depends_on: dict[str, dict[str, str]]
    volumes: list[dict[str, str | bool | dict[str, bool]]]


Compose = TypedDict(
    "Compose",
    {"services": dict[str, Service], "x-logging": dict[str, str | dict[str, str]]},
)


def _read() -> str:
    return (ROOT / "deploy/compose.youtube-pot.yaml").read_text(encoding="utf-8")


def _load() -> Compose:
    overlay = yaml.safe_load(_read())
    assert isinstance(overlay, dict)
    assert isinstance(overlay.get("services"), dict)
    assert isinstance(overlay.get("x-logging"), dict)
    for service in overlay["services"].values():
        assert isinstance(service, dict)
    return overlay


def test_overlay_adds_only_the_provider_and_the_backend_config() -> None:
    overlay = _load()
    assert set(overlay) == {"x-logging", "services"}
    assert set(overlay["services"]) == {"pot", "backend"}
    assert set(overlay["services"]["pot"]) == {
        "image",
        "read_only",
        "tmpfs",
        "cap_drop",
        "security_opt",
        "mem_limit",
        "cpus",
        "pids_limit",
        "healthcheck",
        "restart",
        "logging",
    }
    assert set(overlay["services"]["backend"]) == {"depends_on", "volumes"}


def test_provider_is_pinned_and_hardened() -> None:
    overlay = _load()
    provider = overlay["services"]["pot"]
    assert provider["image"] == IMAGE
    assert provider["read_only"] is True
    assert provider["tmpfs"] == ["/tmp"]
    assert provider["cap_drop"] == ["ALL"]
    assert provider["security_opt"] == ["no-new-privileges:true"]
    assert provider["mem_limit"] == "256m"
    assert provider["cpus"] == 0.5
    assert provider["pids_limit"] == 128
    assert provider["restart"] == "unless-stopped"
    assert (
        provider["logging"]
        == overlay["x-logging"]
        == {
            "driver": "json-file",
            "options": {"max-size": "10m", "max-file": "3"},
        }
    )


def test_provider_healthcheck_pings_the_local_port() -> None:
    assert _load()["services"]["pot"]["healthcheck"] == {
        "test": [
            "CMD",
            "node",
            "-e",
            "fetch('http://127.0.0.1:4416/ping').then(r => process.exit(r.ok ? 0 : 1))"
            ".catch(() => process.exit(1))",
        ],
        "interval": "15s",
        "timeout": "5s",
        "retries": 8,
        "start_period": "20s",
    }


def test_backend_waits_for_the_provider_and_mounts_the_config_read_only() -> None:
    backend = _load()["services"]["backend"]
    assert backend["depends_on"] == {"pot": {"condition": "service_healthy"}}
    assert backend["volumes"] == [
        {
            "type": "bind",
            "source": "./yt-dlp-pot.conf",
            "target": "/home/tracksync/.config/yt-dlp/config",
            "read_only": True,
            "bind": {"create_host_path": False},
        }
    ]


def test_config_points_yt_dlp_at_the_provider() -> None:
    assert (ROOT / "deploy/yt-dlp-pot.conf").read_bytes() == (
        b'--extractor-args "youtubepot-bgutilhttp:base_url=http://pot:4416"\n'
    )


def test_overlay_has_no_substitutions() -> None:
    assert "${" not in _read()
