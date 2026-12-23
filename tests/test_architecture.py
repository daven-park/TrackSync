"""
Guards for the layering and typing rules in CONTRIBUTING.md 3.1. They read the
source with `ast`, so a violation fails here even when no other test would.
"""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


# Every package under src/setlister except `api`: none may import the API layer or the e2e-session CLI.
DOMAIN_PACKAGES = (
    "catalog",
    "db",
    "features",
    "index",
    "ingest",
    "pipeline",
    "recognition",
    "segmentation",
    "tracking",
    "tracklist",
)
ALL_PACKAGES = ("api", *DOMAIN_PACKAGES)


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
    violations = _importers_of("setlister.api", *DOMAIN_PACKAGES)

    assert violations == []


def test_every_domain_package_is_covered_by_the_layering_guards() -> None:
    """A new package must be added to DOMAIN_PACKAGES, or the guards in this file would skip it silently."""
    on_disk = {path.parent.name for path in (SRC_ROOT / "setlister").glob("*/__init__.py")}

    assert on_disk == set(ALL_PACKAGES)


ML_LIBRARIES = ("librosa", "numpy", "torch", "panns_inference")


def _distribution_name(import_name: str) -> str:
    """`panns_inference` is installed as `panns-inference`; the others are named like their import."""
    return import_name.replace("_", "-")


def _dependency_names(requirements: list[str]) -> set[str]:
    return {re.split(r"[\s<>=!~\[;]", requirement, maxsplit=1)[0].lower() for requirement in requirements}


def test_api_ingest_and_db_do_not_import_ml_libraries() -> None:
    violations = [v for library in ML_LIBRARIES for v in _importers_of(library, "api", "ingest", "db")]

    assert violations == []


def test_ml_libraries_live_in_the_ml_dependency_group() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())

    distributions = {_distribution_name(library) for library in ML_LIBRARIES}

    assert _dependency_names(pyproject["project"]["dependencies"]).isdisjoint(distributions)
    assert distributions <= _dependency_names(pyproject["dependency-groups"]["ml"])
    assert pyproject["tool"]["uv"]["default-groups"] == ["dev", "ml"]


def test_torch_comes_from_the_cpu_index_on_linux() -> None:
    """CI runs on Linux, where the default torch wheel is the multi-GB CUDA build (specs/018 R7)."""
    tool = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["tool"]
    (source,) = tool["uv"]["sources"]["torch"]
    (index,) = tool["uv"]["index"]

    assert source == {"index": "pytorch-cpu", "marker": "sys_platform == 'linux'"}
    assert index == {"name": "pytorch-cpu", "url": "https://download.pytorch.org/whl/cpu", "explicit": True}


def test_pyproject_enforces_strict_typing_and_bans_any() -> None:
    tool = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["tool"]
    lint = tool["ruff"]["lint"]

    assert tool["mypy"]["strict"] is True
    assert {"ANN401", "TID251"} <= set(lint["select"])
    assert "typing.Any" in lint["flake8-tidy-imports"]["banned-api"]


def _annotations(tree: ast.AST) -> list[ast.expr]:
    found: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg | ast.AnnAssign) and node.annotation:
            found.append(node.annotation)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.returns:
            found.append(node.returns)
    return found


def _bare_ndarrays(annotation: ast.expr) -> list[ast.expr]:
    """`np.ndarray` used without a subscript -- i.e. with no dtype."""
    subscripted = {id(node.value) for node in ast.walk(annotation) if isinstance(node, ast.Subscript)}
    return [
        node
        for node in ast.walk(annotation)
        if isinstance(node, ast.Attribute | ast.Name)
        and ast.unparse(node) in ("np.ndarray", "numpy.ndarray", "ndarray")
        and id(node) not in subscripted
    ]


def test_no_bare_ndarray_annotations() -> None:
    violations = [
        f"{path.relative_to(SRC_ROOT)}:{node.lineno}"
        for path in _module_files(*ALL_PACKAGES)
        for annotation in _annotations(ast.parse(path.read_text()))
        for node in _bare_ndarrays(annotation)
    ]

    assert violations == []


def test_api_does_not_import_the_e2e_session_cli_or_embed_the_test_secret() -> None:
    """specs/007 R5: the token-minting CLI is unreachable from the app; the e2e secret lives elsewhere."""
    importers = _importers_of("setlister.api.e2e_session", *ALL_PACKAGES)
    embedded = [
        str(path.relative_to(SRC_ROOT))
        for path in (SRC_ROOT / "setlister").rglob("*.py")
        if "e2e-only-secret" in path.read_text()
    ]

    assert importers == []
    assert embedded == []


def test_job_ownership_is_checked_in_one_dependency() -> None:
    """A route that compares `.user_id != user.id` itself would copy the 404 rule again (specs/025)."""
    comparing = sorted(
        path.relative_to(SRC_ROOT).as_posix()
        for path in (SRC_ROOT / "setlister").rglob("*.py")
        if re.search(r"\.user_id\s*!=", path.read_text())
    )

    assert comparing == ["setlister/api/ownership.py"]


def test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules() -> None:
    """The server and ingest start without numpy or librosa, so modules needing them stay out (017)."""
    heavy = ("setlister.segmentation.audioset", "setlister.segmentation.heuristic", "setlister.pipeline")
    violations = [v for prefix in heavy for v in _importers_of(prefix, "api", "ingest", "db")]

    assert violations == []


def test_catalog_stays_free_of_ml_libraries_and_the_api() -> None:
    """The catalog build runs without the ML stack and below the API layer (specs/019 R9)."""
    violations = [
        v for library in (*ML_LIBRARIES, "setlister.api") for v in _importers_of(library, "catalog")
    ]

    assert violations == []


def test_recognition_eval_imports_no_api_ingest_db_or_torch() -> None:
    imports = _imported_modules(SRC_ROOT / "setlister" / "pipeline" / "recognition_eval.py")
    forbidden = ("setlister.api", "setlister.ingest", "setlister.db", "torch")

    assert not {
        name
        for name in imports
        if any(name == prefix or name.startswith(f"{prefix}.") for prefix in forbidden)
    }
