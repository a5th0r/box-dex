"""Syncs reference data (games, pokemon, pokedexes) from PokePC into the local DB.

Runs idempotently: existing rows are updated via merge/insert-or-update.
Triggered either automatically once on first boot (ensure_initial_sync,
see below), manually via `python cli.py sync`, or manually from the
running app itself at /admin/sync - PokePC changes rarely enough that a
scheduled job isn't worth it here.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from .database import SessionLocal
from .covers import fetch_igdb_cover_url, resolve_cover_url
from .models import Game, Pokedex, PokedexEntry, PokemonSpecies
from .pokepc_client import PokePCClient

logger = logging.getLogger("boxdex.sync")

LANG = "eng"  # PokePC provides names in multiple languages; we use English as a stable key.

# In-memory status for the manual sync trigger and the auto-sync-on-boot
# check (app/routers/admin.py polls this to show live progress). Resets on
# every process restart - fine for a status display, this was never meant
# to be a durable audit log.
_sync_state: dict = {
    "running": False,
    "last_finished_at": None,  # datetime | None
    "last_stats": None,  # dict | None
    "last_error": None,  # str | None
}


def get_sync_state() -> dict:
    return dict(_sync_state)


async def _fetch_all(client: PokePCClient) -> tuple[list[dict], list[dict], list[dict]]:
    game_ids, pokemon_ids, pokedex_ids = await asyncio.gather(
        client.game_ids(), client.pokemon_ids(), client.pokedex_ids()
    )
    games, pokemon, pokedexes = await asyncio.gather(
        client.games(game_ids), client.pokemon(pokemon_ids), client.pokedexes(pokedex_ids)
    )
    return games, pokemon, pokedexes


def _upsert_games(db: Session, games: list[dict]) -> None:
    for g in games:
        db.merge(
            Game(
                id=g["id"],
                name=g["name"],
                gen=g["gen"],
                series=g["series"],
                game_type=g.get("type", "game"),
                cover_url=resolve_cover_url(g["id"]),  # static covers only (Gen 1-7)
                release_date=g.get("releaseDate"),
                region=g.get("region"),
                platforms=g.get("platforms", []),
                pokedexes=g.get("pokedexes", []),
                features=g.get("features", {}),
            )
        )


def _upsert_pokemon(db: Session, pokemon: list[dict]) -> None:
    for p in pokemon:
        names = p.get("names") or {}
        db.merge(
            PokemonSpecies(
                id=p["id"],
                dex_num=str(p["dexNum"]),
                name=names.get(LANG) or p["id"],
                type1=p["type1"],
                type2=p.get("type2"),
                gen=p["gen"],
                region=p.get("region"),
                is_legendary=p.get("isLegendary", False),
                is_mythical=p.get("isMythical", False),
                is_baby=p.get("isBaby", False),
                is_form=p.get("isForm", False),
                base_species=p.get("baseSpecies"),
            )
        )


def _upsert_pokedexes(db: Session, pokedexes: list[dict]) -> None:
    for pdex in pokedexes:
        db.merge(
            Pokedex(
                id=pdex["id"],
                name=pdex["name"],
                gen=pdex["gen"],
                region=pdex.get("region"),
                is_national=pdex.get("isNational", False),
            )
        )
        # Rewrite entries from scratch (simpler than diffing individual rows).
        # Some dexes list the same Pokemon (pid) more than once (e.g. extra
        # slots/notes for the same entry) - for our purposes the first
        # occurrence is enough, further ones are skipped, otherwise it would
        # violate UniqueConstraint(pokedex_id, pokemon_id).
        db.query(PokedexEntry).filter(PokedexEntry.pokedex_id == pdex["id"]).delete()
        seen_pids: set[str] = set()
        for position, entry in enumerate(pdex.get("entries", [])):
            pid = entry["pid"]
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            db.add(
                PokedexEntry(
                    pokedex_id=pdex["id"],
                    pokemon_id=pid,
                    dex_num=str(entry["dexNum"]),
                    is_form=entry.get("isForm", False),
                    position=position,
                )
            )


async def _fetch_igdb_covers(games: list[dict]) -> dict[str, str]:
    """Fetch IGDB cover URLs for games without static covers.

    Returns dict of game_id -> IGDB cover URL (direct https://images.igdb.com/...).
    Only runs for Gen 8+ (Switch) games where libretro-thumbnails has no covers.
    No local caching - URLs served directly from IGDB CDN.
    """
    # Filter games that need IGDB covers: Gen 8+ and no static cover
    candidates = [
        g for g in games
        if g["gen"] >= 8 and not resolve_cover_url(g["id"])
    ]
    if not candidates:
        return {}

    logger.info("Fetching IGDB covers for %d games (Gen 8+)...", len(candidates))

    results = {}
    # Process with some concurrency but not too aggressive
    semaphore = asyncio.Semaphore(3)

    async def fetch_one(game: dict) -> tuple[str, str | None]:
        async with semaphore:
            cover_url = await fetch_igdb_cover_url(game["id"], game["name"], game["gen"])
            return game["id"], cover_url

    tasks = [fetch_one(g) for g in candidates]
    for coro in asyncio.as_completed(tasks):
        game_id, cover_url = await coro
        if cover_url:
            results[game_id] = cover_url
            logger.info("Fetched IGDB cover for %s: %s", game_id, cover_url)

    return results


async def _update_game_covers(cover_updates: dict[str, str]) -> None:
    """Update Game.cover_url in DB with newly fetched IGDB covers."""
    if not cover_updates:
        return

    db = SessionLocal()
    try:
        for game_id, cover_url in cover_updates.items():
            db.query(Game).filter(Game.id == game_id).update({"cover_url": cover_url})
        db.commit()
        logger.info("Updated %d game cover URLs in database", len(cover_updates))
    except Exception:
        db.rollback()
        logger.exception("Failed to update game covers in DB")
        raise
    finally:
        db.close()


async def run_sync() -> dict[str, int]:
    client = PokePCClient()
    games, pokemon, pokedexes = await _fetch_all(client)

    db = SessionLocal()
    try:
        _upsert_games(db, games)
        _upsert_pokemon(db, pokemon)
        _upsert_pokedexes(db, pokedexes)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    # Fetch IGDB covers for Gen 8+ games (async, after main commit)
    cover_updates = await _fetch_igdb_covers(games)
    if cover_updates:
        await _update_game_covers(cover_updates)

    stats = {"games": len(games), "pokemon": len(pokemon), "pokedexes": len(pokedexes)}
    if cover_updates:
        stats["covers_fetched"] = len(cover_updates)
    logger.info("Sync complete: %s", stats)
    return stats


async def run_sync_tracked() -> None:
    """Runs run_sync() while updating _sync_state, guarding against overlap.

    Used by both the auto-sync-on-boot check and the manual /admin/sync
    trigger, so a status page can show one consistent picture regardless
    of which path started the sync.
    """
    if _sync_state["running"]:
        logger.info("Sync already running - ignoring this trigger.")
        return

    _sync_state["running"] = True
    _sync_state["last_error"] = None
    try:
        stats = await run_sync()
        _sync_state["last_stats"] = stats
        _sync_state["last_finished_at"] = datetime.utcnow()
    except Exception as exc:
        _sync_state["last_error"] = str(exc)
        logger.exception("Sync failed")
    finally:
        _sync_state["running"] = False


async def ensure_initial_sync() -> None:
    """Runs the sync automatically on boot, but only if the DB is still empty.

    Matters for Render's free tier: the container restarts from scratch on
    every spin-up after idling out, but with Postgres (Neon) as the DB the
    data persists across those restarts - so without this check, every
    spin-up would needlessly re-sync ~1600 Pokemon from PokePC before
    serving the first request. With it, this only ever runs once, right
    after the very first deploy. Later re-syncs (e.g. once PokePC adds a
    new game) are triggered manually - see /admin/sync.
    """
    db = SessionLocal()
    try:
        has_data = db.query(Game.id).first() is not None
    finally:
        db.close()

    if has_data:
        return

    logger.info("No games in the database yet - running the initial PokePC sync...")
    await run_sync_tracked()