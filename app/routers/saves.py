from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DexEntry, Game, SaveFile
from ..progress import save_progress

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def index(request: Request, db: Session = Depends(get_db)):
    saves = db.query(SaveFile).all()

    # "Last updated" combines two things: edits to the save itself
    # (SaveFile.updated_at, bumped automatically by the ORM on any change)
    # and catch/status activity (DexEntry.updated_at, per Pokemon). Done in
    # Python rather than SQL because SQLite's multi-arg MAX() and
    # Postgres's GREATEST() aren't interchangeable, and the save count for
    # a personal tool is small enough that this is a non-issue.
    last_entry_update = dict(
        db.query(DexEntry.save_id, func.max(DexEntry.updated_at)).group_by(DexEntry.save_id).all()
    )

    def last_activity(save: SaveFile):
        candidates = [save.created_at, save.updated_at, last_entry_update.get(save.id)]
        return max(c for c in candidates if c is not None)

    saves.sort(key=last_activity, reverse=True)

    progress = {save.id: save_progress(db, save) for save in saves}
    return templates.TemplateResponse(
        "index.html", {"request": request, "saves": saves, "progress": progress}
    )


@router.get("/saves/new")
def new_save_form(request: Request, db: Session = Depends(get_db)):
    games = (
        db.query(Game)
        .filter(Game.game_type == "game")
        .order_by(Game.gen, Game.name)
        .all()
    )
    return templates.TemplateResponse("new_save.html", {"request": request, "games": games, "no_data": not games})


@router.post("/saves")
def create_save(
    label: str = Form(...),
    game_id: str = Form(...),
    trainer_name: str = Form(""),
    trainer_id: str = Form(""),
    notes: str = Form(""),
    track_seen: str = Form("1"),
    hide_forms: str = Form("0"),
    db: Session = Depends(get_db),
):
    save = SaveFile(
        label=label.strip(),
        game_id=game_id,
        trainer_name=trainer_name.strip() or None,
        trainer_id=trainer_id.strip() or None,
        notes=notes.strip() or None,
        track_seen=track_seen == "1",
        hide_forms=hide_forms == "1",
    )
    db.add(save)
    db.commit()
    db.refresh(save)
    return RedirectResponse(url=f"/saves/{save.id}", status_code=303)


@router.get("/saves/{save_id}/edit")
def edit_save_form(request: Request, save_id: int, db: Session = Depends(get_db)):
    save = db.get(SaveFile, save_id)
    if not save:
        raise HTTPException(status_code=404, detail="Save not found")
    return templates.TemplateResponse("edit_save.html", {"request": request, "save": save})


@router.post("/saves/{save_id}/edit")
def update_save(
    save_id: int,
    label: str = Form(...),
    trainer_name: str = Form(""),
    trainer_id: str = Form(""),
    notes: str = Form(""),
    track_seen: str = Form("1"),
    hide_forms: str = Form("0"),
    db: Session = Depends(get_db),
):
    save = db.get(SaveFile, save_id)
    if not save:
        raise HTTPException(status_code=404, detail="Save not found")
    save.label = label.strip()
    save.trainer_name = trainer_name.strip() or None
    save.trainer_id = trainer_id.strip() or None
    save.notes = notes.strip() or None
    save.track_seen = track_seen == "1"
    save.hide_forms = hide_forms == "1"
    db.commit()
    return RedirectResponse(url=f"/saves/{save_id}", status_code=303)


@router.post("/saves/{save_id}/delete")
def delete_save(save_id: int, db: Session = Depends(get_db)):
    save = db.get(SaveFile, save_id)
    if save:
        db.delete(save)
        db.commit()
    return RedirectResponse(url="/", status_code=303)
