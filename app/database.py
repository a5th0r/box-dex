from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings

is_sqlite = settings.database_url.startswith("sqlite")
connect_args = {"check_same_thread": False} if is_sqlite else {}
engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    # Neon (and poolers/serverless Postgres in general) close idle server-side
    # connections after a short timeout - SQLAlchemy's pool doesn't know that
    # happened and hands out the now-dead connection on the next request,
    # causing "SSL connection has been closed unexpectedly". pool_pre_ping
    # runs a cheap "SELECT 1" before reusing a pooled connection and
    # transparently reconnects if it's dead, instead of surfacing the error.
    # pool_recycle proactively retires connections after 5 minutes so they
    # rarely sit idle long enough to hit Neon's own timeout in the first
    # place. Harmless no-ops for local SQLite.
    pool_pre_ping=True,
    pool_recycle=300,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

if is_sqlite:
    # SQLite ignores foreign key constraints unless explicitly told not to,
    # per connection. Without this, e.g. a SaveFile with an invalid game_id
    # would insert without error and only blow up later when something
    # tries to follow the relationship. Postgres enforces this by default,
    # so this only matters for local/SQLite use.
    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
