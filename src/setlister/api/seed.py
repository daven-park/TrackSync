"""
Create the local SQLite schema and load the reference song catalog (data/catalog.csv, specs/019) into it.

Usage:
    uv run python -m setlister.api.seed
"""

from __future__ import annotations

from pathlib import Path

from setlister.catalog.seed_catalog import load_catalog
from setlister.db.database import Base, SessionLocal, engine
from setlister.db.models import SongRecord

# data/catalog_seed.csv stays the catalog build's input (`python -m setlister.catalog.build`).
DEFAULT_CATALOG = Path("data/catalog.csv")


def seed(catalog_path: Path = DEFAULT_CATALOG) -> int:
    Base.metadata.create_all(engine)
    songs = load_catalog(catalog_path)

    with SessionLocal() as session:
        for song in songs:
            session.merge(SongRecord(song_id=song.song_id, title=song.title, artist=song.artist))
        session.commit()

    return len(songs)


def main() -> None:
    count = seed(DEFAULT_CATALOG)
    print(f"Seeded {count} songs into {engine.url}")


if __name__ == "__main__":
    main()
