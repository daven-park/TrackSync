"""
Create the local SQLite schema and load the seed song catalog into it.

Usage:
    uv run python -m setlister.api.seed
"""

from __future__ import annotations

from pathlib import Path

from setlister.api.database import Base, SessionLocal, engine
from setlister.api.models import SongRecord
from setlister.catalog.seed_catalog import load_seed_catalog

DEFAULT_CATALOG = Path("data/catalog_seed.csv")


def seed(catalog_path: Path = DEFAULT_CATALOG) -> int:
    Base.metadata.create_all(engine)
    songs = load_seed_catalog(catalog_path)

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
