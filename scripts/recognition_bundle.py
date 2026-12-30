"""Publish the audited 069 inputs for the separate local recognition server."""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

from setlister.recognition.bundle import FILE_HASHES
from setlister.recognition.bundle import MODEL_COMMIT as MODEL_COMMIT
from setlister.recognition.bundle import THRESHOLD as THRESHOLD
from setlister.recognition.bundle import verify_bundle as package_verify_bundle


def verify_bundle(root: Path) -> None:
    package_verify_bundle(root, FILE_HASHES)


def publish_bundle(output: Path, inputs: dict[str, Path]) -> None:
    if output.exists():
        verify_bundle(output)
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".recognition-", dir=output.parent) as scratch:
        staged = Path(scratch) / "bundle"
        for relative in FILE_HASHES:
            path = staged / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(inputs[relative], path)
        verify_bundle(staged)
        try:
            staged.rename(output)
        except OSError:
            if not output.is_dir():
                raise
            verify_bundle(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--code-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    snapshot = args.evaluation / "inputs/source068"
    inputs = {
        "references.npz": args.evaluation / "references.npz",
        "catalog.json": snapshot / "catalog.json",
        "catalog-search-aliases.json": snapshot / "catalog-search-aliases.json",
        **{
            name: args.model_dir / name.removeprefix("model/")
            for name in FILE_HASHES
            if name.startswith("model/")
        },
        **{
            name: args.code_dir / name.removeprefix("code/")
            for name in FILE_HASHES
            if name.startswith("code/")
        },
    }
    publish_bundle(args.output, inputs)
    print(f"Verified 069 runtime bundle: {args.output.resolve()}")


if __name__ == "__main__":
    main()
