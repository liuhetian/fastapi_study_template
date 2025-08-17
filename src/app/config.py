# 把所有的配置放进来
from typing import Any
from enum import Enum

from pydantic import PostgresDsn, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(str, Enum):
    DEV = "DEV"
    QA = "QA"
    STAGING = "STAGING"
    GOLD = "GOLD"

    @property
    def is_debug(self):
        return self in (self.DEV, self.QA)

    @property
    def is_testing(self):
        return self == self.QA

    @property
    def is_deployed(self) -> bool:
        return self in (self.STAGING, self.GOLD)
        
class CustomBaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8", 
        extra="ignore"
    )

class Config(CustomBaseSettings):
    DATABASE_URL: PostgresDsn
    DATABASE_ASYNC_URL: PostgresDsn
    DATABASE_POOL_SIZE: int = 16
    DATABASE_POOL_TTL: int = 60 * 20  # 20 minutes
    DATABASE_POOL_PRE_PING: bool = True
    DATABASE_POOL_MAX_OVERFLOW: int = 20

    ENVIRONMENT: Environment = Environment.DEV

    SENTRY_DSN: str | None = None

    CORS_ORIGINS: list[str] = ["*"]
    CORS_ORIGINS_REGEX: str | None = None
    CORS_HEADERS: list[str] = ["*"]

    APP_VERSION: str = "1"

    @model_validator(mode="after")
    def validate_sentry_non_local(self) -> "Config":
        if self.ENVIRONMENT.is_deployed and not self.SENTRY_DSN:
            raise ValueError("Sentry is not set")

        return self


settings = Config()

app_configs: dict[str, Any] = {"title": "AICS-UST2"}

# 如果不考虑共存问题
if False:  # settings.ENVIRONMENT.is_deployed:
    app_configs["root_path"] = f"/v{settings.APP_VERSION}"

if False:  # not settings.ENVIRONMENT.is_debug:
    app_configs["openapi_url"] = None  # hide docs