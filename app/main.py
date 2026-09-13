from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .migrate import ensure_schema
from .routers import dex, saves

# Fuer den ersten Entwurf reicht create_all; sobald groessere Migrationen
# noetig werden (Spaltenaenderungen o.ae.) sollte hier auf Alembic
# umgestellt werden. ensure_schema() zieht neue, einfache Spalten in
# bestehenden SQLite-DBs automatisch nach.
Base.metadata.create_all(bind=engine)
ensure_schema(engine)

app = FastAPI(title="BoxDex")
app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(saves.router)
app.include_router(dex.router)
