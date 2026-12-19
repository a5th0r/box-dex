# BoxDex

Self-hosted tracker for catch progress across multiple Pokémon saves, in one
central place. Each instance belongs to one person: deploy your own copy
(free on Render + Neon, or anywhere with Docker) and track every save
from Red/Blue to the latest release. Reference data (games, Pokémon, Pokédexes) comes from the
[PokePC Dataset](https://github.com/pokepc/dataset) via its static API at
https://pokepc.github.io/dataset/.

Stack: FastAPI · Jinja2 · HTMX · Bootstrap 5.3 · SQLAlchemy 2.0 · SQLite
locally / Postgres (Neon) in production.

BoxDex is an unofficial, non-commercial fan project - see
[License & data sources](#license--data-sources) below before self-hosting
or forking it.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/a5th0r/box-dex)

| All saves at a glance | Dex grid per save |
|---|---|
| ![Overview of all saves with cover art and progress bars](docs/overview.png) | ![Dex grid with caught, seen and missing Pokémon](docs/dex.png) |

## Quick start: host your own

Pick one:

- **Render + Neon (free, no server to maintain):** click the button
  above, then follow [Deploying to Render + Neon](#deploying-to-render--neon).
- **Docker on your own machine/VPS/NAS:** see
  [Self-hosting with Docker](#self-hosting-with-docker).
- **Local only:** see [Setup](#setup).

Whichever you pick, you need a login - either a username + password hash
or Google sign-in restricted to your own address (see
[Auth & public deployment](#auth--public-deployment)).

## License & data sources

BoxDex's own code is [MIT-licensed](LICENSE). At runtime it displays data
and images pulled live from several third-party sources, each under its
own terms - summarized here so anything you self-host or fork carries
correct attribution:

| Source | Used for | License |
|---|---|---|
| [PokePC Dataset](https://github.com/pokepc/dataset) | Games, Pokémon, Pokédex data | MIT |
| [PokéAPI/sprites](https://github.com/PokeAPI/sprites) | Pokémon sprite images | [PokéAPI License](https://github.com/PokeAPI/pokeapi/blob/master/LICENSE.md) (BSD-3-Clause-style) |
| [IGDB](https://www.igdb.com) | Game box art / covers | [IGDB API terms](https://api-docs.igdb.com/) - attribution required, see note below |
| [Bootstrap](https://getbootstrap.com/) | CSS framework | MIT |
| [htmx](https://htmx.org/) | AJAX/HTMX interactivity | 0BSD |
| [Press Start 2P](https://fonts.google.com/specimen/Press+Start+2P) & [Pixelify Sans](https://fonts.google.com/specimen/Pixelify+Sans) (Google Fonts) | Pixel display/UI fonts | OFL |

**PokePC Dataset** itself aggregates public Pokémon data and credits
[Pokémon Showdown](https://pokemonshowdown.com/), [PokéAPI](https://pokeapi.co/),
[Project Pokémon](https://github.com/projectpokemon), [Serebii.net](https://serebii.net/),
and [Bulbapedia](https://bulbapedia.bulbagarden.net/) - credit flows through
to them as well.

**PokéAPI/sprites**: some sprite sets (e.g. the Gen 6+ style "B&W" sprites
beyond #650, some Gen 9 front/back sprites) are community-contributed;
PokéAPI's own README credits the [Smogon community](https://www.smogon.com/)
and individual artists (DevMike123, JoseBaGra, KingOfThe-X-Roads,
kyledovey/DoveKyle, and the many spriters listed in their
[Special Thanks](https://github.com/PokeAPI/sprites#special-thanks)).

**IGDB covers:** `app/covers.py` maps every PokePC game id to an IGDB
game (by slug) and its cover image id, and the app hotlinks the cover from
IGDB's image CDN (`images.igdb.com`, size `t_cover_big`, 264x352). IGDB
asks for user-facing attribution, which the page footer provides. The
cover art itself remains copyrighted by Nintendo / The Pokémon Company -
IGDB doesn't license the artwork, it only distributes it. If you're
self-hosting a fork and want to be conservative about this, empty the
`IGDB_COVERS` table in `app/covers.py`; the app then shows a text
placeholder wherever a cover is missing.

**Trademarks:** Pokémon and all related names, images, and trademarks are
property of Nintendo, Creatures Inc., and GAME FREAK inc. This project is
not affiliated with, endorsed, sponsored, or approved by any of the above,
PokePC, PokéAPI, or IGDB.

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
personal tracker private once it's reachable from the internet. One
instance = one user: everyone who can log in sees and edits the same
saves, so each person self-hosts their own copy.

Configure at least one login method:

- **Username + password** (`AUTH_USERNAME` + `AUTH_PASSWORD_HASH`) - the
  default, described below.
- **Sign in with Google** (optional, details below) - can replace or
  complement the password login.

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

### Optional: Sign in with Google

1. In the [Google Cloud console](https://console.cloud.google.com/apis/credentials),
   create an **OAuth client ID** of type *Web application*.
2. Add `https://<your-domain>/auth/google/callback` as an authorized
   redirect URI (and `http://localhost:8000/auth/google/callback` for
   local development).
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`
   (the same callback URL), and **`ALLOWED_GOOGLE_EMAILS`** - a
   comma-separated list of the Google accounts allowed in.

`ALLOWED_GOOGLE_EMAILS` is mandatory: without it any Google account could
sign in and see your saves, so BoxDex refuses to start when Google OAuth
is configured but the allowlist is empty. Only verified Google email
addresses are accepted. If you leave `AUTH_USERNAME`/`AUTH_PASSWORD_HASH`
unset, the login page shows only the Google button.

### Before deploying publicly

Make sure of two things beyond the app
itself:
1. **Real HTTPS in front of it** (reverse proxy with a valid cert - e.g.
   Caddy with automatic Let's Encrypt). `SESSION_COOKIE_SECURE=true`
   depends on this; without HTTPS the session cookie won't be sent at
   all and login will silently fail.
2. **The real client IP reaches BoxDex**, not just the proxy's IP -
   otherwise every visitor shares one rate-limit bucket. With Caddy, that
   generally just works. On Render specifically, add `--proxy-headers
   --forwarded-allow-ips='*'` to the start command (see below) so Render's
   edge-supplied `X-Forwarded-For` is trusted - safe there because
   Render's edge is the only way to reach the service. With other
   proxies, check that `request.client.host` (used in
   `app/routers/auth.py`) reflects the actual visitor, not the proxy hop.

## Deploying to Render + Neon

Both have a free tier at the time of writing (check their current
pricing pages). One caveat: Render's *own* free Postgres expires 30 days
after creation, so Neon (which doesn't have that limit) is the better
pairing for the database.

The repo ships a [`render.yaml`](render.yaml) Blueprint, so the service
itself is one click; you only bring the database and your login.

### 1. Create the database (Neon)

1. Sign up at [neon.tech](https://neon.tech) (no card required) and create
   a project.
2. Copy the **pooled** connection string from the dashboard (the default
   one Neon shows you) - it already includes `?sslmode=require`.
3. **Important:** prepend `+psycopg` to the scheme - Neon gives you
   `postgresql://...`, but BoxDex uses the psycopg 3 driver
   (`psycopg[binary]` in `requirements.txt`), and SQLAlchemy only picks
   that driver up if the URL says so explicitly. So turn
   `postgresql://user:password@ep-xxx-pooler.region.aws.neon.tech/dbname?sslmode=require`
   into
   `postgresql+psycopg://user:password@ep-xxx-pooler.region.aws.neon.tech/dbname?sslmode=require`.
   Without this, the app fails at startup with
   `ModuleNotFoundError: No module named 'psycopg2'` (SQLAlchemy's
   default driver for a bare `postgresql://` URL is still psycopg2, which
   isn't installed here on purpose - psycopg2-binary doesn't reliably
   build on Render's Python 3.13 image, hence psycopg 3 instead).

### 2. Generate your auth credentials locally

```bash
python cli.py hash-password    # prompts for a password, prints -> AUTH_PASSWORD_HASH
```

(`SECRET_KEY` is generated by Render when you use the Blueprint. For a
manual setup, create one with `python cli.py generate-secret`.)

### 3a. Create the service from the Blueprint (recommended)

1. Fork this repo (or click the **Deploy to Render** button at the top,
   which does the same from the original repo).
2. On [Render](https://render.com): **New** → **Blueprint**, pick your
   fork.
3. Render asks for the values marked `sync: false` in `render.yaml`:
   - `DATABASE_URL` → the Neon connection string from step 1, with
     `+psycopg` added
   - `AUTH_USERNAME` → your login username
   - `AUTH_PASSWORD_HASH` → from step 2
4. Apply. Everything else (Python version, start command with proxy
   headers, health check, `SECRET_KEY`) comes from the Blueprint. To use
   Google sign-in instead or as well, add the `GOOGLE_*` and
   `ALLOWED_GOOGLE_EMAILS` variables afterwards under **Environment**.

### 3b. Or create the service by hand

1. Push this repo to a GitHub repo (Render deploys from a repo, not a zip
   upload).
2. On [Render](https://render.com): **New** → **Web Service**, connect the
   repo, plan **Free**.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:**
   `uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'`
   (the `--proxy-headers`/`--forwarded-allow-ips` part is optional but
   recommended - see the login rate limiter note above; drop it if you'd
   rather keep the command minimal, it only affects rate-limit accuracy,
   not whether the app runs)
5. **Environment** → add these vars:
   - `PYTHON_VERSION` → `3.13.14` (Render doesn't reliably pick this up
     from `.python-version` - set it explicitly here)
   - `DATABASE_URL` → the Neon connection string from step 1, with
     `+psycopg` added
   - `AUTH_USERNAME` → your login username
   - `AUTH_PASSWORD_HASH` → from step 2
   - `SECRET_KEY` → from `python cli.py generate-secret`

   Everything else has a sensible default (see `.env.example`), including
   `POKEPC_BASE_URL` - only override it if you know the dataset moved;
   PokePC serves its API under a versioned path (currently `/v6`).
6. **Health Check Path:** `/login`
7. Deploy.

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
- **Stale connections**: Neon closes idle server-side connections after a
  short timeout (its pooler/autosuspend behavior). `app/database.py` sets
  `pool_pre_ping=True` and `pool_recycle=300` on the engine specifically
  for this - SQLAlchemy quietly discards and reopens a dead connection
  instead of surfacing `OperationalError: SSL connection has been closed
  unexpectedly`. Verified by killing a live Postgres connection mid-test
  and confirming the next request still returns 200 instead of crashing.

## Self-hosting with Docker

The [`Dockerfile`](Dockerfile) builds a small image that stores its
SQLite database on a volume at `/data` - no external database needed.

```bash
docker build -t boxdex .

# Generate credentials (or run cli.py with a local Python install)
docker run --rm boxdex python cli.py generate-secret
docker run --rm -it boxdex python cli.py hash-password

docker run -d --name boxdex --restart unless-stopped \
  -p 8000:8000 -v boxdex-data:/data \
  -e SECRET_KEY='...' \
  -e AUTH_USERNAME='you' \
  -e AUTH_PASSWORD_HASH='$2b$12$...' \
  boxdex
```

Put an HTTPS reverse proxy in front of it (e.g. Caddy:
`reverse_proxy localhost:8000`) - see
[Before deploying publicly](#before-deploying-publicly). Two settings to
know:

- `FORWARDED_ALLOW_IPS` - the reverse proxy's IP(s), so the login rate
  limiter sees real client IPs via `X-Forwarded-For` (uvicorn defaults to
  `127.0.0.1`; with Docker networking use the proxy container's address).
- `SESSION_COOKIE_SECURE=false` - only for trying it out over plain
  `http://localhost`; keep it `true` behind HTTPS.

To use Postgres instead of SQLite, set `DATABASE_URL` to a
`postgresql+psycopg://...` URL. The first start syncs the PokePC data in
the background (~1-2 minutes); later syncs run from **Sync data** in the
navbar.

## Project structure

```
app/
  config.py         Settings (DATABASE_URL, POKEPC_BASE_URL, auth, ...)
  database.py       Engine/Session/Base
  models.py         Reference data (Game, PokemonSpecies, Pokedex, PokedexEntry)
                     + own data (SaveFile, DexEntry)
  pokepc_client.py  Async client for the static PokePC API
  sync.py           Upsert logic: PokePC -> local DB
  covers.py         Curated PokePC game id -> IGDB cover mapping
  igdb.py           Minimal IGDB API client (only for `cli.py verify-covers`)
  migrate.py        Lightweight ad-hoc schema migration (SQLite + Postgres)
  auth.py           Password hashing, session auth middleware, rate limiter
  routers/
    auth.py         Login/logout routes
    admin.py        Manual data sync trigger (/admin/sync)
    saves.py        Create/list/delete saves
    dex.py          Dex grid per save, status toggle via HTMX
  templates/        Jinja2 (Bootstrap + HTMX, no dedicated JS framework)
cli.py              `python cli.py sync` / `generate-secret` / `hash-password` / `verify-covers`
.python-version     Python version pin for local tooling (pyenv etc.) -
                    Render needs PYTHON_VERSION set manually in its
                    dashboard, it doesn't reliably read this file
Dockerfile          Container image for self-hosting (SQLite on /data)
render.yaml         Render Blueprint (one-click deploy)
docs/               README screenshots
LICENSE             MIT license for BoxDex's own code (see "License & data
                    sources" above for the third-party assets it displays)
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

- **Look & feel**: `app/static/css/style.css` reskins Bootstrap 5.3 into a
  retro handheld-game look, colored after a real Poke Ball - a black page
  canvas (the band), white dialogue-box panels (the shell) with a thick
  border and a hard offset shadow, and red for every primary action.
  Fittingly, "caught" uses red too (a filled tile), "seen" is a black
  dashed outline (sketched but empty), chunky buttons visibly "press" on
  click, a pixel display font (Press Start 2P) is used for page titles,
  and a more legible pixel-styled sans (Pixelify Sans) carries everything
  else. Green/gold are kept only as narrow functional exceptions (generic
  "sync succeeded" alerts, legendary/mythical star marker), not theme
  colors. Bootstrap's grid/layout classes are untouched - only components
  (buttons, cards, forms, alerts, nav-tabs, badges, progress bars, navbar)
  are reskinned, mostly via Bootstrap's own CSS custom properties rather
  than fighting selector specificity.

- **Cover artwork**: creating a save shows a cover grid instead of a
  dropdown; game covers also appear on every save card in the overview
  and small on the detail page. Every game PokePC lists - all editions
  from Red/Blue to Winds/Waves, the DLCs, GO, HOME, Pokopia, Champions -
  has a cover from IGDB, all in the same 3:4 format. The mapping in
  `app/covers.py` is curated by hand on purpose: PokePC names are bare
  edition names ("Red", "X", "Sword"), and an IGDB name search for those
  returns unrelated games. Sets like "Red & Blue" reuse their first
  edition's cover. The URLs are written into the database on every app
  start and sync, so a deploy alone rolls out mapping changes.
  `python cli.py verify-covers` (needs `IGDB_CLIENT_ID`/`IGDB_CLIENT_SECRET`)
  checks the table against the IGDB API and prints any cover IGDB has
  since replaced. A new game: look it up on IGDB or Backloggd (same slugs
  and cover ids) and add one line to `IGDB_COVERS`.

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

## Known limitations (intentionally kept simple)

- **Single user only, no password reset UI** - by design for a personal
  tool. To change the password, generate a new hash
  (`python cli.py hash-password`) and update `AUTH_PASSWORD_HASH` in
  `.env`, then restart. No 2FA either.
- **Sprites**: loaded from PokéAPI/sprites (see
  [License & data sources](#license--data-sources)) via the national dex
  number; not part of the PokePC dataset itself. For forms/regional
  variants the sprite can therefore be a mismatch - a good next step
  would be resolving it more precisely via `refs.pkApiId`/`refs.showdown`
  from the Pokemon detail data.
- **Box presets** (`classic`/`modern`) from PokePC aren't wired up yet -
  could later be used to build a box view instead of just a grid/list.
- **No caching of the raw PokePC JSON** - every sync reloads everything.
  For very frequent syncs, consider local JSON copies or ETags.
