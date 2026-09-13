"""Sehr leichte Ad-hoc-Migration fuer neue Spalten in einer bestehenden SQLite-DB.

Kein Ersatz fuer Alembic, reicht aber fuer dieses persoenliche Projekt: neue
nullable/default-Spalten werden per ALTER TABLE nachgezogen, damit eine
bestehende boxdex.db nicht bei jeder Modelaenderung geloescht werden muss.
Sobald mal ein echtes Produktions-Setup (z.B. Postgres) dazukommt, lieber auf
Alembic umsteigen.
"""

from __future__ import annotations

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (Tabelle, Spalte, DDL-Fragment fuer "ALTER TABLE <table> ADD COLUMN <column> <ddl>")
_PENDING_COLUMNS: list[tuple[str, str, str]] = [
    ("save_files", "track_seen", "BOOLEAN NOT NULL DEFAULT 1"),
    ("save_files", "hide_forms", "BOOLEAN NOT NULL DEFAULT 0"),
    ("save_files", "trainer_id", "VARCHAR(50)"),
    ("games", "game_type", "VARCHAR(20) NOT NULL DEFAULT 'game'"),
]


def ensure_schema(engine: Engine) -> None:
    if engine.dialect.name != "sqlite":
        return  # andere Dialekte: bitte richtige Migrationen (Alembic) verwenden

    inspector = inspect(engine)
    with engine.begin() as conn:
        for table, column, ddl in _PENDING_COLUMNS:
            if not inspector.has_table(table):
                continue  # Tabelle existiert noch nicht - create_all() legt sie gleich komplett an
            existing_columns = {col["name"] for col in inspector.get_columns(table)}
            if column not in existing_columns:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
