"""Fortschrittsberechnung fuer einen Spielstand ueber (potenziell) mehrere Dexe.

Ein Spiel kann mehrere Pokedexe haben (z.B. Regional- + Nationaldex). Der
Fang-Status eines Pokemon ist pro Spielstand global (DexEntry.pokemon_id),
weil dasselbe Pokemon in mehreren Dexen desselben Spiels auftauchen kann.
'Gesamt' = Fortschritt ueber die Vereinigungsmenge aller Pokemon aus allen
Dexen des Spiels; 'pro Dex' = Fortschritt nur innerhalb der Pokemon dieses
einen Dex.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from .models import CatchStatus, DexEntry, Pokedex, PokedexEntry, SaveFile


def save_progress(db: Session, save: SaveFile) -> dict:
    game_pokedex_ids = save.game.pokedexes or []

    dexes = db.query(Pokedex).filter(Pokedex.id.in_(game_pokedex_ids)).all()
    dexes_by_id = {d.id: d for d in dexes}
    # Reihenfolge wie im Spiel definiert (game.pokedexes), nicht alphabetisch.
    ordered_dexes = [dexes_by_id[pid] for pid in game_pokedex_ids if pid in dexes_by_id]

    pokemon_by_dex: dict[str, set[str]] = {}
    all_pokemon_ids: set[str] = set()
    for pdex_id, pokemon_id in (
        db.query(PokedexEntry.pokedex_id, PokedexEntry.pokemon_id)
        .filter(PokedexEntry.pokedex_id.in_(game_pokedex_ids))
        .all()
    ):
        pokemon_by_dex.setdefault(pdex_id, set()).add(pokemon_id)
        all_pokemon_ids.add(pokemon_id)

    status_by_pokemon = {
        de.pokemon_id: de.status for de in db.query(DexEntry).filter(DexEntry.save_id == save.id).all()
    }

    def _counts(pokemon_ids: set[str]) -> dict:
        caught = sum(1 for pid in pokemon_ids if status_by_pokemon.get(pid) == CatchStatus.caught)
        seen = sum(1 for pid in pokemon_ids if status_by_pokemon.get(pid) == CatchStatus.seen)
        return {"total": len(pokemon_ids), "caught": caught, "seen": seen}

    return {
        "overall": _counts(all_pokemon_ids),
        "per_dex": [
            {"id": dex.id, "name": dex.name, "is_national": dex.is_national, **_counts(pokemon_by_dex.get(dex.id, set()))}
            for dex in ordered_dexes
        ],
    }
