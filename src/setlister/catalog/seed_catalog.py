from __future__ import annotations

import csv
from collections.abc import Sequence
from pathlib import Path

from .models import CatalogEntry, Song

CATALOG_COLUMNS = ("song_id", "title", "artist", "itunes_track_id", "duration_seconds", "origin")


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


def load_catalog(path: str | Path) -> list[CatalogEntry]:
    """
    Read `data/catalog.csv` (specs/019 R5). A header or row that does not have exactly the `CATALOG_COLUMNS`
    raises a `ValueError` naming the row (1 is the header); a bad value raises pydantic's `ValidationError`.
    """
    with Path(path).open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    if tuple(rows[0] if rows else ()) != CATALOG_COLUMNS:
        raise ValueError(f"row 1: expected the columns {','.join(CATALOG_COLUMNS)}")
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(CATALOG_COLUMNS):
            raise ValueError(f"row {number}: expected {len(CATALOG_COLUMNS)} columns, got {len(row)}")
    return [CatalogEntry.model_validate(dict(zip(CATALOG_COLUMNS, row, strict=True))) for row in rows[1:]]


def write_catalog(path: str | Path, entries: Sequence[CatalogEntry]) -> None:
    """The catalog as CSV; durations to one decimal."""
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(CATALOG_COLUMNS)
        writer.writerows(
            (e.song_id, e.title, e.artist, e.itunes_track_id, f"{e.duration_seconds:.1f}", e.origin.value)
            for e in entries
        )
