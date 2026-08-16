from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_env: str = "development"
    data_mode: str = "mock"
    upstox_access_token: str = ""
    upstox_nifty_instrument_key: str = "NSE_INDEX|Nifty 50"
    upstox_nifty_expiry: str = ""
    upstox_market_feed_mode: str = "full"
    database_url: str = "postgresql+asyncpg://fno:fno@postgres:5432/fno"
    redis_url: str = "redis://redis:6379/0"
    frontend_origin: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")


settings = Settings()
