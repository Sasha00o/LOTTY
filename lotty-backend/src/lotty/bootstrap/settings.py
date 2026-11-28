from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    LOTTY_DB_USER: str
    LOTTY_DB_NAME: str
    LOTTY_DB_PASSWORD: SecretStr
    LOTTY_DB_HOST: str
    LOTTY_DB_PORT: int = Field(ge=1, le=65535)
    LOTTY_DB_LOG_LEVEL: Literal["INFO", "ERROR", "DEBUG", "CRITICAL"] = "INFO"
