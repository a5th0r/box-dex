from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class CatchStatus(str, enum.Enum):
    unknown = "unknown"  # not seen
    seen = "seen"  # registered in the dex, not caught
    caught = "caught"  # caught / in the team or box


# ---------------------------------------------------------------------------
# Reference data: synced 1:1 from the PokePC dataset (app/sync.py), read-mostly.
# ---------------------------------------------------------------------------


class Game(Base):
    """A game/set from PokePC (e.g. 'Sword', 'Scarlet'). id = PokePC game id.

    PokePC lists every version across 3-4 levels: 'superset' (e.g. "Red,
    Blue & Yellow"), 'set' (e.g. "Sword & Shield"), the individual 'game'
    (e.g. "Sword"), and 'dlc' (e.g. "The Isle of Armor"). For BoxDex only
    individual, actually playable versions matter ('game') - DLC dexes are
    already included in the pokedexes of their base game, so nothing is
    lost by hiding 'dlc' entries.
    """

    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    gen: Mapped[int] = mapped_column(Integer)
    series: Mapped[str] = mapped_column(String(20))
    game_type: Mapped[str] = mapped_column(String(20), default="game")  # game | set | superset | dlc
    cover_url: Mapped[str | None] = mapped_column(String(500), nullable=True)  # IGDB cover, set from covers.py on startup/sync
    release_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    platforms: Mapped[list] = mapped_column(JSON, default=list)
    pokedexes: Mapped[list] = mapped_column(JSON, default=list)  # list of pokedex ids that exist in this game
    features: Mapped[dict] = mapped_column(JSON, default=dict)  # e.g. shiny/tera/gmax support

    saves: Mapped[list["SaveFile"]] = relationship(back_populates="game")


class PokemonSpecies(Base):
    """A Pokemon form entry from PokePC. id = PokePC pokemon id (e.g. 'bulbasaur')."""

    __tablename__ = "pokemon_species"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    dex_num: Mapped[str] = mapped_column(String(10), index=True)
    name: Mapped[str] = mapped_column(String(50))
    type1: Mapped[str] = mapped_column(String(20))
    type2: Mapped[str | None] = mapped_column(String(20), nullable=True)
    gen: Mapped[int] = mapped_column(Integer)
    region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_legendary: Mapped[bool] = mapped_column(Boolean, default=False)
    is_mythical: Mapped[bool] = mapped_column(Boolean, default=False)
    is_baby: Mapped[bool] = mapped_column(Boolean, default=False)
    is_form: Mapped[bool] = mapped_column(Boolean, default=False)
    base_species: Mapped[str | None] = mapped_column(String(50), nullable=True)


class Pokedex(Base):
    """A dex (e.g. 'national', 'paldea'). id = PokePC pokedex id."""

    __tablename__ = "pokedexes"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    gen: Mapped[int] = mapped_column(Integer)
    region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_national: Mapped[bool] = mapped_column(Boolean, default=False)

    entries: Mapped[list["PokedexEntry"]] = relationship(
        back_populates="pokedex", order_by="PokedexEntry.position", cascade="all, delete-orphan"
    )


class PokedexEntry(Base):
    """A row in a dex: which Pokemon at which position/number."""

    __tablename__ = "pokedex_entries"
    __table_args__ = (UniqueConstraint("pokedex_id", "pokemon_id", name="uq_pokedex_pokemon"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pokedex_id: Mapped[str] = mapped_column(ForeignKey("pokedexes.id"), index=True)
    pokemon_id: Mapped[str] = mapped_column(String(50), index=True)
    dex_num: Mapped[str] = mapped_column(String(10))
    is_form: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer)

    pokedex: Mapped["Pokedex"] = relationship(back_populates="entries")


# ---------------------------------------------------------------------------
# Own data: the actual saves and catch progress.
# ---------------------------------------------------------------------------


class SaveFile(Base):
    """A personal save, e.g. 'Sword - Main Save' or 'Scarlet - Nuzlocke'.

    Automatically tracks ALL dexes of the associated game (Game.pokedexes)
    at once - a Pokemon's catch status is global per save (DexEntry is
    keyed by pokemon_id, not tied to a specific dex), only the display and
    progress calculation is broken down per dex.
    """

    __tablename__ = "save_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(120))
    trainer_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    trainer_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"))
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Bumped automatically on any edit (label/trainer/settings). Combined
    # with DexEntry.updated_at (catch activity) to sort the overview by
    # "last touched" - see saves.py's index route.
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    # Controls the click cycle on the dex tiles:
    # True  -> unknown -> seen -> caught -> unknown (3 states)
    # False -> unknown -> caught -> unknown (2 states, no "seen")
    track_seen: Mapped[bool] = mapped_column(Boolean, default=True)
    # Hide forms (isForm entries, e.g. regional variants) in the dex grid -
    # a fixed per-save setting, no longer a live filter.
    hide_forms: Mapped[bool] = mapped_column(Boolean, default=False)

    game: Mapped["Game"] = relationship(back_populates="saves")
    entries: Mapped[list["DexEntry"]] = relationship(back_populates="save", cascade="all, delete-orphan")


class DexEntry(Base):
    """Catch status of a Pokemon within a specific save."""

    __tablename__ = "dex_entries"
    __table_args__ = (UniqueConstraint("save_id", "pokemon_id", name="uq_save_pokemon"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    save_id: Mapped[int] = mapped_column(ForeignKey("save_files.id", ondelete="CASCADE"), index=True)
    pokemon_id: Mapped[str] = mapped_column(String(50), index=True)
    status: Mapped[CatchStatus] = mapped_column(Enum(CatchStatus), default=CatchStatus.unknown)
    is_shiny: Mapped[bool] = mapped_column(Boolean, default=False)
    nickname: Mapped[str | None] = mapped_column(String(50), nullable=True)
    caught_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    save: Mapped["SaveFile"] = relationship(back_populates="entries")
