"""
Tests tests/conftest.py's own collection-time hook in an isolated sandbox
(via pytest's `pytester` fixture) -- proves the enforcement mechanism
actually blocks what it claims to, not just that it exists.
"""

from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

CONFTEST_SOURCE = (Path(__file__).parent / "conftest.py").read_text()


def test_testclient_test_marked_unit_fails_collection(pytester: pytest.Pytester) -> None:
    pytester.makeconftest(CONFTEST_SOURCE)
    pytester.makepyfile(
        test_bad="""
        import pytest
        from fastapi.testclient import TestClient

        pytestmark = pytest.mark.unit

        def test_something():
            assert True
        """
    )

    result = pytester.runpytest()

    assert result.ret != 0
    result.stderr.fnmatch_lines(["*uses TestClient*marked*unit*"])


def test_testclient_test_marked_integration_passes_collection(pytester: pytest.Pytester) -> None:
    pytester.makeconftest(CONFTEST_SOURCE)
    pytester.makepyfile(
        test_ok="""
        import pytest
        from fastapi.testclient import TestClient

        pytestmark = pytest.mark.integration

        def test_something():
            assert True
        """
    )

    result = pytester.runpytest()

    result.assert_outcomes(passed=1)


def test_file_without_any_tier_marker_fails_collection(pytester: pytest.Pytester) -> None:
    pytester.makeconftest(CONFTEST_SOURCE)
    pytester.makepyfile(
        test_unmarked="""
        def test_something():
            assert True
        """
    )

    result = pytester.runpytest()

    assert result.ret != 0
    result.stderr.fnmatch_lines(["*no unit/integration/e2e marker*"])
