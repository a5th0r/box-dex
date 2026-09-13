from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CatchStatus, DexEntry, PokedexEntry, PokemonSpecies, SaveFile
from ..progress import save_progress

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")

def _next_status(current: CatchStatus, track_seen: bool) -> CatchStatus:
    if track_seen:
        order = [CatchStatus.unknown, CatchStatus.seen, CatchStatus.caught]
        idx = order.index(current) if current in order else 0
        return order[(idx + 1) % len(order)]
    # 2-Stufen-Modus: unbekannt <-> gefangen. Ein evtl. noch vorhandener
    # "gesehen"-Altbestand (z.B. nach Umschalten von 3 auf 2 Stufen) zaehlt
    # dabei als "noch nicht gefangen" - ein Klick faengt es direkt.
    return CatchStatus.unknown if current == CatchStatus.caught else CatchStatus.caught


def _get_save_or_404(db: Session, save_id: int) -> SaveFile:
    save = db.get(SaveFile, save_id)
    if not save:
        raise HTTPException(status_code=404, detail="Spielstand nicht gefunden")
    return save


def _resolve_active_pokedex_id(save: SaveFile, requested: str | None) -> str | None:
    """Welcher Dex-Tab ist aktiv: der angeforderte (wenn gueltig fuer dieses Spiel) oder der erste."""
    available = save.game.pokedexes or []
    if requested and requested in available:
        return requested
    return available[0] if available else None


def _dex_rows(
    db: Session,
    save: SaveFile,
    pokedex_id: str,
    status: str = "",
    search: str = "",
    hide_forms: bool = False,
) -> list[dict]:
    """Verbindet die Eintraege EINES bestimmten Dex mit dem (spielstand-globalen) Fang-Status."""
    entries = (
        db.query(PokedexEntry, PokemonSpecies)
        .join(PokemonSpecies, PokemonSpecies.id == PokedexEntry.pokemon_id)
        .filter(PokedexEntry.pokedex_id == pokedex_id)
        .order_by(PokedexEntry.position)
        .all()
    )

    status_by_pokemon = {
        de.pokemon_id: de for de in db.query(DexEntry).filter(DexEntry.save_id == save.id).all()
    }

    rows = []
    for pdex_entry, species in entries:
        if hide_forms and pdex_entry.is_form:
            continue
        dex_entry = status_by_pokemon.get(species.id)
        current_status = dex_entry.status if dex_entry else CatchStatus.unknown
        if status and current_status.value != status:
            continue
        if search and search.lower() not in species.name.lower():
            continue
        rows.append(
            {
                "pokemon_id": species.id,
                "dex_num": pdex_entry.dex_num,
                "national_dex_num": species.dex_num,
                "name": species.name,
                "type1": species.type1,
                "type2": species.type2,
                "is_legendary": species.is_legendary,
                "is_mythical": species.is_mythical,
                "is_form": pdex_entry.is_form,
                "status": current_status,
                "is_shiny": dex_entry.is_shiny if dex_entry else False,
            }
        )
    return rows


@router.get("/saves/{save_id}")
def save_detail(request: Request, save_id: int, dex: str = "", db: Session = Depends(get_db)):
    save = _get_save_or_404(db, save_id)
    active_pokedex_id = _resolve_active_pokedex_id(save, dex)
    rows = _dex_rows(db, save, active_pokedex_id, hide_forms=save.hide_forms) if active_pokedex_id else []
    progress = save_progress(db, save)
    return templates.TemplateResponse(
        "save_detail.html",
        {
            "request": request,
            "save": save,
            "rows": rows,
            "status_filter": "",
            "search": "",
            "progress": progress,
            "active_pokedex_id": active_pokedex_id,
        },
    )


@router.get("/saves/{save_id}/grid")
def save_grid(
    request: Request,
    save_id: int,
    dex: str = "",
    status: str = "",
    q: str = "",
    db: Session = Depends(get_db),
):
    save = _get_save_or_404(db, save_id)
    active_pokedex_id = _resolve_active_pokedex_id(save, dex)
    rows = (
        _dex_rows(db, save, active_pokedex_id, status=status, search=q, hide_forms=save.hide_forms)
        if active_pokedex_id
        else []
    )
    return templates.TemplateResponse(
        "partials/dex_grid.html",
        {
            "request": request,
            "save": save,
            "rows": rows,
            "status_filter": status,
            "search": q,
            "active_pokedex_id": active_pokedex_id,
        },
    )


@router.post("/saves/{save_id}/pokemon/{pokemon_id}/cycle")
def cycle_status(request: Request, save_id: int, pokemon_id: str, dex: str = "", db: Session = Depends(get_db)):
    save = _get_save_or_404(db, save_id)
    species = db.get(PokemonSpecies, pokemon_id)
    if not species:
        raise HTTPException(status_code=404, detail="Pokemon nicht bekannt")

    entry = (
        db.query(DexEntry)
        .filter(DexEntry.save_id == save_id, DexEntry.pokemon_id == pokemon_id)
        .one_or_none()
    )
    if entry is None:
        entry = DexEntry(save_id=save_id, pokemon_id=pokemon_id, status=CatchStatus.unknown)
        db.add(entry)

    entry.status = _next_status(entry.status, save.track_seen)
    entry.caught_at = datetime.utcnow() if entry.status == CatchStatus.caught else None
    db.commit()

    active_pokedex_id = _resolve_active_pokedex_id(save, dex)
    pokedex_entry = (
        db.query(PokedexEntry)
        .filter(PokedexEntry.pokemon_id == pokemon_id, PokedexEntry.pokedex_id == active_pokedex_id)
        .first()
    )
    row = {
        "pokemon_id": species.id,
        "dex_num": pokedex_entry.dex_num if pokedex_entry else species.dex_num,
        "national_dex_num": species.dex_num,
        "name": species.name,
        "type1": species.type1,
        "type2": species.type2,
        "is_legendary": species.is_legendary,
        "is_mythical": species.is_mythical,
        "is_form": pokedex_entry.is_form if pokedex_entry else False,
        "status": entry.status,
        "is_shiny": entry.is_shiny,
    }
    # Fortschritts-Panel wird per Out-of-Band-Swap mitaktualisiert, damit
    # Gesamt- und Pro-Dex-Fortschritt nach jedem Klick sofort stimmen.
    progress = save_progress(db, save)
    return templates.TemplateResponse(
        "partials/pokemon_cell.html",
        {
            "request": request,
            "save": save,
            "row": row,
            "progress": progress,
            "active_pokedex_id": active_pokedex_id,
            "include_progress_oob": True,
        },
    )
