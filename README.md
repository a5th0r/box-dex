# BoxDex

Personal tracker for catch progress across multiple Pokémon saves, in one
central place. Reference data (games, Pokémon, Pokédexes) comes from the
[PokePC Dataset](https://github.com/pokepc/dataset) via its static API at
https://pokepc.github.io/dataset/.

Stack: FastAPI · Jinja2 · HTMX · Bootstrap 5.3 · SQLAlchemy 2.0 · SQLite
locally / Postgres (Neon) in production (same approach as
anime-birthdays.com).

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env

# Generate auth credentials (required - the app won't start without them)
python cli.py generate-secret     # paste output into .env as SECRET_KEY
python cli.py hash-password       # prompts for a password, paste output as AUTH_PASSWORD_HASH
# also set AUTH_USERNAME in .env

# Load PokePC reference data (games, ~1000+ Pokemon, pokedexes)
python cli.py sync

# Start the dev server
uvicorn app.main:app --reload
```

Then open: http://127.0.0.1:8000 and log in.

For local development over plain `http://`, set `SESSION_COOKIE_SECURE=false`
in `.env` - browsers won't send a `Secure` cookie over non-HTTPS, so with
the default `true` you'd get redirected back to the login page in a loop
even with the correct password.

## Auth & public deployment

BoxDex ships with a simple single-user session login (`app/auth.py`,
`app/routers/auth.py`) - built for exactly one thing: keeping this
personal tracker private once it's reachable from the internet.

- **Password**: never stored in plaintext, only as a bcrypt hash
  (`AUTH_PASSWORD_HASH`). Generate it with `python cli.py hash-password`.
- **Sessions**: a signed cookie (`SECRET_KEY` via
  `python cli.py generate-secret`), `SameSite=Lax`, `HttpOnly`, and
  `Secure` whenever `SESSION_COOKIE_SECURE=true` (the default - keep it
  true for any real deployment). Default lifetime is 30 days
  (`SESSION_MAX_AGE_DAYS`).
- **Brute-force protection**: failed logins are rate-limited per IP
  (`LOGIN_RATE_LIMIT_ATTEMPTS` within `LOGIN_RATE_LIMIT_WINDOW_MINUTES`,
  default 5 attempts / 15 min). This is an in-memory, single-process
  limiter (see `app/auth.py` docstring) - fine for one container, not a
  substitute for a real limiter if you ever scale to multiple workers.
- **Every route is protected by default** via `AuthMiddleware` in
  `app/main.py`, which runs before any route handler - only `/login`,
  `/logout`, and `/static/*` are reachable without a session. HTMX
  requests get an `HX-Redirect` response header instead of a normal
  redirect, so an expired session sends you to a real login page instead
  of the login form's HTML getting swapped into some small partial.
- **CSRF**: all state-changing routes are POST-only with a
  `SameSite=Lax` cookie, which already blocks cookies from being sent on
  cross-site POSTs - no separate CSRF tokens for a single-user app like
  this.
- **Startup safety check**: if `SECRET_KEY`, `AUTH_USERNAME`, or
  `AUTH_PASSWORD_HASH` is missing, the app refuses to start rather than
  silently running unprotected.

**Before deploying publicly**, make sure of two things beyond the app
itself:
1. **Real HTTPS in front of it** (reverse proxy with a valid cert - e.g.
   Caddy with automatic Let's Encrypt). `SESSION_COOKIE_SECURE=true`
   depends on this; without HTTPS the session cookie won't be sent at
   all and login will silently fail.
2. **The real client IP reaches BoxDex**, not just the proxy's IP -
   otherwise every visitor shares one rate-limit bucket. With Caddy, that
   generally just works; with other proxies check that
   `request.client.host` (used in `app/routers/auth.py`) reflects the
   actual visitor, not the proxy hop. Render's own free tier already
   handles this correctly via the `--forwarded-allow-ips` flag in
   `render.yaml` (see below) - Render's edge is the only way to reach the
   service, so trusting it there is safe.

## Deploying to Render + Neon

Both have a genuinely free tier as of writing (Sept 2026) - Railway and
Fly.io have both dropped theirs. One caveat: Render's *own* free Postgres
now expires 30 days after creation, so Neon (which doesn't have that
limit) is the right pairing for the database, same as anime-birthdays.

### 1. Create the database (Neon)

1. Sign up at [neon.tech](https://neon.tech) (no card required) and create
   a project.
2. Copy the **pooled** connection string from the dashboard (the default
   one Neon shows you) - it already includes `?sslmode=require`. It looks
   like `postgresql://user:password@ep-xxx-pooler.region.aws.neon.tech/dbname?sslmode=require`.
   The pooled endpoint (PgBouncer) handles reconnects from Render's cold
   starts more gracefully than a direct connection.

### 2. Generate your auth credentials locally

```bash
python cli.py hash-password   # prompts for a password, prints a bcrypt hash
```

Keep the password and the printed hash handy for the next step - `SECRET_KEY`
doesn't need generating manually, Render's blueprint creates it for you.

### 3. Push to GitHub, then deploy on Render

1. Push this repo to a GitHub repo (Render deploys from a repo, not a zip
   upload).
2. On [Render](https://render.com): **New** → **Blueprint**, connect the
   repo. Render detects `render.yaml` and shows the web service it's about
   to create (`plan: free`).
3. Before clicking deploy, fill in the three env vars marked `sync: false`
   in the blueprint - Render prompts for these in the UI:
   - `DATABASE_URL` → the Neon pooled connection string from step 1
   - `AUTH_USERNAME` → your login username
   - `AUTH_PASSWORD_HASH` → the hash from step 2
4. Deploy. `SECRET_KEY` is generated automatically; everything else comes
   from `render.yaml`.

### 4. First boot

The first deploy starts with an empty database, so the app automatically
runs the PokePC sync once in the background on startup (`ensure_initial_sync()`
in `app/sync.py`) - it doesn't block the health check, but the game picker
at `/saves/new` will be empty for the ~1-2 minutes the sync takes. Reload
that page after a bit and the full game list (with covers) shows up. This
only happens once: the synced data lives in Neon, not on Render's
ephemeral filesystem, so it survives every later spin-down/spin-up.

### Re-syncing later (e.g. PokePC adds a new game)

Visit **`/admin/sync`** (linked in the navbar as "Sync data") while logged
in and click "Trigger sync now" - no shell access, local `DATABASE_URL`
juggling, or scheduled job needed. It's an upsert against the live DB, so
it's safe to run anytime and never touches your saves/progress. The page
shows live status (polls itself via HTMX while running) and the
result/timestamp of the last run. That status is only kept in memory
though - it resets on every restart/spin-down, so "no sync recorded" after
a restart just means the process is fresh, not that the data is gone
(check the game picker if unsure).

### Notes on Render's free tier

- The service spins down after 15 minutes of no traffic and takes
  roughly 30-60 seconds to wake back up on the next request - normal for
  a personal single-user tool, just don't be surprised by the first
  request after a while being slow.
- 750 free instance-hours/month - for one single-user service that's
  effectively unlimited (750h > the hours in a month).
- Custom domains get a free TLS cert automatically if you want something
  nicer than `*.onrender.com`.

## Project structure

```
app/
  config.py         Settings (DATABASE_URL, POKEPC_BASE_URL, auth, ...)
  database.py       Engine/Session/Base
  models.py         Reference data (Game, PokemonSpecies, Pokedex, PokedexEntry)
                     + own data (SaveFile, DexEntry)
  pokepc_client.py  Async client for the static PokePC API
  sync.py           Upsert logic: PokePC -> local DB
  covers.py         Static PokePC game id -> box art URL mapping
  migrate.py        Lightweight ad-hoc schema migration (SQLite + Postgres)
  auth.py           Password hashing, session auth middleware, rate limiter
  routers/
    auth.py         Login/logout routes
    admin.py        Manual data sync trigger (/admin/sync)
    saves.py        Create/list/delete saves
    dex.py          Dex grid per save, status toggle via HTMX
  templates/        Jinja2 (Bootstrap + HTMX, no dedicated JS framework)
cli.py              `python cli.py sync` / `generate-secret` / `hash-password`
render.yaml         Render Blueprint for deployment (see below)
.python-version     Python version pin, read by Render's build
```

## Data model (short version)

- **Game / PokemonSpecies / Pokedex / PokedexEntry**: synced 1:1 from
  PokePC, read-only from the app's perspective. `Game.pokedexes` refers to
  the pokedex ids that exist in this game (often regional + national dex).
  `Game.game_type` distinguishes PokePC's four levels: `superset` (e.g.
  "Red, Blue & Yellow"), `set` (e.g. "Sword & Shield"), the individual
  `game` (e.g. "Sword"), and `dlc` (e.g. "The Isle of Armor"). The game
  picker when creating a save only shows `game_type == "game"` - DLC
  dexes aren't lost in the process, they're already included in the
  `pokedexes` of the corresponding base game (e.g. "Sword" already has
  `galar-isle-armor`).
- **SaveFile**: a personal save ("Shield - Main Save"), refers to a
  `Game`. Automatically tracks **all** dexes of that game together -
  there's no more dex selection when creating a save.
- **DexEntry**: catch status (`unknown` / `seen` / `caught`) of a Pokémon
  *within* a specific save - **save-global**, not per dex. Since the same
  Pokémon can appear in multiple dexes of the same game (e.g. regional
  and national dex), a catch automatically counts everywhere.

## Progress display

`app/progress.py` computes, per save:
- **Overall**: progress across the union of all Pokémon from all of the
  game's dexes.
- **Per dex**: progress within the Pokémon of just that one dex.

The detail page shows tabs to switch between dexes for games with more
than one; the progress panel at the top updates live via an HTMX
out-of-band swap after every tile click.

## Other features

- **Cover artwork**: creating a save shows a cover grid instead of a
  dropdown (`app/covers.py`); game covers also appear on every save card
  in the overview and small on the detail page. Source:
  [libretro-thumbnails](https://github.com/libretro-thumbnails) (the
  RetroArch project's boxart collection). Covers GB/GBC/GBA/GameCube/
  DS/3DS; **Switch games** (Sword/Shield, Scarlet/Violet, Legends:
  Arceus/Z-A, Brilliant Diamond/Shining Pearl, Let's Go) have **no
  cover**, because RetroArch doesn't emulate Switch games and the
  collection doesn't include them accordingly - a plain placeholder with
  the game name is shown instead. Every stored URL was manually verified
  against the real source (no generic URL template possible, since the
  filenames follow the No-Intro naming convention with region/language
  tags).

- **Editing**: label, trainer name, trainer ID, notes, and status mode can
  be changed
  afterwards via "Edit" on the detail page. The game itself is
  intentionally not editable (otherwise progress wouldn't match the dex
  anymore).
- **Status mode per save** (`SaveFile.track_seen`): controls the click
  cycle on the dex tiles.
  - 3 states (default): `unknown → seen → caught → unknown`
  - 2 states: `unknown → caught → unknown` (no "seen")
  - A Pokémon already marked "seen" counts as "not yet caught" in
    2-state mode - one click catches it directly, nothing is lost.
- **Forms** (`SaveFile.hide_forms`): a fixed per-save setting (at
  creation or under "Edit") for whether forms (`isForm` entries, e.g.
  regional variants) are shown or hidden in the dex grid - no longer a
  live filter. Visible forms get a small "F" badge to tell them apart.

## Schema changes on an existing database

`app/migrate.py` automatically adds new, simple columns (currently:
`track_seen`, `hide_forms`, `trainer_id`, `game_type`, `cover_url`) at
startup via `ALTER TABLE` - works against both SQLite (local dev) and
Postgres (production), no manual DB reset needed either way. This is an
intentionally simple ad-hoc solution for this personal project, not a
replacement for real migrations. Once more complex changes are needed
(renaming/removing columns, constraints, data backfills), switch to
Alembic.

## Sync strategy

The sync (`app/sync.py`) loads the three index files (`games`, `pokemon`,
`pokedexes`) and then, in parallel (with a concurrency limit), all detail
files, writing them via `session.merge()` into the DB. It's idempotent -
safe to run anytime, never touches saves/progress. Three ways to trigger
it: automatically once on first boot against an empty DB
(`ensure_initial_sync()`), manually via `python cli.py sync`, or manually
from the running app at `/admin/sync`. No scheduled job (cron/GitHub
Action) - PokePC changes rarely enough that triggering it by hand when
needed is simpler than maintaining a schedule.

## Known gaps in this first draft (intentionally kept simple)

- **Single user only, no password reset UI** - by design for a personal
  tool. To change the password, generate a new hash
  (`python cli.py hash-password`) and update `AUTH_PASSWORD_HASH` in
  `.env`, then restart. No 2FA either.
- **Sprites**: loaded from `PokeAPI/sprites` (public GitHub repo) via the
  national dex number; not part of the PokePC dataset itself. For
  forms/regional variants the sprite can therefore be a mismatch - a good
  next step would be resolving it more precisely via `refs.pkApiId`/
  `refs.showdown` from the Pokemon detail data.
- **Box presets** (`classic`/`modern`) from PokePC aren't wired up yet -
  could later be used to build a box view instead of just a grid/list.
- **No caching of the raw PokePC JSON** - every sync reloads everything.
  For very frequent syncs, consider local JSON copies or ETags.
