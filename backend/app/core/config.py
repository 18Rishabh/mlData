from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_env: str = "development"
    data_mode: str = "mock"
    broker_provider: str = ""
    upstox_access_token: str = ""
    upstox_nifty_instrument_key: str = "NSE_INDEX|Nifty 50"
    upstox_nifty_expiry: str = ""
    upstox_banknifty_instrument_key: str = "NSE_INDEX|Nifty Bank"
    upstox_banknifty_expiry: str = ""
    upstox_market_feed_mode: str = "full"
    dhan_client_id: str = ""
    dhan_access_token: str = ""
    dhan_auto_renew: bool = False
    dhan_token_store_path: str = str(Path(__file__).resolve().parents[2] / "secrets" / "dhan-token.json")
    dhan_nifty_security_id: str = "13"
    dhan_nifty_expiry: str = ""
    dhan_banknifty_security_id: str = "25"
    dhan_banknifty_expiry: str = ""
    dhan_sensex_security_id: str = "51"
    dhan_sensex_expiry: str = ""
    upstox_sensex_instrument_key: str = "BSE_INDEX|SENSEX"
    upstox_sensex_expiry: str = ""
    snapshot_db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "history.sqlite3")
    database_url: str = "postgresql+asyncpg://fno:fno@postgres:5432/fno"
    redis_url: str = "redis://redis:6379/0"
    frontend_origin: str = "http://localhost:5173"
    notifications_enabled: bool = True
    notification_routine_minutes: int = 30
    notification_db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "notifications.sqlite3")
    news_telegram_enabled: bool = False
    nse_context_enabled: bool = False
    nse_briefings_enabled: bool = False
    nse_context_db_path: str = str(Path(__file__).resolve().parents[2] / 'data' / 'market_context.sqlite3')
    marketaux_api_key: str = Field(default="", repr=False)
    news_provider_db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "news_provider.sqlite3")
    news_telegram_bot_token: str = ""
    news_telegram_chat_id: str = ""
    news_notification_db_path: str = str(Path(__file__).resolve().parents[2] / "data" / "news_notifications.sqlite3")
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")


settings = Settings()
