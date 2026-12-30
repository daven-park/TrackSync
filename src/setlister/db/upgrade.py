from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import Engine, inspect, text

ADDED_COLUMNS: tuple[tuple[str, str, str], ...] = (("track_song_suggestions", "score", "REAL"),)


def add_missing_columns(engine: Engine, columns: Sequence[tuple[str, str, str]] = ADDED_COLUMNS) -> list[str]:
    inspector = inspect(engine)
    added: list[str] = []
    with engine.begin() as connection:
        for table, column, sql_type in columns:
            if not inspector.has_table(table):
                continue
            names = {existing["name"] for existing in inspector.get_columns(table)}
            if column not in names:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
                added.append(f"{table}.{column}")
    return added
