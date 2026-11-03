from datetime import timedelta
from types import SimpleNamespace
import unittest
import httpx
from app.services.reference_levels import ReferenceLevels
from app.services.market_data import utcnow

class ReferenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_dhan_vix_works_without_global_credentials(self):
        class Provider:
            async def informational_vix(self):
                return SimpleNamespace(spot=12.5,source_at=utcnow()-timedelta(days=1),received_at=utcnow())
        service=ReferenceLevels(Provider(),SimpleNamespace(upstox_access_token=""))
        try:
            result=await service.get()
            self.assertEqual(result["items"][0]["level"],12.5)
            self.assertEqual(result["items"][0]["status"],"last_available")
            self.assertIsNone(result["items"][0]["change"])
            self.assertIsNone(result["items"][1]["level"])
            self.assertTrue(result["informational_only"])
        finally:await service.close()
    async def test_vix_point_and_percent_changes_use_previous_close(self):
        class Provider:
            async def informational_vix(self):
                return SimpleNamespace(spot=12.5,prev_close=10,source_at=utcnow(),received_at=utcnow())
        service=ReferenceLevels(Provider(),SimpleNamespace(upstox_access_token=""))
        try:
            row=(await service.get())["items"][0]
            self.assertEqual(row["change"],2.5)
            self.assertEqual(row["change_pct"],25)
        finally:await service.close()
    async def test_global_prices_cache_and_do_not_invent_exchange_time(self):
        calls=[]
        def handle(request):
            calls.append(request)
            return httpx.Response(200,json={"data":{
                "gift":{"instrument_token":"GLOBAL_INDEX|SGX NIFTY","last_price":25001,"timestamp":"2026-09-19T12:00:00Z"},
                "dow":{"instrument_token":"GLOBAL_INDEX|^DJI","last_price":44000,"last_trade_time":int(utcnow().timestamp()*1000)}
            }})
        client=httpx.AsyncClient(base_url="https://api.upstox.com/",transport=httpx.MockTransport(handle))
        service=ReferenceLevels(object(),SimpleNamespace(upstox_access_token="test"),client)
        try:
            result=await service.get();await service.get()
            self.assertEqual(len(calls),1)
            self.assertEqual(result["items"][1]["status"],"time_unverified")
            self.assertEqual(result["items"][2]["level"],44000)
            self.assertEqual(result["items"][2]["status"],"recent_quote")
        finally:await service.close()
