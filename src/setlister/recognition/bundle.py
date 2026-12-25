from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

THRESHOLD = 0.5815728306770325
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
