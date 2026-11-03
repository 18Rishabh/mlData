from typing import Protocol
from app.core.config import Settings, settings
from app.models.schemas import MarketInputs


class MarketDataProvider(Protocol):
    def supported_symbols(self) -> list[str]: ...
    async def fetch(self, symbol: str) -> MarketInputs: ...
    async def close(self) -> None: ...


def get_provider_name(config: Settings = settings) -> str:
    selected = (config.broker_provider or config.data_mode or "mock").strip().lower()
    if selected not in {"mock", "upstox", "dhan"}:
        raise RuntimeError(f"Unsupported broker provider '{selected}'")
    return selected


def get_provider(config: Settings = settings) -> MarketDataProvider:
    name = get_provider_name(config)
    if name == "dhan":
        from app.services.dhan_provider import DhanProvider
        return DhanProvider(config)
    if name == "upstox":
        from app.services.upstox_provider import UpstoxProvider
        return UpstoxProvider(config)
    from app.services.mock_provider import MockMarketProvider
    return MockMarketProvider()
