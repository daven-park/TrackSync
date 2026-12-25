import runpy
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


def test_evaluation_clients_use_dev_tunnel() -> None:
    scripts = Path(__file__).resolve().parents[1] / "scripts"
    uri = runpy.run_path(str(scripts / "mlflow_endpoint.py"))["DEV_MLFLOW_URI"]
    assert uri == "http://localhost:15000"
    assert f"{uri}/" in (scripts / "assist_037.html").read_text(encoding="utf-8")
    # track_034 is a historical, offline SQLite archive with local artifact snapshots.
    clients = [
        *scripts.glob("log_*.py"),
        scripts / "observe_035.py",
        scripts / "review_036.py",
        scripts / "assist_037.py",
        scripts / "assist_037_server.py",
    ]
    for client in clients:
        source = client.read_text(encoding="utf-8")
        assert "127.0.0.1:5050" not in source
        assert "from mlflow_endpoint import DEV_MLFLOW_URI" in source
        if client.name == "assist_037_server.py":
            assert "{DEV_MLFLOW_URI}/api/" in source
        else:
            assert "mlflow.set_tracking_uri(DEV_MLFLOW_URI)" in source
