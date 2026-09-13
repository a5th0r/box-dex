"""Kleines CLI-Tool fuer wiederkehrende Aufgaben.

Nutzung:
    python cli.py sync   # PokePC-Referenzdaten (neu) laden
"""

import argparse
import asyncio
import logging

from app.database import Base, engine
from app.migrate import ensure_schema
from app.sync import run_sync

logging.basicConfig(level=logging.INFO)


def main() -> None:
    parser = argparse.ArgumentParser(description="BoxDex CLI")
    parser.add_argument("command", choices=["sync"])
    args = parser.parse_args()

    if args.command == "sync":
        Base.metadata.create_all(bind=engine)
        ensure_schema(engine)
        stats = asyncio.run(run_sync())
        print(f"Sync fertig: {stats}")


if __name__ == "__main__":
    main()
