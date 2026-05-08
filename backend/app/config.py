"""Application configuration via environment variables."""
import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    mock_discovery: bool = False
    concurrency_limit: int = 10
    max_devices: int = 500
    discovery_timeout_s: int = 15
    fernet_key: str = ""  # auto-generated per-session if empty
    redis_url: str = "redis://localhost:6379/0"
    db_path: str = "topology.db"
    cors_origins: str = "*"

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()
