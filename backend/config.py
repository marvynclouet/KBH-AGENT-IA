from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Claude
    anthropic_api_key: str = ""

    # Discord
    discord_bot_token: str = ""
    discord_guild_id: int | None = None
    discord_channel_commercial: int | None = None
    discord_channel_drive: int | None = None
    discord_channel_social: int | None = None
    discord_channel_logs: int | None = None

    # Supabase / DB
    supabase_url: str = ""
    supabase_key: str = ""
    database_url: str = ""

    # Google Drive
    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    google_drive_root_folder_id: str = ""

    # Metricool
    metricool_api_key: str = ""
    metricool_username: str = ""

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # App
    environment: str = "development"
    secret_key: str = "changeme"

    # KBH Branding
    kbh_primary_color: str = "#1A1A2E"
    kbh_logo_path: str = "./assets/logo.png"
    kbh_siret: str = ""
    kbh_address: str = ""
    kbh_email: str = "contact@kbh.fr"
    kbh_phone: str = ""

    class Config:
        env_file = ("../.env", ".env")  # cherche d'abord à la racine, puis dans backend/
        extra = "ignore"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
