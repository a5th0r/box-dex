import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .auth import AuthMiddleware, allowed_google_emails, has_password_auth, is_google_oauth_enabled
from .config import settings
from .covers import apply_cover_urls_on_startup
from .database import Base, engine
from .migrate import ensure_schema
from .routers import admin, auth, dex, saves
from .sync import ensure_initial_sync

# create_all is enough for this first draft; once bigger migrations become
# necessary (column changes etc.) switch to Alembic here. ensure_schema()
# automatically adds new, simple columns to an existing DB (SQLite or
# Postgres).
Base.metadata.create_all(bind=engine)
ensure_schema(engine)

# Fail loudly instead of silently running unprotected. This is the whole
# point of adding auth before a public deploy - an app that quietly starts
# with no real login because an env var was forgotten is worse than one
# that refuses to start at all.
# Require EITHER password auth (username + password_hash) OR Google OAuth.
_missing = [
    name
    for name, value in (
        ("SECRET_KEY", settings.secret_key),
    )
    if not value
]
if _missing:
    raise RuntimeError(
        "BoxDex refuses to start without SECRET_KEY configured. Missing: "
        + ", ".join(_missing)
        + ". Set it in .env (see .env.example) - generate via "
        "`python cli.py generate-secret`."
    )

# Check that at least one auth method is configured
password_auth = has_password_auth()
google_oauth = is_google_oauth_enabled()

if not password_auth and not google_oauth:
    raise RuntimeError(
        "BoxDex refuses to start without any authentication method configured.\n"
        "Configure EITHER:\n"
        "  - Username/password: AUTH_USERNAME and AUTH_PASSWORD_HASH (generate via `python cli.py hash-password`)\n"
        "  - Google OAuth: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET and ALLOWED_GOOGLE_EMAILS\n"
        "See .env.example for details."
    )

# BoxDex is single-user: every signed-in visitor sees and edits the same
# data. Google OAuth without an allowlist would let ANY Google account in,
# so refuse to start instead of silently exposing the tracker.
if google_oauth and not allowed_google_emails():
    raise RuntimeError(
        "BoxDex refuses to start: Google OAuth is configured but ALLOWED_GOOGLE_EMAILS is empty, "
        "which would let any Google account sign in. Set ALLOWED_GOOGLE_EMAILS to a comma-separated "
        "list of the account(s) allowed to use this instance."
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fire-and-forget: don't block startup (and Render's health check) on a
    # ~1-2 minute PokePC sync. Only actually does anything the very first
    # time the app boots against an empty database - see the docstring on
    # ensure_initial_sync().
    apply_cover_urls_on_startup()
    asyncio.create_task(ensure_initial_sync())
    yield


app = FastAPI(title="BoxDex", lifespan=lifespan)

# Registration order matters: Starlette runs the LAST-registered middleware
# FIRST. AuthMiddleware reads request.session, which SessionMiddleware sets
# up - so AuthMiddleware must be registered first (runs second/inner) and
# SessionMiddleware last (runs first/outer).
app.add_middleware(AuthMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    same_site="lax",
    https_only=settings.session_cookie_secure,
    max_age=settings.session_max_age_days * 24 * 60 * 60,
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(saves.router)
app.include_router(dex.router)