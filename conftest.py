"""
Root-level conftest -- `pytest_plugins` can only be declared here (not in a
non-root conftest, e.g. tests/conftest.py). Enables the `pytester` fixture,
used by tests/test_test_tier_enforcement.py to test tests/conftest.py's own
collection-time hook in an isolated sandbox.
"""

from __future__ import annotations

pytest_plugins = ["pytester"]
