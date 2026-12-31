from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

THRESHOLD = 0.5815728306770325
SUGGESTION_CONFIDENCE = 0.75
MODEL_COMMIT = "517de18676e08799b51c6597a0f2af61f7a70799"
MODEL_ID = "clews_raw@045"
FILE_HASHES: Mapping[str, str] = MappingProxyType(
    {
        "references.npz": "aad2786a430bad211f26ff9be0f72b5f1d4795f081c81a689c23507668521c67",
        "catalog.json": "6d0174a11e89b4f24172f78caefda60e08884618653816404c695d55d8f8fbfc",
        "catalog-search-aliases.json": "2a70b0ff9ebca8a9847f790eb17233f7e91563430d9f0838f9cd790f66b0955a",
        "model/checkpoint_best.ckpt": "227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea",
        "model/configuration.yaml": "f47dfefdb9542ecbdb992d555d531bc1d923d4d7b1a634ee7111e87c058cb13c",
        "code/models/clews.py": "5dd60f3be51963550d4f4fe9cd0de39b471fcb790642948df8df648f467a2349",
        "code/lib/tensor_ops.py": "5972e46ccf2177ac39be169c207a07db62dabc731a4949e2ee56d362d308bcb5",
        "code/lib/layers.py": "b4d1e82481a4c803f0134be97e0752078a4de3ed45a774508bd32db6b7096434",
    }
)
CATALOG_SHA256 = FILE_HASHES["catalog.json"]
CLEWS_127_HASHES: Mapping[str, str] = MappingProxyType(
    {
        **FILE_HASHES,
        "references.npz": "ce5221e1aed8001321ef8465fc4788a2c7fd3c074afc52b5fe50decb1207ffe1",
        "catalog.json": "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2",
    }
)
CLEWS_129_HASHES: Mapping[str, str] = MappingProxyType(
    {
        **FILE_HASHES,
        "references.npz": "f4ef9d80bc9a130302cf19812bc7b39056f97fca92b218d48de60aa12abf6372",
        "catalog.json": "29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d",
    }
)
CLEWS_140_HASHES: Mapping[str, str] = MappingProxyType(
    {
        **FILE_HASHES,
        "references.npz": "e31752c781ecee04ebd11d306d3d2db6af1a29e8bdcbb7dfe69ab16f4c370bfa",
        "catalog.json": "5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095",
    }
)
BUNDLE_HASHES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {
        "clews-069": FILE_HASHES,
        "clews-127": CLEWS_127_HASHES,
        "clews-129": CLEWS_129_HASHES,
        "clews-140": CLEWS_140_HASHES,
    }
)


def verify_bundle(root: Path, hashes: Mapping[str, str] | None = None) -> None:
    if hashes is None:
        hashes = FILE_HASHES
    for relative, expected in hashes.items():
        path = root / relative
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {relative}")
    extras = {
        path.relative_to(root).as_posix() for path in (root / "code").rglob("*") if path.is_file()
    } - hashes.keys()
    if extras:
        raise ValueError(f"Unexpected files in the model code: {sorted(extras)}")


def bundle_hashes(root: Path) -> Mapping[str, str]:
    try:
        return BUNDLE_HASHES[root.name]
    except KeyError as exc:
        raise ValueError(f"Unknown recognition bundle: {root.name}") from exc


def verify_named_bundle(root: Path) -> None:
    verify_bundle(root, bundle_hashes(root))


def bundle_catalog_sha256(bundle: str | None) -> str | None:
    if not bundle:
        return None
    hashes = BUNDLE_HASHES.get(Path(bundle).name)
    return hashes["catalog.json"] if hashes is not None else None
