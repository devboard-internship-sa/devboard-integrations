from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.config.logging import logger


class Settings(BaseSettings):
    INTERNAL_SERVICE_SECRET: SecretStr = Field(..., min_length=32)

    DATABASE_URL: str
    REDIS_URL: str
    SQL_ECHO: bool = Field(default=False)

    DEVBOARD_INTEGRATIONS_URL: str

    # --- STREAM NAME ---
    STREAM_EVENTS_CORE: str = "stream:events:core"
    INTEGRATIONS_GROUP_NAME: str = "integrations-group"
    NOTIFICATIONS_GROUP_NAME: str = "notifications-group"
    CONSUMER_NAME: str = "worker-1"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


try:
    settings = Settings()
except Exception as e:
    logger.exception(e)
    raise SystemExit(1)
