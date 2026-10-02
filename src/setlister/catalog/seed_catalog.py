from __future__ import annotations

import csv
from pathlib import Path

from .models import Song


def load_seed_catalog(path: str | Path) -> list[Song]:
    """
    Load song metadata (song_id, title, artist) from a CSV catalog file.

    Each row is validated by `Song` -- a missing/extra column raises a
    pydantic `ValidationError` naming the offending row and field, instead
    of a bare KeyError.
    """
    path = Path(path)
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return [Song(**row) for row in reader]
