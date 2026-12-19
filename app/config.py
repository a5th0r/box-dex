from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration, overridable via .env / environment variables."""

    database_url: str = "sqlite:///./boxdex.db"
    pokepc_base_url: str = "https://pokepc.github.io/dataset/v6"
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
    # Comma-separated list of allowed email addresses (e.g. "you@example.com,other@example.com").
    # Required when Google OAuth is configured - main.py refuses to start without it.
    allowed_google_emails: str = ""

    # -- IGDB API (optional) ----------------------------------------------
    # Only used by `python cli.py verify-covers`; the app serves covers from
    # the curated table in covers.py without calling the API.
    # Get credentials at: https://dev.twitch.tv/console/apps
    igdb_client_id: str = ""
    igdb_client_secret: str = ""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()