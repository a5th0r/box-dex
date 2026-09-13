from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, JSON, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class CatchStatus(str, enum.Enum):
    unknown = "unknown"  # nicht gesehen
    seen = "seen"  # im Dex registriert, nicht gefangen
    caught = "caught"  # gefangen / im Team oder Box


# ---------------------------------------------------------------------------
# Referenzdaten: 1:1 aus dem PokePC Dataset gesynct (app/sync.py), read-mostly.
# ---------------------------------------------------------------------------


class Game(Base):
    """Ein Spiel/Set aus PokePC (z.B. 'Schwert', 'Karmesin'). id = PokePC game id.

    PokePC listet jede Version auf 3-4 Ebenen: 'superset' (z.B. "Rot, Blau &
    Gelb"), 'set' (z.B. "Schwert & Schild"), das einzelne 'game' (z.B.
    "Schwert") und 'dlc' (z.B. "Die Insel der Rüstung"). Fuer BoxDex sind nur
    einzelne, tatsaechlich spielbare Versionen relevant ('game') - DLC-Dexe
    sind bereits in den pokedexes des zugehoerigen Basisspiels enthalten,
    gehen beim Ausblenden von 'dlc'-Eintraegen also nicht verloren.
    """

    __tablename__ = "games"

    id: Mapped[str] = mapped_column(String(50), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    gen: Mapped[int] = mapped_column(Integer)
    series: Mapped[str] = mapped_column(String(20))
    game_type: Mapped[str] = mapped_column(String(20), default="game")  # game | set | superset | dlc
    release_date: Mapped[str | None] = mapped_column(String(10), nullable=True)
    region: Mapped[str | None] = mapped_column(String(50), nullable=True)
    platforms: Mapped[list] = mapped_column(JSON, default=list)
    pokedexes: Mapped[list] = mapped_column(JSON, default=list)  # Liste von Pokedex-IDs, die im Spiel existieren
    features: Mapped[dict] = mapped_column(JSON, default=dict)  # z.B. shiny/tera/gmax-Support

    saves: Mapped[list["SaveFile"]] = relationship(back_populates="game")


class PokemonSpecies(Base):
    """Eine Pokemon-Formen-Entry aus PokePC. id = PokePC pokemon id (z.B. 'bulbasaur')."""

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
    """Ein Dex (z.B. 'national', 'paldea'). id = PokePC pokedex id."""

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
    """Eine Zeile in einem Dex: welches Pokemon an welcher Position/Nummer."""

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
# Eigene Daten: die eigentlichen Spielstaende und der Fang-Fortschritt.
# ---------------------------------------------------------------------------


class SaveFile(Base):
    """Ein eigener Spielstand, z.B. 'Schwert - Hauptspielstand' oder 'Karmesin - Nuzlocke'.

    Trackt automatisch ALLE Dexe des zugehoerigen Spiels (Game.pokedexes) in
    einem Rutsch - der Fang-Status eines Pokemon ist pro Spielstand global
    (DexEntry ist an pokemon_id, nicht an einen bestimmten Dex gebunden), nur
    die Anzeige/Fortschrittsberechnung wird pro Dex aufgeschluesselt.
    """

    __tablename__ = "save_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(120))
    trainer_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    trainer_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    game_id: Mapped[str] = mapped_column(ForeignKey("games.id"))
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Steuert den Klick-Zyklus auf den Dex-Kacheln:
    # True  -> unbekannt -> gesehen -> gefangen -> unbekannt (3 Stufen)
    # False -> unbekannt -> gefangen -> unbekannt (2 Stufen, kein "gesehen")
    track_seen: Mapped[bool] = mapped_column(Boolean, default=True)
    # Formen (isForm-Eintraege, z.B. regionale Varianten) im Dex-Grid
    # ausblenden - feste Einstellung pro Spielstand, kein Live-Filter mehr.
    hide_forms: Mapped[bool] = mapped_column(Boolean, default=False)

    game: Mapped["Game"] = relationship(back_populates="saves")
    entries: Mapped[list["DexEntry"]] = relationship(back_populates="save", cascade="all, delete-orphan")


class DexEntry(Base):
    """Fang-Status eines Pokemon innerhalb eines konkreten Spielstands."""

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
