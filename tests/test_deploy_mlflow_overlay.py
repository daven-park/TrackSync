import re
from pathlib import Path
from typing import TypedDict, cast
from urllib.parse import urlsplit

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[1]
IMAGE = (
    "ghcr.io/mlflow/mlflow:v3.18.2@sha256:fd627a926b12cc242fa12617b5709dfe3b272a842b85ede1d7117a3edd4ee5e7"
)
ALLOWED_HOSTS = ("mlflow:5000", "127.0.0.1:5000", "localhost:15000", "127.0.0.1:15000")
CORS_ORIGINS = ("http://localhost:15000", "http://127.0.0.1:15000")
STATE_SOURCE = "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/mlflow"
COMMAND = (
    "mlflow",
    "server",
    "--host=0.0.0.0",
    "--port=5000",
    "--workers=1",
    "--backend-store-uri=sqlite:////mlflow/mlflow.db",
    "--artifacts-destination=/mlflow/artifacts",
    "--serve-artifacts",
    f"--allowed-hosts={','.join(ALLOWED_HOSTS)}",
    f"--cors-allowed-origins={','.join(CORS_ORIGINS)}",
)


class Healthcheck(TypedDict):
    test: list[str]
    interval: str
    timeout: str
    retries: int
    start_period: str


class Service(TypedDict, total=False):
    image: str
    command: list[str]
    ports: list[str]
    volumes: list[dict[str, object]]
    healthcheck: Healthcheck
    mem_limit: str
    cpus: float
    pids_limit: int
    restart: str
    logging: dict[str, object]
    environment: dict[str, str]


Compose = TypedDict("Compose", {"services": dict[str, Service], "x-logging": dict[str, object]})


def _read(name: str = "compose.mlflow.yaml") -> str:
    return (ROOT / "deploy" / name).read_text(encoding="utf-8")


def _load(name: str = "compose.mlflow.yaml") -> Compose:
    return cast(Compose, yaml.safe_load(_read(name)))


def _mlflow() -> Service:
    return _load()["services"]["mlflow"]


def _option(command: list[str], flag: str) -> str:
    (value,) = [arg.split("=", 1)[1] for arg in command if arg.startswith(f"{flag}=")]
    return value


def test_overlay_defines_only_the_mlflow_service() -> None:
    overlay = _load()
    assert set(overlay) == {"x-logging", "services"}
    services = overlay["services"]
    assert set(services) == {"mlflow"}
    base_services = _load("compose.yaml")["services"]
    assert set(base_services) == {"backend", "frontend", "proxy"}
    assert set(services).isdisjoint(base_services)
    forbidden = {
        "depends_on",
        "env_file",
        "build",
        "networks",
        "network_mode",
        "profiles",
        "secrets",
        "expose",
        "extra_hosts",
        "privileged",
        "cap_add",
    }
    assert forbidden.isdisjoint(services["mlflow"])


def test_image_is_pinned_to_the_verified_digest() -> None:
    image = _mlflow()["image"]
    assert image == IMAGE
    assert re.search(r"@sha256:[0-9a-f]{64}$", image)


def test_server_command_is_exact() -> None:
    command = _mlflow()["command"]
    assert command == list(COMMAND)
    assert command.count("--workers=1") == 1
    assert command.count("--serve-artifacts") == 1
    assert sum(arg.startswith("--backend-store-uri=sqlite:////mlflow/") for arg in command) == 1
    assert sum(arg.startswith("--artifacts-destination=/mlflow/") for arg in command) == 1


def test_host_and_origin_allowlists_are_private_and_explicit() -> None:
    command = _mlflow()["command"]
    hosts = tuple(_option(command, "--allowed-hosts").split(","))
    origins = tuple(_option(command, "--cors-allowed-origins").split(","))
    assert hosts == ALLOWED_HOSTS
    assert origins == CORS_ORIGINS
    assert all("*" not in item for item in hosts + origins)
    assert {host.split(":")[0] for host in hosts} <= {"mlflow", "127.0.0.1", "localhost"}
    assert all(origin.startswith("http://") for origin in origins)
    assert {urlsplit(origin).hostname for origin in origins} <= {"127.0.0.1", "localhost"}
    assert "TRACKSYNC_HOST" not in _read()


def test_port_is_loopback_only_and_matches_the_tunnel() -> None:
    service = _mlflow()
    assert service["ports"] == ["127.0.0.1:15000:5000"]
    _, host_port, container_port = service["ports"][0].split(":")
    command = service["command"]
    hosts = _option(command, "--allowed-hosts").split(",")
    origins = _option(command, "--cors-allowed-origins").split(",")
    for host in ("localhost", "127.0.0.1"):
        assert f"{host}:{host_port}" in hosts
        assert f"http://{host}:{host_port}" in origins
    assert container_port == _option(command, "--port")
    assert f"mlflow:{container_port}" in hosts
    assert f"127.0.0.1:{container_port}" in hosts


def test_health_probe_reaches_an_allowed_host() -> None:
    service = _mlflow()
    health = service["healthcheck"]
    assert health["test"][:3] == ["CMD", "python", "-c"]
    match = re.search(r"http://([^/']+)(/[^']*)", health["test"][3])
    assert match
    assert match.groups() == ("127.0.0.1:5000", "/version")
    assert match[1] in _option(service["command"], "--allowed-hosts").split(",")
    assert health["interval"] == "15s"
    assert health["timeout"] == "5s"
    assert health["retries"] == 8
    assert health["start_period"] == "30s"


def test_state_is_one_private_bind_mount() -> None:
    service = _mlflow()
    volumes = service["volumes"]
    assert volumes == [
        {"type": "bind", "source": STATE_SOURCE, "target": "/mlflow", "bind": {"create_host_path": False}}
    ]
    assert volumes[0]["source"] != _load("compose.yaml")["services"]["backend"]["volumes"][0]["source"]
    target = volumes[0]["target"]
    command = service["command"]
    assert _option(command, "--backend-store-uri").startswith(f"sqlite:///{target}/")
    assert _option(command, "--artifacts-destination").startswith(f"{target}/")


def test_resources_restart_and_log_rotation() -> None:
    overlay = _load()
    service = overlay["services"]["mlflow"]
    assert service["mem_limit"] == "1g"
    assert service["cpus"] == 1.0
    assert service["pids_limit"] == 256
    assert service["restart"] == "unless-stopped"
    assert service["logging"] == overlay["x-logging"] == _load("compose.yaml")["x-logging"]
    assert service["logging"] == {"driver": "json-file", "options": {"max-size": "10m", "max-file": "3"}}


def test_overlay_carries_no_secrets_or_tracking_activation() -> None:
    text = _read()
    assert re.findall(r"\$\{([^}]*)\}", text) == ["TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR"]
    assert "SETLISTER_" not in text
    assert _mlflow()["environment"] == {
        "MLFLOW_DISABLE_TELEMETRY": "true",
        "MLFLOW_SERVER_ENABLE_JOB_EXECUTION": "false",
    }
