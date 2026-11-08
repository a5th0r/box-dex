from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration, overridable via .env / environment variables."""

    database_url: str = "sqlite:///./boxdex.db"
    pokepc_base_url: str = "https://pokepc.github.io/dataset/v8"
    sync_concurrency: int = 10

    # -- Auth --------------------------------------------------------------
    # Required once the app is exposed publicly. Intentionally NO insecure
    # defaults here (see main.py's startup check) - a public deployment
    # without these set should refuse to start rather than silently run
    # without protection.
    secret_key: str = ""  # signs the session cookie; generate via `python cli.py generate-secret`
    auth_username: str = ""
    auth_password_hash: str = ""  # bcrypt hash; generate via `python cli.py hash-password`
    session_max_age_days: int = 30
    # True in production (cookie only sent over HTTPS). Set to false only
    # for local http:// development - never in a public deployment.
    session_cookie_secure: bool = True
    # Failed login attempts per IP allowed within the lockout window below.
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_minutes: int = 15

    # -- Google OAuth (optional) -------------------------------------------
    # If set, enables "Sign in with Google" button on login page.
    # If auth_username/auth_password_hash are NOT set, ONLY Google login is shown.
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"
    # Comma-separated list of allowed email addresses (e.g. "you@gmail.com,other@domain.com").
    # Empty = allow any Google account. Use this to restrict access to your account(s).
    allowed_google_emails: str = ""

    # -- IGDB Cover API (optional) -----------------------------------------
    # Enables automatic cover download for Switch games (Gen 8+) during sync.
    # Get credentials at: https://dev.twitch.tv/console/apps
    # 1. Create App -> "Client ID" & "Client Secret"
    # 2. OAuth Redirect URL: any (not used for client credentials flow)
    # 3. Category: "Game" or "Other"
    igdb_client_id: str = ""
    igdb_client_secret: str = ""
    # Cover size: "cover_small" (90x128), "cover_big" (264x374), "screenshot_big" (889x500), etc.
    # See https://api-docs.igdb.com/#image-endpoint
    igdb_cover_size: str = "cover_big"
    # Local cache directory for downloaded covers (relative to app root)
    covers_cache_dir: str = "app/static/covers"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()