"""
Guards for the layering and typing rules in CONTRIBUTING.md 3.1. They read the
source with `ast`, so a violation fails here even when no other test would.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SRC_ROOT = Path(__file__).resolve().parent.parent / "src"


def _module_files(*packages: str) -> list[Path]:
    return sorted(path for package in packages for path in (SRC_ROOT / "setlister" / package).rglob("*.py"))


def _imported_modules(path: Path) -> set[str]:
    """Absolute dotted names a module imports; relative imports are resolved against its package."""
    package = path.relative_to(SRC_ROOT).with_suffix("").parts[:-1]
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else ()
            module = ".".join((*base, *([node.module] if node.module else [])))
            names.add(module)
            names.update(f"{module}.{alias.name}" for alias in node.names)
    return names


def _importers_of(prefix: str, *packages: str) -> list[str]:
    return [
        f"{path.relative_to(SRC_ROOT)} imports {name}"
        for path in _module_files(*packages)
        for name in sorted(_imported_modules(path))
        if name == prefix or name.startswith(f"{prefix}.")
    ]


def test_domain_packages_do_not_import_the_api_layer() -> None:
    violations = _importers_of("setlister.api", "ingest", "features", "index", "pipeline", "catalog", "db")

    assert violations == []
