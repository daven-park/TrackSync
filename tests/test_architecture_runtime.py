"""The server and ingest must start without the ML stack loaded (specs/018 R5, CONTRIBUTING.md 3.1)."""

import json
import subprocess
import sys

import pytest

pytestmark = pytest.mark.integration

ML_MODULES = ("numpy", "librosa", "torch", "panns_inference")
MODULES = ("setlister.api.main", "setlister.ingest.pipeline", "setlister.ingest.resume")


def test_api_and_ingest_import_without_ml_libraries() -> None:
    """A fresh interpreter, so what other tests already imported cannot hide a top-level ML import."""
    program = (
        "import json, sys\n"
        f"for name in {MODULES!r}:\n"
        "    __import__(name)\n"
        f"print(json.dumps([name for name in {ML_MODULES!r} if name in sys.modules]))\n"
    )

    result = subprocess.run([sys.executable, "-c", program], capture_output=True, text=True, check=True)

    assert json.loads(result.stdout) == []
