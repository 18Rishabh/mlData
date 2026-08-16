from app.core.config import settings
from app.services.mock_provider import MockMarketProvider
from app.services.upstox_provider import UpstoxProvider

_provider = UpstoxProvider() if settings.data_mode.lower() == "upstox" else MockMarketProvider()

def get_provider():
    return _provider
