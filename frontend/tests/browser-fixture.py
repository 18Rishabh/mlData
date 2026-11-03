import sys, asyncio, math
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
root=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(root/'backend'))
from app.services.mock_provider import MockMarketProvider
from app.services.dashboard import DashboardService
from app.models.schemas import Candle
class BrowserMock(MockMarketProvider):
    async def fetch(self,symbol):
        inputs=await super().fetch(symbol)
        end=datetime(2026,9,22,9,0,tzinfo=timezone.utc)
        inputs.candles=[]
        for i in range(315):
            price=25000+math.sin(i/12)*25+i*0.1
            inputs.candles.append(Candle(time=end-timedelta(minutes=315-i),open=price-1,high=price+5,low=price-5,close=price,volume=None))
        inputs.quote.spot=inputs.candles[-1].close
        inputs.chain.spot=inputs.quote.spot
        return inputs
async def main():
    now=datetime(2026,9,22,9,0,tzinfo=timezone.utc)
    with patch('app.services.mock_provider.utcnow',return_value=now),patch('app.services.dashboard.utcnow',return_value=now):
        service=DashboardService(BrowserMock(),'mock')
        result=await service.get('NIFTY')
        target=root/'.verification/browser-dashboard.json'
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(result.model_dump_json(),encoding='utf-8')
asyncio.run(main())
