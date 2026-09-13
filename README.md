# BoxDex

Persönlicher Tracker für den Fang-Fortschritt über mehrere Pokémon-Spielstände
hinweg, an einer zentralen Stelle. Referenzdaten (Spiele, Pokémon, Pokédexe)
kommen von [PokePC Dataset](https://github.com/pokepc/dataset) über die
statische API unter https://pokepc.github.io/dataset/.

Stack: FastAPI · Jinja2 · HTMX · Bootstrap 5.3 · SQLAlchemy 2.0 · SQLite
(gleicher Ansatz wie bei anime-birthdays.com).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# PokePC-Referenzdaten laden (Spiele, ~1000+ Pokemon, Pokedexe)
python cli.py sync

# Dev-Server starten
uvicorn app.main:app --reload
```

Danach: http://127.0.0.1:8000

## Projektstruktur

```
app/
  config.py         Settings (DATABASE_URL, POKEPC_BASE_URL, ...)
  database.py       Engine/Session/Base
  models.py         Referenzdaten (Game, PokemonSpecies, Pokedex, PokedexEntry)
                     + eigene Daten (SaveFile, DexEntry)
  pokepc_client.py  Async-Client für die statische PokePC-API
  sync.py           Upsert-Logik: PokePC -> lokale DB
  routers/
    saves.py        Spielstände anlegen/auflisten/löschen
    dex.py          Dex-Grid je Spielstand, Status-Toggle per HTMX
  templates/        Jinja2 (Bootstrap + HTMX, kein eigenes JS-Framework)
cli.py              `python cli.py sync`
```

## Datenmodell (Kurzfassung)

- **Game / PokemonSpecies / Pokedex / PokedexEntry**: 1:1 aus PokePC gesynct,
  read-only aus Sicht der App. `Game.pokedexes` verweist auf die Pokedex-IDs,
  die in diesem Spiel existieren (oft Regional- + Nationaldex).
  `Game.game_type` unterscheidet PokePCs vier Ebenen: `superset` (z.B. "Rot,
  Blau & Gelb"), `set` (z.B. "Schwert & Schild"), das einzelne `game` (z.B.
  "Schwert") und `dlc` (z.B. "Die Insel der Rüstung"). Die Spiele-Auswahl
  beim Anlegen eines Spielstands zeigt nur `game_type == "game"` – DLC-Dexe
  gehen dabei nicht verloren, sie stecken schon in den `pokedexes` des
  zugehörigen Basisspiels (z.B. hat "Schwert" `galar-isle-armor` mit drin).
- **SaveFile**: ein eigener Spielstand ("Schild – Hauptspielstand"),
  verweist auf ein `Game`. Trackt automatisch **alle** Dexe dieses Spiels
  gemeinsam – es gibt keine Dex-Auswahl mehr beim Anlegen.
- **DexEntry**: Fang-Status (`unknown` / `seen` / `caught`) eines Pokémon
  *innerhalb* eines konkreten Spielstands – **spielstand-global**, nicht pro
  Dex. Da dasselbe Pokémon in mehreren Dexen desselben Spiels vorkommen kann
  (z.B. Regional- und Nationaldex), zählt ein Fang automatisch überall mit.

## Fortschrittsanzeige

`app/progress.py` berechnet pro Spielstand:
- **Gesamt**: Fortschritt über die Vereinigungsmenge aller Pokémon aus allen
  Dexen des Spiels.
- **Pro Dex**: Fortschritt nur innerhalb der Pokémon dieses einen Dex.

Auf der Detailseite gibt es bei Spielen mit mehreren Dexen Tabs zum
Wechseln; das Fortschritts-Panel oben aktualisiert sich per HTMX
Out-of-Band-Swap live nach jedem Klick auf eine Kachel.

## Weitere Funktionen

- **Bearbeiten**: Bezeichnung, Trainername, Notizen und der Status-Modus
  lassen sich über „Bearbeiten" auf der Detailseite nachträglich ändern.
  Das Spiel selbst ist bewusst nicht änderbar (der Fortschritt passt sonst
  nicht mehr zum Dex).
- **Status-Modus pro Spielstand** (`SaveFile.track_seen`): steuert den
  Klick-Zyklus auf den Dex-Kacheln.
  - 3 Stufen (Standard): `unbekannt → gesehen → gefangen → unbekannt`
  - 2 Stufen: `unbekannt → gefangen → unbekannt` (kein „gesehen")
  - Ein bereits als „gesehen" markiertes Pokémon zählt im 2-Stufen-Modus als
    „noch nicht gefangen" – ein Klick fängt es direkt, nichts geht verloren.
- **Formen** (`SaveFile.hide_forms`): feste Einstellung pro Spielstand
  (bei Anlage oder unter „Bearbeiten"), ob Formen (`isForm`-Einträge, z.B.
  regionale Varianten) im Dex-Grid angezeigt oder ausgeblendet werden – kein
  Live-Filter mehr. Eingeblendete Formen bekommen ein kleines „F"-Badge zur
  Unterscheidung.

## Schema-Änderungen an einer bestehenden boxdex.db

`app/migrate.py` zieht neue, einfache Spalten (aktuell: `track_seen`,
`hide_forms`) beim Start automatisch per `ALTER TABLE` nach – kein manueller
DB-Reset nötig. Das ist eine bewusst simple Ad-hoc-Lösung für dieses
persönliche Projekt, kein Ersatz für echte Migrationen. Sobald z.B. mal auf
Postgres umgestiegen wird oder komplexere Änderungen (Spalten
umbenennen/entfernen, Constraints) nötig sind, empfiehlt sich der Umstieg
auf Alembic.

## Sync-Strategie

`python cli.py sync` lädt die drei Index-Dateien (`games`, `pokemon`,
`pokedexes`) und danach parallel (mit Concurrency-Limit) alle Detaildateien,
und schreibt sie per `session.merge()` in SQLite. Das ist idempotent und
günstig genug, um es z. B. wöchentlich per Cron/GitHub Action laufen zu
lassen – die Daten ändern sich nur bei neuen Spielen/Events.

## Bekannte Lücken in diesem ersten Entwurf (bewusst simpel gehalten)

- **Kein Auth/Multi-User** – als persönliches Tool aktuell nicht nötig.
- **Sprites**: geladen von `PokeAPI/sprites` (öffentliches GitHub-Repo) über
  die nationale Dex-Nummer; nicht Teil des PokePC-Datasets selbst. Bei
  Formen/regionalen Varianten kann das Sprite daher unpassend sein – wäre
  ein guter nächster Schritt (z. B. über `refs.pkApiId`/`refs.showdown` aus
  den Pokemon-Detaildaten gezielter auflösen).
- **Box-Presets** (`classic`/`modern`) aus PokePC sind noch nicht angebunden
  – ließen sich später nutzen, um eine Box-Ansicht statt nur Grid/Liste zu
  bauen.
- **Kein Deployment-Setup** – lokal gedacht; Umstieg auf Postgres nur über
  `DATABASE_URL` in der `.env`.
- **Kein Caching der rohen PokePC-JSONs** – jeder Sync lädt alles neu.
  Bei sehr häufigem Sync ggf. lokale JSON-Kopien oder ETags einbauen.
