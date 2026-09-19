from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration, overridable via .env / environment variables."""

    database_url: str = "sqlite:///./boxdex.db"
    pokepc_base_url: str = "https://pokepc.github.io/dataset"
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

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
