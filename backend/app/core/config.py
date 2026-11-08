from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://hotel:hotel@localhost:5432/hotel"

    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_ttl_minutes: int = 15
    refresh_ttl_days: int = 7

    bcrypt_rounds: int = 12
    max_failed_attempts: int = 5
    lock_minutes: int = 15
    login_rate_limit_per_min: int = 20

    ml_service_url: str = "http://localhost:8001"
    ml_service_key: str = "dev-service-key"
    ml_timeout_seconds: float = 3.0
    ml_train_timeout_seconds: float = 10.0

    job_max_attempts: int = 3
    upload_max_mb: int = 20
    cors_origins: str = "http://localhost:5173"

    bootstrap_login: str | None = None
    bootstrap_password: str | None = None

    @field_validator("cors_origins")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    def validate_for_production(self) -> None:
        if self.is_production and self.jwt_secret == "change-me-in-production":
            raise RuntimeError("JWT_SECRET must be set in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
