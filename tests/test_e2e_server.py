"""
e2e: drives a REALLY running server (its own OS process, a real socket, a
real HTTP round trip) rather than the in-process ASGI transport the
integration tests use. Excluded from the default `pytest` run and from the
100% coverage gate (see pyproject.toml `addopts`) -- run explicitly with
`uv run pytest -m e2e`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Generator

import httpx
import pytest

pytestmark = pytest.mark.e2e

PORT = 8099
BASE_URL = f"http://127.0.0.1:{PORT}"


@pytest.fixture
def running_server() -> Generator[str]:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "setlister.api.main:app", "--port", str(PORT)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        for _ in range(50):
            try:
                httpx.get(f"{BASE_URL}/health", timeout=0.5)
                break
            except (httpx.ConnectError, httpx.TimeoutException):
                time.sleep(0.2)
        else:
            proc.kill()
            raise RuntimeError("server did not become healthy in time")

        yield BASE_URL
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_health_endpoint_responds_over_real_http(running_server: str) -> None:
    response = httpx.get(f"{running_server}/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_server_refuses_to_start_without_a_jwt_secret() -> None:
    env = {name: value for name, value in os.environ.items() if name != "SETLISTER_JWT_SECRET"}

    result = subprocess.run(
        [sys.executable, "-m", "uvicorn", "setlister.api.main:app", "--port", str(PORT)],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert "SETLISTER_JWT_SECRET" in result.stdout + result.stderr
