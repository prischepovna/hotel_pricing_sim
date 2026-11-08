from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    ml_service_key: str
    artifacts_dir: Path = Path("./artifacts")
    train_workers: int = Field(default=2, ge=1)
