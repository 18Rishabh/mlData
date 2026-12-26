from datetime import date
from pathlib import Path
from typing import Literal
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    mcp_bearer_token: str = Field(default="", repr=False)
    mcp_allow_unauthenticated: bool = False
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
    # None keeps every recorded chain (needed for backtests); set a positive number only deliberately.
    snapshot_retention_days: int | None = None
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
    chart_telegram_enabled: bool = False
    chart_telegram_bot_token: str = Field(default='', repr=False)
    chart_telegram_chat_id: str = Field(default='', repr=False)
    chart_telegram_minutes: Literal[5, 15] = 5
    chart_telegram_interval_minutes: int = Field(default=15, ge=5, le=60)
    chart_telegram_mode: Literal['interval', 'changes', 'hybrid'] = 'interval'
    chart_telegram_symbols: str = 'NIFTY'
    chart_telegram_origin: str = ''
    chart_telegram_db_path: str = str(Path(__file__).resolve().parents[2] / 'data' / 'chart_telegram.sqlite3')
    paper_telegram_enabled: bool = False
    paper_telegram_bot_token: str = Field(default='', repr=False)
    paper_telegram_chat_id: str = Field(default='', repr=False)
    paper_telegram_owner_id: str = Field(default='', repr=False)
    paper_telegram_origin: str = ''
    paper_telegram_db_path: str = str(Path(__file__).resolve().parents[2] / 'data' / 'paper_telegram.sqlite3')
    options_capture_until: date | None = None
    options_capture_enabled: bool = False
    options_quote_capture_enabled: bool = False
    options_capture_db_path: str = str(Path(__file__).resolve().parents[2] / 'data' / 'options_evidence.sqlite3')
    options_capture_max_mb: int = Field(default=128, ge=2, le=2048)

    @field_validator('chart_telegram_minutes', mode='before')
    @classmethod
    def chart_minutes_from_environment(cls, value):
        return int(value) if isinstance(value,str) and value in ('5','15') else value

    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")


settings = Settings()
