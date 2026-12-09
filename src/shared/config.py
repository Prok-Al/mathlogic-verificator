from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="VERIFICATOR_", env_file=".env", extra="ignore")

    z3_timeout_ms: int = 5000
    interpreter_max_steps: int = 100_000
    quantifier_check_range: int = 32
    model_poly_max_len: int = 16
    examples_dir: Path = Path("examples")
    frontend_dist: Path = Path("frontend/dist")
    api_host: str = "127.0.0.1"
    api_port: int = 8000


@lru_cache
def get_settings() -> Settings:
    return Settings()
