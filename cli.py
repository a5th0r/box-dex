"""Small CLI tool for recurring tasks.

Usage:
    python cli.py sync              # (re-)load PokePC reference data
    python cli.py generate-secret   # print a SECRET_KEY value for .env
    python cli.py hash-password     # prompt for a password, print its bcrypt hash for .env
"""

import argparse
import asyncio
import getpass
import logging
import secrets

logging.basicConfig(level=logging.INFO)


def main() -> None:
    parser = argparse.ArgumentParser(description="BoxDex CLI")
    parser.add_argument("command", choices=["sync", "generate-secret", "hash-password"])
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


if __name__ == "__main__":
    main()
