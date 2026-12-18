"""Small CLI tool for recurring tasks.

Usage:
    python cli.py sync              # (re-)load PokePC reference data
    python cli.py generate-secret   # print a SECRET_KEY value for .env
    python cli.py hash-password     # prompt for a password, print its bcrypt hash for .env
    python cli.py verify-covers     # check app/covers.py against the IGDB API (needs IGDB_* env)
"""

import argparse
import asyncio
import getpass
import logging
import secrets

logging.basicConfig(level=logging.INFO)


def main() -> None:
    parser = argparse.ArgumentParser(description="BoxDex CLI")
    parser.add_argument("command", choices=["sync", "generate-secret", "hash-password", "verify-covers"])
    args = parser.parse_args()

    if args.command == "sync":
        from app.database import Base, engine
        from app.migrate import ensure_schema
        from app.sync import run_sync

        Base.metadata.create_all(bind=engine)
        ensure_schema(engine)
        stats = asyncio.run(run_sync())
        print(f"Sync done: {stats}")

    elif args.command == "generate-secret":
        print(secrets.token_hex(32))

    elif args.command == "hash-password":
        # Imported lazily so `sync` and `generate-secret` don't need bcrypt
        # installed if someone trims requirements down for a minimal setup.
        from app.auth import hash_password

        password = getpass.getpass("Password: ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            raise SystemExit("Passwords don't match.")
        if len(password) < 8:
            raise SystemExit("Please use at least 8 characters - this will be your public login.")
        print(hash_password(password))

    elif args.command == "verify-covers":
        verify_covers()


def verify_covers() -> None:
    from app.covers import IGDB_COVERS
    from app.igdb import fetch_cover_ids

    found = fetch_cover_ids([slug for slug, _ in IGDB_COVERS.values()])
    problems = 0
    for game_id, (slug, image_id) in IGDB_COVERS.items():
        info = found.get(slug)
        if info is None:
            problems += 1
            print(f"MISSING  {game_id}: IGDB has no game with slug '{slug}'")
        elif info["image_id"] != image_id:
            problems += 1
            print(f"CHANGED  {game_id} ({info['name']}): {image_id} -> {info['image_id']}")
            new_id = info["image_id"]
            print(f'         update covers.py: "{game_id}": ("{slug}", "{new_id}"),')
    print(f"{len(IGDB_COVERS) - problems}/{len(IGDB_COVERS)} covers up to date.")
    if problems:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
