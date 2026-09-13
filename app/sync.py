"""Synchronisiert Referenzdaten (Games, Pokemon, Pokedexe) von PokePC in die lokale DB.

Laeuft idempotent: bestehende Zeilen werden per Merge/Insert-or-Update
aktualisiert. Gedacht zum manuellen Anstossen (`python cli.py sync`) oder
per Cron/GitHub Action, analog zum monatlichen AniList-Sync von
anime-birthdays - die PokePC-Daten aendern sich nur bei neuen Spielen/Events.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import Game, Pokedex, PokedexEntry, PokemonSpecies
from .pokepc_client import PokePCClient

logger = logging.getLogger("pokedex_tracker.sync")

LANG = "eng"  # PokePC liefert Namen mehrsprachig; wir nutzen englisch als stabilen Schluessel.
# Fuer eine deutsche UI koennte man hier "deu" verwenden bzw. beides speichern.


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
        # Entries komplett neu schreiben (einfacher als Diffen einzelner Zeilen).
        # Manche Dexe listen dasselbe Pokemon (pid) mehrfach (z.B. zusaetzliche
        # Slots/Notizen zum selben Eintrag) - fuer unsere Zwecke reicht der
        # erste Vorkommen, weitere werden uebersprungen, sonst verletzt es den
        # UniqueConstraint(pokedex_id, pokemon_id).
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

    stats = {"games": len(games), "pokemon": len(pokemon), "pokedexes": len(pokedexes)}
    logger.info("Sync abgeschlossen: %s", stats)
    return stats
