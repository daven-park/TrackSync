"""Refresh album thumbnail URLs for public catalog IDs only. No previews are downloaded."""

import csv
import json
import re
import time
from pathlib import Path

import httpx
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/src/lib/album-art.json"


class Artwork(BaseModel):
    track_id: int = Field(alias="trackId")
    url: str = Field(alias="artworkUrl100")


class Lookup(BaseModel):
    results: list[Artwork]


def main() -> None:
    with (ROOT / "data/catalog.csv").open(encoding="utf-8", newline="") as catalog:
        songs = {
            int(row["itunes_track_id"]): (row["artist"], row["title"]) for row in csv.DictReader(catalog)
        }
    covers: dict[int, str] = {}
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        for country in ("US", "KR"):
            missing = sorted(songs.keys() - covers.keys())
            for start in range(0, len(missing), 50):
                batch = missing[start : start + 50]
                ids = ",".join(map(str, batch))
                result = client.get(f"https://itunes.apple.com/lookup?id={ids}&country={country}")
                result.raise_for_status()
                for item in Lookup.model_validate_json(result.content).results:
                    if item.track_id in batch and re.fullmatch(
                        r"https://is[0-9]+-ssl\.mzstatic\.com/image/[^?#]+", item.url
                    ):
                        covers[item.track_id] = item.url
                time.sleep(3.1)
    if not covers:
        raise RuntimeError("No album covers returned")
    rows = [[*songs[key], covers[key]] for key in sorted(covers)]
    OUTPUT.write_text(
        "[\n" + ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows) + "\n]\n",
        encoding="utf-8",
    )
    print(f"{len(rows)}/{len(songs)} catalog entries with artwork")


if __name__ == "__main__":
    main()
