"""Read-only market-data check. Prints safe summaries, never credentials."""
import asyncio
from app.core.config import settings
from app.services.provider import get_provider, get_provider_name
from app.services.dashboard import DashboardService
from app.services.market_data import ProviderError


async def main():
    name=get_provider_name()
    service=DashboardService(get_provider(),name)
    print("Provider:",name)
    try:
        for symbol in service.provider.supported_symbols():
            try:
                response=await service.get(symbol)
                print(symbol,{"status":response.quality.status,"expiry":response.options.expiry,
                              "rows":len(response.options.rows),"issues":response.quality.issues})
            except ProviderError as exc:
                print(symbol,str(exc))
                break
    finally:
        await service.close()


if __name__=="__main__":
    asyncio.run(main())
