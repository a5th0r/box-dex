"""Progress calculation for a save across (potentially) multiple dexes.

A game can have several pokedexes (e.g. regional + national dex). A
Pokemon's catch status is global per save (DexEntry.pokemon_id), because
the same Pokemon can appear in multiple dexes of the same game. 'Overall'
= progress across the union of all Pokemon from all of the game's dexes;
'per dex' = progress within the Pokemon of just that one dex.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from .models import CatchStatus, DexEntry, Pokedex, PokedexEntry, SaveFile


def save_progress(db: Session, save: SaveFile) -> dict:
    game_pokedex_ids = save.game.pokedexes or []

    dexes = db.query(Pokedex).filter(Pokedex.id.in_(game_pokedex_ids)).all()
    dexes_by_id = {d.id: d for d in dexes}
    # Order as defined in the game (game.pokedexes), not alphabetical.
    ordered_dexes = [dexes_by_id[pid] for pid in game_pokedex_ids if pid in dexes_by_id]

    entries_query = db.query(PokedexEntry.pokedex_id, PokedexEntry.pokemon_id).filter(
        PokedexEntry.pokedex_id.in_(game_pokedex_ids)
    )
    if save.hide_forms:
        # Keep this in sync with the row filtering in routers/dex.py's
        # _dex_rows() - otherwise the progress numbers shown here wouldn't
        # match what the (forms-hidden) grid actually displays.
        entries_query = entries_query.filter(PokedexEntry.is_form.is_(False))

    pokemon_by_dex: dict[str, set[str]] = {}
    all_pokemon_ids: set[str] = set()
    for pdex_id, pokemon_id in entries_query.all():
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
