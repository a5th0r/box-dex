"""Very light ad-hoc migration for new columns on an existing DB.

No replacement for Alembic, but good enough for this personal project: new
nullable/default columns are added via ALTER TABLE, so an existing DB
doesn't have to be recreated on every model change. Works against both
SQLite (local dev) and Postgres (production, e.g. Neon) - the DDL below is
deliberately written to be valid on both (e.g. `DEFAULT TRUE`/`DEFAULT
FALSE` rather than `DEFAULT 1`/`DEFAULT 0`, since Postgres booleans don't
accept a bare integer literal the way SQLite's do). Switch to Alembic once
real migrations (renaming/dropping columns, data backfills) are needed.
"""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (table, column, DDL fragment for "ALTER TABLE <table> ADD COLUMN <column> <ddl>")
_PENDING_COLUMNS: list[tuple[str, str, str]] = [
    ("save_files", "track_seen", "BOOLEAN NOT NULL DEFAULT TRUE"),
    ("save_files", "hide_forms", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("save_files", "trainer_id", "VARCHAR(20)"),
    ("games", "game_type", "VARCHAR(20) NOT NULL DEFAULT 'game'"),
    ("games", "cover_url", "VARCHAR(500)"),
    ("save_files", "updated_at", "TIMESTAMP"),
]


def ensure_schema(engine: Engine) -> None:
    if engine.dialect.name not in ("sqlite", "postgresql"):
        return  # other dialects: please use real migrations (Alembic)

    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl in _PENDING_COLUMNS:
            if not inspector.has_table(table):
                continue  # table doesn't exist yet - create_all() will create it fully
            existing_columns = {col["name"] for col in inspector.get_columns(table)}
            if column not in existing_columns:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
