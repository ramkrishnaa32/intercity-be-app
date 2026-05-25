from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = Field(default="local")
    app_name: str = Field(default="intercity-be")
    log_level: str = Field(default="INFO")

    database_url: str = Field(
        default="postgresql+psycopg2://intercity:intercity@localhost:5433/intercity_db"
    )

    # NoDecode prevents pydantic-settings from JSON-parsing this env value,
    # so our CSV splitter below runs and `CORS_ORIGINS=*,http://...` works.
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["*"])

    jwt_secret: str = Field(default="dev-only-secret-please-rotate-in-prod-12345678")
    jwt_algorithm: str = Field(default="HS256")
    jwt_expire_minutes: int = Field(default=60 * 24 * 7)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
