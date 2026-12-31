from __future__ import annotations

import hashlib
from pathlib import Path
from types import MappingProxyType

import pytest

from setlister.recognition import bundle

pytestmark = pytest.mark.unit

EXPECTED_HASHES = {
    "references.npz": "aad2786a430bad211f26ff9be0f72b5f1d4795f081c81a689c23507668521c67",
    "catalog.json": "6d0174a11e89b4f24172f78caefda60e08884618653816404c695d55d8f8fbfc",
    "catalog-search-aliases.json": "2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a",
    "model/checkpoint_best.ckpt": "227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea",
    "model/configuration.yaml": "f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c",
    "code/models/clews.py": "5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349",
    "code/lib/tensor_ops.py": "5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5",
    "code/lib/layers.py": "b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434",
}


@pytest.fixture
def matching_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    hashes: dict[str, str] = {}
    for relative in EXPECTED_HASHES:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        content = relative.encode()
        path.write_bytes(content)
        hashes[relative] = hashlib.sha256(content).hexdigest()
    monkeypatch.setattr(bundle, "FILE_HASHES", MappingProxyType(hashes))
    return tmp_path


def test_constants_match_research_values() -> None:
    assert bundle.THRESHOLD == 0.5815728306770325
    assert bundle.MODEL_COMMIT == "517de18676e08799b51c6597a0f2af61f7a70799"
    assert bundle.MODEL_ID == "clews_raw@045"
    assert list(bundle.FILE_HASHES.items()) == list(EXPECTED_HASHES.items())
    assert isinstance(bundle.FILE_HASHES, MappingProxyType)
    assert bundle.CATALOG_SHA256 == EXPECTED_HASHES["catalog.json"] == bundle.FILE_HASHES["catalog.json"]


def test_suggestion_confidence_is_075() -> None:
    assert bundle.SUGGESTION_CONFIDENCE == 0.75
    assert bundle.THRESHOLD == 0.5815728306770325


def test_bundle_tables_pin_069_127_129_and_140() -> None:
    expected_127 = {
        **EXPECTED_HASHES,
        "references.npz": "ce5221e1aed8001321ef8465fc4788a2c7fd3c074afc52b5fe50decb1207ffe1",
        "catalog.json": "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2",
    }
    assert isinstance(bundle.BUNDLE_HASHES, MappingProxyType)
    assert list(bundle.BUNDLE_HASHES) == ["clews-069", "clews-127", "clews-129", "clews-140"]
    assert bundle.BUNDLE_HASHES["clews-069"] is bundle.FILE_HASHES
    assert bundle.BUNDLE_HASHES["clews-127"] is bundle.CLEWS_127_HASHES
    assert isinstance(bundle.CLEWS_127_HASHES, MappingProxyType)
    assert list(bundle.CLEWS_127_HASHES.items()) == list(expected_127.items())
    assert list(bundle.CLEWS_127_HASHES) == list(bundle.FILE_HASHES)
    assert {key for key in bundle.FILE_HASHES if bundle.FILE_HASHES[key] != bundle.CLEWS_127_HASHES[key]} == {
        "references.npz",
        "catalog.json",
    }
    expected_129 = {
        **EXPECTED_HASHES,
        "references.npz": "f4ef9d80bc9a130302cf19812bc7b39056f97fca92b218d48de60aa12abf6372",
        "catalog.json": "29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d",
    }
    assert bundle.BUNDLE_HASHES["clews-129"] is bundle.CLEWS_129_HASHES
    assert isinstance(bundle.CLEWS_129_HASHES, MappingProxyType)
    assert list(bundle.CLEWS_129_HASHES.items()) == list(expected_129.items())
    assert list(bundle.CLEWS_129_HASHES) == list(bundle.FILE_HASHES)
    assert {key for key in bundle.FILE_HASHES if bundle.FILE_HASHES[key] != bundle.CLEWS_129_HASHES[key]} == {
        "references.npz",
        "catalog.json",
    }
    expected_140 = {
        **EXPECTED_HASHES,
        "references.npz": "e31752c781ecee04ebd11d306d3d2db6af1a29e8bdcbb7dfe69ab16f4c370bfa",
        "catalog.json": "5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095",
    }
    assert bundle.BUNDLE_HASHES["clews-140"] is bundle.CLEWS_140_HASHES
    assert isinstance(bundle.CLEWS_140_HASHES, MappingProxyType)
    assert list(bundle.CLEWS_140_HASHES.items()) == list(expected_140.items())
    assert list(bundle.CLEWS_140_HASHES) == list(bundle.FILE_HASHES)
    assert {key for key in bundle.FILE_HASHES if bundle.FILE_HASHES[key] != bundle.CLEWS_140_HASHES[key]} == {
        "references.npz",
        "catalog.json",
    }


@pytest.mark.parametrize("name", ["clews-069", "clews-127", "clews-129", "clews-140"])
def test_verify_named_bundle_picks_the_table_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    root = tmp_path / name
    root.mkdir()
    reference = root / "references.npz"
    reference.write_bytes(name.encode())
    hashes = MappingProxyType({"references.npz": hashlib.sha256(name.encode()).hexdigest()})
    other_name = "clews-127" if name == "clews-069" else "clews-069"
    monkeypatch.setattr(
        bundle,
        "BUNDLE_HASHES",
        MappingProxyType({name: hashes, other_name: MappingProxyType({"references.npz": "wrong"})}),
    )
    assert bundle.bundle_hashes(root) is hashes
    bundle.verify_named_bundle(root)
    reference.write_bytes(b"changed")
    with pytest.raises(ValueError, match=r"^SHA-256 mismatch for references\.npz$"):
        bundle.verify_named_bundle(root)


def test_unknown_bundle_name_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "clews-unknown"
    for verify in (bundle.bundle_hashes, bundle.verify_named_bundle):
        with pytest.raises(ValueError) as error:
            verify(root)
        assert str(error.value) == "Unknown recognition bundle: clews-unknown"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (None, None),
        ("", None),
        ("/opt/tracksync/recognition/unknown", None),
        (
            "/opt/tracksync/recognition/clews-127",
            "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2",
        ),
        ("/opt/tracksync/recognition/clews-069", EXPECTED_HASHES["catalog.json"]),
        (
            "/opt/tracksync/recognition/clews-129",
            "29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d",
        ),
        (
            "/opt/tracksync/recognition/clews-140",
            "5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095",
        ),
    ],
)
def test_bundle_catalog_sha256(path: str | None, expected: str | None) -> None:
    assert bundle.bundle_catalog_sha256(path) == expected


def test_verify_accepts_matching_bundle(matching_bundle: Path) -> None:
    bundle.verify_bundle(matching_bundle)


def test_verify_rejects_mismatch_missing_and_extra_code(matching_bundle: Path) -> None:
    reference = matching_bundle / "references.npz"
    original = reference.read_bytes()
    reference.write_bytes(b"changed")
    with pytest.raises(ValueError, match=r"^SHA-256 mismatch for references\.npz$"):
        bundle.verify_bundle(matching_bundle)
    reference.unlink()
    with pytest.raises(FileNotFoundError) as missing:
        bundle.verify_bundle(matching_bundle)
    assert missing.value.filename == str(reference)
    reference.write_bytes(original)
    extra = matching_bundle / "code/lib/__pycache__/x.pyc"
    extra.parent.mkdir()
    extra.write_bytes(b"extra")
    with pytest.raises(ValueError) as unexpected:
        bundle.verify_bundle(matching_bundle)
    assert str(unexpected.value) == "Unexpected files in the model code: ['code/lib/__pycache__/x.pyc']"


def test_verify_uses_given_hashes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "a.bin").write_bytes(b"a")
    hashes = {"a.bin": hashlib.sha256(b"a").hexdigest()}
    bundle.verify_bundle(tmp_path, hashes)
    monkeypatch.setattr(bundle, "FILE_HASHES", MappingProxyType(hashes))
    bundle.verify_bundle(tmp_path, hashes=None)
    bundle.verify_bundle(tmp_path, {})


def test_research_script_reexports_package_objects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import recognition_bundle as research

    assert research.FILE_HASHES is bundle.FILE_HASHES
    assert research.THRESHOLD == bundle.THRESHOLD
    assert research.MODEL_COMMIT == bundle.MODEL_COMMIT
    (tmp_path / "ref.npz").write_bytes(b"refs")
    monkeypatch.setattr(research, "FILE_HASHES", {"ref.npz": hashlib.sha256(b"refs").hexdigest()})
    research.verify_bundle(tmp_path)
