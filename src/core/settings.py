import os
from functools import cache
from typing import Literal

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict
from yarl import URL

ENV_FILE_PATH = (
    {
        "local": ".env",
        "ci": ".env.ci",
        "test": ".env.test",
    }
).get(os.getenv("ENV", "local"), ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        extra="allow",
    )

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return super().settings_customise_sources(
            settings_cls,
            init_settings,
            dotenv_settings,
            env_settings,
            file_secret_settings,
        )

    app_title: str = "Mini Social Network API"
    app_name: str = "social_network"
    env: Literal["local", "test", "ci", "dev", "prod"] = "prod"
    root_path: str = ""

    debug: bool = True

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = ""
    postgres_db: str = ""
    postgres_echo: bool = False

    sentry_dsn: str | None = None

    prometheus_metrics_key: str = "secret"

    jwt_secret: str = "change-me"  # noqa: S105
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    verification_token_expire_hours: int = 24
    unverified_user_ttl_hours: int = 24
    cleanup_interval_seconds: int = 3600
    post_ttl_days: int | None = None

    admin_token: str = "change-me-admin"  # noqa: S105

    redis_host: str = "localhost"
    redis_port: int = 6379

    login_rate_limit_enabled: bool = False
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 60

    @property
    def postgres_url(self) -> str:
        return str(
            URL.build(
                scheme="postgresql+asyncpg",
                host=self.postgres_host,
                port=self.postgres_port,
                user=self.postgres_user,
                password=self.postgres_password,
                path=f"/{self.postgres_db}",
            )
        )

    @property
    def celery_broker_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/0"

    @property
    def redis_url(self) -> str:
        return f"redis://{self.redis_host}:{self.redis_port}/1"


@cache
def get_settings() -> Settings:
    return Settings()
