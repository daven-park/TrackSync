from pathlib import Path

import pytest

from setlister.pipeline.experiment_tracking import snapshot_input

pytestmark = pytest.mark.unit


def test_snapshot_input_preserves_bytes_and_versions(tmp_path: Path) -> None:
    import hashlib

    root = tmp_path / "inputs"
    root.mkdir()
    source = root / "catalog.csv"
    source.write_bytes(b"song_id,title\r\ns001,First\r\n")
    destination = tmp_path / "snapshots"

    snapshot = snapshot_input(root, Path("catalog.csv"), destination, role="catalog")
    original_bytes = source.read_bytes()

    assert snapshot.role == "catalog"
    assert snapshot.source == "catalog.csv"
    assert snapshot.sha256 == hashlib.sha256(original_bytes).hexdigest()
    assert snapshot.size == len(original_bytes)
    assert snapshot.path == f"{snapshot.sha256}/catalog.csv"
    assert (destination / snapshot.path).read_bytes() == original_bytes
    assert snapshot_input(root, source, destination, role="catalog") == snapshot

    source.write_bytes(b"song_id,title\ns001,Changed\n")
    changed = snapshot_input(root, source, destination, role="catalog")

    assert changed.sha256 != snapshot.sha256
    assert (destination / snapshot.path).read_bytes() == original_bytes
    assert (destination / changed.path).read_bytes() == source.read_bytes()


@pytest.mark.parametrize("case", ["audio", "env", "env_json", "outside", "corrupt", "empty_role"])
def test_snapshot_input_rejects_forbidden_or_corrupt_inputs(tmp_path: Path, case: str) -> None:
    root = tmp_path / "inputs"
    root.mkdir()
    destination = tmp_path / "snapshots"
    source = root / "input.json"
    source.write_text('{"public": true}', encoding="utf-8")
    role = "metadata"
    if case == "audio":
        source = root / "source.wav"
    elif case == "env":
        source = root / ".env"
    elif case == "env_json":
        source = root / ".env.production.json"
    elif case == "outside":
        source = tmp_path / "outside.json"
    elif case == "empty_role":
        role = ""
    else:
        snapshot = snapshot_input(root, source, destination, role=role)
        (destination / snapshot.path).write_bytes(b"tampered")

    with pytest.raises(ValueError):
        snapshot_input(root, source, destination, role=role)

    if case == "corrupt":
        assert (destination / snapshot.path).read_bytes() == b"tampered"
