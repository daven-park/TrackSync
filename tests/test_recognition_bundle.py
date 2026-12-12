import hashlib
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit


def test_bundle_publish_reuse_and_tamper(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import recognition_bundle as bundle

    source = tmp_path / "source"
    source.mkdir()
    (source / "ref.npz").write_bytes(b"refs")
    monkeypatch.setattr(bundle, "FILE_HASHES", {"ref.npz": hashlib.sha256(b"refs").hexdigest()})
    output = tmp_path / "nested" / "bundle"
    inputs = {"ref.npz": source / "ref.npz"}

    bundle.publish_bundle(output, inputs)
    bundle.verify_bundle(output)
    (source / "ref.npz").unlink()
    bundle.publish_bundle(output, inputs)
    assert (output / "ref.npz").read_bytes() == b"refs"

    (output / "ref.npz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="ref.npz"):
        bundle.publish_bundle(output, inputs)
    assert (output / "ref.npz").read_bytes() == b"changed"


def test_bundle_rejects_invalid_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import recognition_bundle as bundle

    source = tmp_path / "ref.npz"
    source.write_bytes(b"unexpected")
    output = tmp_path / "bundle"
    monkeypatch.setattr(bundle, "FILE_HASHES", {"ref.npz": hashlib.sha256(b"refs").hexdigest()})

    with pytest.raises(ValueError, match="ref.npz"):
        bundle.publish_bundle(output, {"ref.npz": source})
    assert not output.exists()
    assert list(tmp_path.iterdir()) == [source]
