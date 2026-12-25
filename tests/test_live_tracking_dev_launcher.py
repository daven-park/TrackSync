import json
from pathlib import Path
from unittest.mock import Mock

import live_tracking_fixtures as f
import pytest
import uvicorn

from setlister.api import main
from setlister.ingest import pipeline

pytestmark = pytest.mark.integration

IMAGE_CMD = [
    "uvicorn",
    "setlister.api.main:app",
    "--host",
    "0.0.0.0",
    "--port",
    "8000",
    "--workers",
    "1",
    "--root-path",
    "/api",
    "--proxy-headers",
    "--forwarded-allow-ips=*",
    "--no-access-log",
]
DEV_SERVE = {
    "host": "0.0.0.0",
    "port": 8000,
    "workers": 1,
    "root_path": "/api",
    "proxy_headers": True,
    "forwarded_allow_ips": "*",
    "access_log": False,
}
ENV = {"SETLISTER_TRACKING_URI": f.CONFIG.uri, "SETLISTER_TRACKING_SALT": "s" * 32}
SHA = "abc1234"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    with f.isolated_pipeline(monkeypatch, tmp_path):
        yield


@pytest.fixture
def launcher(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import live_tracking

    for key, value in ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("SETLISTER_GIT_SHA", raising=False)
    return live_tracking


@pytest.fixture
def run(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(uvicorn, "run", mock)
    return mock


def test_dev_mode_serves_with_the_image_cmd_options(launcher, monkeypatch, run):
    dockerfile = Path(__file__).resolve().parents[1] / "deploy/backend.Dockerfile"
    lines = dockerfile.read_text(encoding="utf-8").splitlines()
    (cmd,) = [line.removeprefix("CMD ") for line in lines if line.startswith("CMD ")]
    assert json.loads(cmd) == IMAGE_CMD
    monkeypatch.setenv("SETLISTER_GIT_SHA", SHA)

    def serve(app, **kwargs):
        assert isinstance(pipeline.ANALYSIS_HOOKS, pipeline.AnalysisHooks)

    run.side_effect = serve
    launcher.main(["--dev"])
    run.assert_called_once_with(main.app, **DEV_SERVE)


def assert_refused(launcher, run, capsys, extra, message):
    with pytest.raises(SystemExit) as exc:
        launcher.main(["--dev", *extra])
    assert exc.value.code == 2
    assert message in capsys.readouterr().err
    run.assert_not_called()
    assert pipeline.ANALYSIS_HOOKS is None


def test_dev_mode_needs_the_release_sha(launcher, run, capsys):
    assert_refused(
        launcher, run, capsys, [], "Dev live tracking needs SETLISTER_GIT_SHA (the release commit)"
    )


@pytest.mark.parametrize("extra", [["--host", "127.0.0.1"], ["--port", "9000"]])
def test_dev_mode_refuses_a_local_host_or_port(launcher, monkeypatch, run, capsys, extra):
    monkeypatch.setenv("SETLISTER_GIT_SHA", SHA)
    assert_refused(
        launcher, run, capsys, extra, "--dev serves with the Dev image options; drop --host and --port"
    )


def test_dev_mode_keeps_the_configuration_check(launcher, monkeypatch, run, capsys):
    monkeypatch.setenv("SETLISTER_GIT_SHA", "NOT-HEX")
    assert_refused(
        launcher, run, capsys, [], "live tracking needs a valid SETLISTER_TRACKING_URI configuration"
    )


def test_local_mode_accepts_an_explicit_host_and_port(launcher, run):
    launcher.main(["--host", "0.0.0.0", "--port", "9000"])
    run.assert_called_once_with(main.app, host="0.0.0.0", port=9000, workers=1)
