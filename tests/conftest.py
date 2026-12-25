"""
Enforces CONTRIBUTING.md 5.2's test tier rules at collection time, so a
misclassified test fails immediately instead of relying on someone
remembering the rule. (This closes the gap that let specs/001 ING-6 get
written assuming an in-memory-SQLite test needed 'integration', when
Task 1's own precedent already said 'unit' -- the rule just wasn't
written down anywhere a static check could enforce it.)
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

TIER_MARKERS = {"unit", "integration", "e2e"}
TEST_JWT_SECRET = "pytest-only-jwt-secret-not-for-production"


@pytest.fixture(autouse=True)
def test_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    """The app has no default JWT secret (specs/023); every test runs with this one unless it deletes it."""
    monkeypatch.setenv("SETLISTER_JWT_SECRET", TEST_JWT_SECRET)


@pytest.fixture(autouse=True)
def tracking_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tracking is off unless a test turns it on (specs/101); a developer's shell must not enable it."""
    monkeypatch.delenv("SETLISTER_TRACKING_URI", raising=False)
    monkeypatch.delenv("SETLISTER_TRACKING_OUTBOX_PATH", raising=False)


def _imports_testclient(source: str) -> bool:
    """
    AST-based, not a substring search -- a naive `"TestClient" in source`
    check false-positives on files that merely contain the text (e.g. this
    hook's own meta-tests, which write "TestClient" into string literals
    for a sandboxed sub-pytest run, without importing it themselves).
    """
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and "testclient" in node.module.lower():
            return True
        if isinstance(node, ast.Import) and any("testclient" in alias.name.lower() for alias in node.names):
            return True
    return False


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    violations: list[str] = []
    checked_files: set[Path] = set()

    for item in items:
        tiers = {marker.name for marker in item.iter_markers() if marker.name in TIER_MARKERS}
        if not tiers:
            violations.append(f"{item.nodeid}: no unit/integration/e2e marker")
            continue

        path = Path(item.path)
        if path in checked_files:
            continue
        checked_files.add(path)

        if _imports_testclient(path.read_text()) and tiers == {"unit"}:
            violations.append(
                f"{path}: uses TestClient but marked 'unit' "
                "(CONTRIBUTING.md 5.2 -- TestClient implies integration/e2e)"
            )

    if violations:
        raise pytest.UsageError("Test tier violations:\n" + "\n".join(f"  - {v}" for v in violations))


@pytest.fixture(autouse=True)
def auth_limits_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    """Isolate rate limits between tests."""
    from setlister.api import auth_limits

    monkeypatch.setattr(auth_limits, "_counts", {})
    monkeypatch.setattr(auth_limits, "_window", -1)


@pytest.fixture(autouse=True)
def youtube_api_key_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent a developer's API key from enabling title requests in tests."""
    monkeypatch.delenv("SETLISTER_YOUTUBE_API_KEY", raising=False)
