from __future__ import annotations

import csv
from pathlib import Path

from .models import Song


def load_seed_catalog(path: str | Path) -> list[Song]:
    """Load song metadata (song_id, title, artist) from a CSV catalog file."""
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [Song(song_id=row["song_id"], title=row["title"], artist=row["artist"]) for row in reader]
