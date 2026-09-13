from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Zentrale Konfiguration, ueberschreibbar per .env / Umgebungsvariablen."""

    database_url: str = "sqlite:///./boxdex.db"
    pokepc_base_url: str = "https://pokepc.github.io/dataset"
    sync_concurrency: int = 10

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
